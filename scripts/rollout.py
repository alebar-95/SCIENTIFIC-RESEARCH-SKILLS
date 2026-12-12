"""Prepare and deliver GitHub PRs from an approved central skill release."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from distribution import DESTINATIONS, ROOT, DistributionError, load_lock, plan, run_distribution, unique_object
from mirror import apply_mirror, plan_mirror, snapshot, verify_mirror_index
from validate import validate

CENTRAL = "alebar-95/SCIENTIFIC-RESEARCH-SKILLS"
TAG = re.compile(r"research-core-v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+")
BRANCH_PREFIX = "research-core/rollout-"


def command(*args, cwd=ROOT, raw=False):
    result = subprocess.run(args, cwd=cwd, check=True, stdout=subprocess.PIPE)
    return result.stdout if raw else result.stdout.decode("utf-8").strip()


def git(repo, *args, raw=False):
    return command("git", "-c", "core.hooksPath=/dev/null", "-c", "core.autocrlf=false",
                   *args, cwd=repo, raw=raw)


def api(path):
    return json.loads(command("gh", "api", path))


def registry(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or set(data) != {"schema", "repositories"} or type(data["schema"]) is not int or data["schema"] != 1 or not isinstance(data["repositories"], list):
        raise DistributionError("invalid distribution registry")
    entries = {}
    for row in data["repositories"]:
        if not isinstance(row, dict) or set(row) != {"repository", "enabled"}:
            raise DistributionError("invalid distribution registry entry")
        repo = row["repository"]
        if not isinstance(repo, str) or not REPOSITORY.fullmatch(repo) or repo.split("/")[1] in (".", ".."):
            raise DistributionError("invalid target repository name")
        if repo.casefold() == CENTRAL.casefold() or repo.casefold() in entries or type(row["enabled"]) is not bool:
            raise DistributionError(f"invalid or duplicate target: {repo}")
        entries[repo.casefold()] = row
    return entries


def targets(entries, selected):
    if selected:
        target = entries.get(selected.casefold())
        if not target or not target["enabled"]:
            raise DistributionError(f"repository not enabled in central registry: {selected}")
        return [target["repository"]]
    return sorted(row["repository"] for row in entries.values() if row["enabled"])


def verify_git_tree(repo, release):
    expected_paths = {
        release.source_paths.get(path, f"{release.path}/{path}"): digest
        for path, digest in release.files.items()
    }
    if len(expected_paths) != len(release.files):
        raise DistributionError("upstream paths must be unique")
    actual = git(repo, "ls-tree", "-r", "--name-only", release.commit, "--", release.path).splitlines()
    if set(actual) != {path for path in expected_paths if path.startswith(release.path + "/")}:
        raise DistributionError(f"unexpected upstream inventory at {release.origin}@{release.commit}")
    for path, digest in expected_paths.items():
        mode = git(repo, "ls-tree", release.commit, "--", path).split()[0:2]
        if mode != ["100644", "blob"] or hashlib.sha256(git(repo, "show", f"{release.commit}:{path}", raw=True)).hexdigest() != digest:
            raise DistributionError(f"upstream SHA-256 or file mode mismatch: {release.origin}:{path}")
    if release.version_file:
        metadata = json.loads(git(repo, "show", f"{release.commit}:{release.version_file}", raw=True))
        if metadata.get("version") != release.version:
            raise DistributionError(f"upstream version mismatch: {release.origin}")


def verify_provenance(source, commit, temporary):
    for skill in load_lock(source):
        for release in (skill.current, *skill.previous):
            if release.origin == f"https://github.com/{CENTRAL}":
                git(source, "merge-base", "--is-ancestor", release.commit, commit)
                upstream = source
            else:
                key = hashlib.sha256(f"{release.origin}@{release.commit}".encode()).hexdigest()
                upstream = temporary / key
                if not upstream.exists():
                    upstream.mkdir()
                    git(upstream, "init", "--quiet")
                    git(upstream, "fetch", "--quiet", "--no-tags", "--depth=1", release.origin, release.commit)
                    if git(upstream, "rev-parse", "FETCH_HEAD") != release.commit:
                        raise DistributionError("public upstream did not resolve to the pinned commit")
            verify_git_tree(upstream, release)


def prepare(tag, selected, expected_commit):
    match = TAG.fullmatch(tag)
    if not match:
        raise DistributionError("expected a release tag such as research-core-v1.1.0")
    release = api(f"repos/{CENTRAL}/releases/tags/{tag}")
    if release["tag_name"] != tag or release["draft"] or release["prerelease"] or not release["published_at"]:
        raise DistributionError(f"release is not published and approved: {tag}")
    commit = git(ROOT, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
    if expected_commit and commit != expected_commit:
        raise DistributionError("release event does not match the tag commit")
    git(ROOT, "merge-base", "--is-ancestor", commit, "HEAD")

    with tempfile.TemporaryDirectory() as directory:
        temporary = Path(directory).resolve()
        source = temporary / "release"
        git(ROOT, "clone", "--quiet", "--shared", "--no-checkout", ".", str(source))
        git(source, "checkout", "--quiet", "--detach", commit)
        core = next(skill for skill in load_lock(source) if skill.name == "research-core")
        if core.current.version != ".".join(match.groups()):
            raise DistributionError("tag version does not match the release lockfile")
        validate(source, source, strict_inventory=True)
        verify_provenance(source, commit, temporary)
    return commit, targets(registry(ROOT / "distribution-targets.json"), selected)


def paths_in_diff(repo, *args):
    return git(repo, "diff", "--no-renames", "--name-only", "-z", *args, raw=True).decode().split("\0")[:-1]


def check_paths(paths, managed, files=()):
    if any(path not in files and not any(path.startswith(prefix + "/") for prefix in managed) for path in paths):
        raise DistributionError("rollout changed a file outside the managed skill package")


def verify_git_payload(repo, source, ref):
    def file_at(path):
        return f"{ref}:{path}"

    for skill in load_lock(source):
        for directory in DESTINATIONS:
            prefix = (directory / skill.name).as_posix()
            if ref:
                inventory = git(repo, "ls-tree", "-r", "--name-only", ref, "--", prefix)
            else:
                inventory = git(repo, "ls-files", "--", prefix)
            expected = {f"{prefix}/{path}": digest for path, digest in skill.current.files.items()}
            if set(inventory.splitlines()) != expected.keys():
                raise DistributionError(f"missing or unexpected Git payload: {prefix}")
            for path, digest in expected.items():
                if ref:
                    mode = git(repo, "ls-tree", ref, "--", path).split()[:2]
                    valid_mode = mode == ["100644", "blob"]
                else:
                    bits = git(repo, "ls-files", "--stage", "--", path).split(maxsplit=3)
                    valid_mode = len(bits) == 4 and bits[0] == "100644" and bits[2] == "0"
                actual = hashlib.sha256(git(repo, "show", file_at(path), raw=True)).hexdigest()
                if not valid_mode or actual != digest:
                    raise DistributionError(f"Git payload changed mode or bytes: {path}")


def list_rollout_prs(repo):
    page = 1
    while True:
        entries = api(f"repos/{repo}/pulls?state=open&per_page=100&page={page}")
        for pr in entries:
            head = pr["head"]
            if head["repo"] and head["repo"]["full_name"].casefold() == repo.casefold() and head["ref"].startswith(BRANCH_PREFIX):
                yield pr
        if len(entries) < 100:
            return
        page += 1


def publish(repo, base, branch, tag, commit):
    body = (f"Distribuzione di `{tag}` dalla [release canonica](https://github.com/{CENTRAL}/releases/tag/{tag}).\n\n"
            f"Commit verificato: `{commit}`. Gli hash SHA-256 e la provenienza sono registrati "
            f"nel [lockfile canonico](https://github.com/{CENTRAL}/blob/{commit}/skills-lock.json).\n\n"
            "La modifica riguarda le skill gestite e il mirror locale approvato, se presente. "
            "Il merge spetta a chi mantiene il progetto.")
    return command("gh", "api", "--method", "POST", f"repos/{repo}/pulls", "--jq", ".html_url",
                   "-f", f"head={branch}", "-f", f"base={base}",
                   "-f", f"title=Distribuisci {tag}", "-f", f"body={body}")


def check_remote(project, branch, expected):
    value = git(project, "ls-remote", "--heads", "origin", branch).split()
    if not value or value[0] != expected:
        raise DistributionError("target branch moved during preparation; retry")


def commit_rollout(project, message, commit):
    git(project, "-c", "user.name=Research Core Distribution",
        "-c", "user.email=research-core-distribution@users.noreply.github.com",
        "commit", "--quiet", "-m", message, "-m", f"Source: {commit}")


def repair_existing(project, ref, sha, base, initial, message, commit, mirror, dry_run, link):
    git(project, "checkout", "--quiet", "--detach", sha)
    apply_mirror(project, mirror)
    git(project, "add", "-A", "--", *mirror.changes)
    check_paths(paths_in_diff(project, "--cached"), (), mirror.changes)
    verify_mirror_index(git, project, mirror)
    if dry_run:
        return "would-repair", link
    check_remote(project, f"refs/heads/{base}", initial)
    check_remote(project, ref, sha)
    commit_rollout(project, message, commit)
    git(project, "push", "origin", f"HEAD:{ref}")
    return "repaired", link


def deliver(source, repo, tag, commit, dry_run, temporary):
    if not TAG.fullmatch(tag) or not re.fullmatch(r"[a-f0-9]{40}", commit) or not REPOSITORY.fullmatch(repo):
        raise DistributionError("invalid delivery coordinates")
    if git(source, "rev-parse", "HEAD") != commit:
        raise DistributionError("delivery source does not match the approved commit")
    metadata = api(f"repos/{repo}")
    if metadata["full_name"].casefold() != repo.casefold() or metadata["archived"] or metadata["disabled"]:
        raise DistributionError(f"target moved, archived or disabled: {repo}")
    base = metadata["default_branch"]
    branch = BRANCH_PREFIX + tag.removeprefix("research-core-")
    project = temporary / "project"
    git(temporary, "clone", "--quiet", "--no-tags", "--single-branch", "--branch", base,
        f"https://github.com/{repo}.git", str(project))
    initial = git(project, "rev-parse", "HEAD")
    changes = plan(source, project, allow_update=True)
    prefixes, mirror = plan_mirror(git, source, project, commit)
    if all(change.action == "unchanged" for change in changes) and not (mirror and mirror.changes):
        verify_git_payload(project, source, initial)
        return "unchanged", None

    managed = sorted({change.target.relative_to(project).as_posix() for change in changes})
    extra = sorted(mirror.previous.keys() | mirror.desired.keys()) if mirror else []
    pending = list(list_rollout_prs(repo))
    if any(pr["head"]["ref"] != branch or pr["base"]["ref"] != base for pr in pending) or len(pending) > 1:
        raise DistributionError("another rollout PR is open; resolve it before retrying")

    owner = repo.split("/")[0]
    if not pending and api(f"repos/{repo}/pulls?state=closed&head={owner}:{branch}"):
        return "previously-closed", None

    ref = f"refs/heads/{branch}"
    remote = git(project, "ls-remote", "--heads", "origin", ref)
    if pending and not remote:
        raise DistributionError("open rollout PR has no matching branch")
    if remote:
        sha = remote.split()[0]
        git(project, "fetch", "--quiet", "--no-tags", "origin", ref)
        if git(project, "rev-parse", "FETCH_HEAD") != sha:
            raise DistributionError("rollout branch moved while reading; retry")
        original_message = f"Distribute {tag}"
        repair_message = f"Repair mirror for {tag}"
        message = git(project, "show", "-s", "--format=%B", sha)
        parents = git(project, "rev-list", "--parents", "-n", "1", sha).split()
        if len(parents) != 2:
            raise DistributionError("existing rollout branch has unrecognized history")
        original = sha
        parent = parents[1]
        if message == f"{repair_message}\n\nSource: {commit}":
            original = parent
            first = git(project, "rev-list", "--parents", "-n", "1", original).split()
            if len(first) != 2:
                raise DistributionError("existing rollout repair has unrecognized history")
            parent = first[1]
            check_paths(paths_in_diff(project, original, sha), (), extra)
        if git(project, "show", "-s", "--format=%B", original) != f"{original_message}\n\nSource: {commit}":
            raise DistributionError("existing rollout branch has unrecognized history")
        git(project, "merge-base", "--is-ancestor", parent, initial)
        check_paths(paths_in_diff(project, parent, sha), managed, extra)
        if paths_in_diff(project, parent, initial, "--", *managed, *extra):
            raise DistributionError("the target modified managed skill paths after this rollout was created")
        verify_git_payload(project, source, sha)
        if pending and pending[0]["head"]["sha"] != sha:
            raise DistributionError("rollout PR moved while reading; retry")
        link = pending[0]["html_url"] if pending else None
        if mirror:
            branch_mirror = snapshot(git, project, sha, prefixes)
            if branch_mirror != mirror.desired:
                if original != sha or not mirror.changes or branch_mirror != mirror.previous:
                    raise DistributionError("existing rollout mirror differs from both approved snapshots")
                check_paths(paths_in_diff(project, parent, sha), managed)
                state, repair_link = repair_existing(
                    project, ref, sha, base, initial, repair_message, commit, mirror, dry_run, link
                )
                if pending or dry_run:
                    return state, repair_link
                return "recovered", publish(repo, base, branch, tag, commit)
        if pending:
            return "already-open", link
        if dry_run:
            return "would-recover", None
        return "recovered", publish(repo, base, branch, tag, commit)

    # Use the same preflight, synchronization and validation as offline installations,
    # including in dry-run. The checkout is disposable and never used to execute project code.
    for message in run_distribution(project, dry_run=False, allow_update=True, source=source):
        print(message)
    validate(project, source)
    mirror_changes = mirror.changes if mirror else []
    if mirror_changes:
        apply_mirror(project, mirror)
    check_paths(paths_in_diff(project, "HEAD"), managed, extra)
    git(project, "add", "-A", "--", *managed, *mirror_changes)
    check_paths(paths_in_diff(project, "--cached"), managed, extra)
    verify_git_payload(project, source, "")
    if mirror:
        verify_mirror_index(git, project, mirror)
    if dry_run:
        return "would-open", None
    check_remote(project, f"refs/heads/{base}", initial)
    commit_rollout(project, f"Distribute {tag}", commit)
    # An empty lease requires that the remote ref does not exist. It cannot replace
    # an existing branch even if another writer creates it after the read above.
    git(project, "push", f"--force-with-lease={ref}:", "origin", f"HEAD:{ref}")
    try:
        return "opened", publish(repo, base, branch, tag, commit)
    except subprocess.CalledProcessError as error:
        raise DistributionError(f"PR creation failed after publishing {branch}; retry to recover the branch") from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    gate = modes.add_parser("prepare")
    gate.add_argument("--tag", required=True)
    gate.add_argument("--repository", default="")
    gate.add_argument("--expected-commit", default="")
    delivery = modes.add_parser("deliver")
    delivery.add_argument("--tag", required=True)
    delivery.add_argument("--commit", required=True)
    delivery.add_argument("--source", type=Path, default=ROOT)
    delivery.add_argument("--repository", required=True)
    delivery.add_argument("--dry-run", action="store_true")
    delivery.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.mode == "prepare":
            commit, repos = prepare(args.tag, args.repository, args.expected_commit)
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                matrix = [{"full_name": repo, "owner": repo.split("/")[0], "name": repo.split("/")[1]} for repo in repos]
                for key, value in {"tag": args.tag, "commit": commit, "automation": git(ROOT, "rev-parse", "HEAD"), "targets": json.dumps(matrix), "has_targets": str(bool(repos)).lower()}.items():
                    print(f"{key}={value}", file=output)
            print(f"Approved {args.tag} ({commit}); enabled targets: {', '.join(repos) or 'none'}")
            return
        with tempfile.TemporaryDirectory() as directory:
            state, link = deliver(args.source.resolve(), args.repository, args.tag, args.commit, args.dry_run, Path(directory).resolve())
        write_report(args, state, link)
    except (DistributionError, OSError, ValueError, subprocess.CalledProcessError) as error:
        if args.mode == "deliver":
            write_report(args, "failed", None, str(error))
        parser.exit(1, f"error: {error}\n")


def write_report(args, state, link, error=None):
    report = {"repository": args.repository, "tag": args.tag, "commit": args.commit,
              "dry_run": args.dry_run, "result": state, "pull_request": link, "error": error}
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report), flush=True)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as output:
            print(f"### {args.repository}", file=output)
            print(f"\n`{args.tag}` · **{state}** · dry-run: `{args.dry_run}`", file=output)
            if link:
                print(f"\n{link}", file=output)


if __name__ == "__main__":
    main()

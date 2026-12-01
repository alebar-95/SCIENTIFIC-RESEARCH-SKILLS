"""Plan a project-local mirror update using only centrally approved Git snapshots."""

from dataclasses import dataclass
import re

from distribution import DistributionError, load_lock, path_kind, read_tree

TOOLKIT = (
    "skills-lock.json",
    "scripts/_cli.py",
    "scripts/distribution.py",
    "scripts/install.py",
    "scripts/sync.py",
    "scripts/validate.py",
)
# v1.0.0 was installed before the central repository published release tags.
LEGACY = "2d26616eb41744934f2914b8edb1522b908c2b8a"


@dataclass(frozen=True)
class Mirror:
    previous: dict
    desired: dict

    @property
    def changes(self):
        return sorted(
            name for name in self.previous.keys() | self.desired.keys()
            if self.previous.get(name) != self.desired.get(name)
        )


def snapshot(git, repo, ref, prefixes):
    paths = sorted(set(git(repo, "ls-tree", "-r", "--name-only", ref, "--", *prefixes, *TOOLKIT).splitlines()))
    if not set(TOOLKIT) <= set(paths):
        raise DistributionError("incomplete Git mirror toolkit")
    files = {}
    for path in paths:
        if git(repo, "ls-tree", ref, "--", path).split()[:2] != ["100644", "blob"]:
            raise DistributionError(f"unsupported mirror Git file mode: {path}")
        files[path] = git(repo, "show", f"{ref}:{path}", raw=True)
    return files


def plan_mirror(git, source, project, commit):
    skills = load_lock(source)
    prefixes = [f"skills/{skill.name}" for skill in skills]
    has_lock = path_kind(project / "skills-lock.json") != "missing"
    trees = {prefix: read_tree(project / prefix) for prefix in prefixes}
    if not has_lock and all(files is None for files in trees.values()):
        return prefixes, None

    actual = {}
    for name in TOOLKIT:
        path = project / name
        if path_kind(path.parent) != "directory" or path_kind(path) != "file":
            raise DistributionError(f"incomplete or unsafe local mirror: {name}")
        actual[name] = path.read_bytes()

    central_core = next(skill for skill in skills if skill.name == "research-core")
    local_skills = load_lock(project)
    local_core = next(skill for skill in local_skills if skill.name == "research-core")
    version = local_core.current.version
    if version == central_core.current.version:
        previous = commit
    elif version == "1.0.0":
        previous = LEGACY
    elif re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) and any(
        old.version == version for old in central_core.previous
    ):
        previous = git(source, "rev-parse", "--verify", f"refs/tags/research-core-v{version}^{{commit}}")
    else:
        raise DistributionError(f"unapproved local mirror version: {version}")
    git(source, "merge-base", "--is-ancestor", previous, commit)
    # A previous release may have a different set of approved skills.
    prefixes = sorted(set(prefixes) | {f"skills/{skill.name}" for skill in local_skills})
    for prefix in prefixes:
        files = trees[prefix] if prefix in trees else read_tree(project / prefix)
        if files is not None:
            actual.update({f"{prefix}/{name}": contents for name, contents in files.items()})

    expected = snapshot(git, source, previous, prefixes)
    if actual != expected or snapshot(git, project, "HEAD", prefixes) != expected:
        differing = sorted(path for path in actual.keys() | expected.keys() if actual.get(path) != expected.get(path))
        details = ", ".join(differing[:6]) or "Git metadata or payload"
        raise DistributionError(f"local mirror differs from the approved snapshot: {details}")
    desired = snapshot(git, source, commit, prefixes)
    return prefixes, Mirror(expected, desired)


def apply_mirror(project, mirror):
    for name in mirror.changes:
        path = project / name
        if name in mirror.desired:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(mirror.desired[name])
        else:
            path.unlink()


def verify_mirror_index(git, project, mirror):
    for name in sorted(mirror.previous.keys() | mirror.desired.keys()):
        entry = git(project, "ls-files", "--stage", "--", name).split(maxsplit=3)
        if name not in mirror.desired:
            if entry:
                raise DistributionError(f"Git still tracks a removed mirror file: {name}")
        elif len(entry) != 4 or entry[0] != "100644" or entry[2] != "0" or git(project, "show", f":{name}", raw=True) != mirror.desired[name]:
            raise DistributionError(f"Git mirror payload changed mode or bytes: {name}")

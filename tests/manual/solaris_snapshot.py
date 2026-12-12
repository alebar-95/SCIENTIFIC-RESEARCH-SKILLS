"""Replay the scoped SOLARIS check from a pinned, read-only snapshot."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from distribution import DESTINATIONS, load_lock, run_distribution
from mirror import TOOLKIT
from validate import validate

UPSTREAM = "alebar-95/SOLARIS"
REVISION = "f71c12e1c114b4fe640854e8edfc603787dab6a1"
PUBLISHED = "7814b38d104f9025868e05490a70ed1fdb4ca436"
CANDIDATE = "f6746073db9915d09858dc7b2fa5e37406dbcc5b"
SOURCES = (
    "04_ROADMAP.md", "docs/tasks/S001-T02.md", "status.json",
    "CORE/data/prepare_spectra.py", "CORE/data/spectra.json", "CORE/tests/test_spectral_inputs.py",
)
PASSED = re.compile(r"(?m)^(test_\w+) \(.+\) \.\.\. ok\r?$")
RAN = re.compile(r"(?m)^Ran ([0-9]+) tests? in ")


def run(*argv, cwd=ROOT, timeout=60):
    return subprocess.check_output(argv, cwd=cwd, timeout=timeout)


def api(path):
    return json.loads(run("gh", "api", f"repos/{UPSTREAM}/{path}"))


def compare_managed_tree(tree):
    skills = load_lock(ROOT)
    roots = ("skills", *(root.as_posix() for root in DESTINATIONS))
    paths = tuple(f"{root}/{skill.name}" for root in roots for skill in skills)
    prefixes = tuple(f"{path}/" for path in paths)
    expected = {}
    for entry in run("git", "ls-tree", "-r", "-z", PUBLISHED, "--", *paths, *TOOLKIT).split(b"\0"):
        if entry:
            metadata, name = entry.decode("utf-8").split("\t", 1)
            expected[name] = tuple(metadata.split())
    actual = {
        name: (entry["mode"], entry["type"], entry["sha"])
        for name, entry in tree.items()
        if entry["type"] != "tree" and (name in TOOLKIT or name in paths or name.startswith(prefixes))
    }
    return {
        "published_snapshot": PUBLISHED,
        "compared_paths": len(actual.keys() | expected.keys()),
        "differences": sorted(name for name in actual.keys() | expected.keys() if actual.get(name) != expected.get(name)),
    }


def fetch_sources(snapshot):
    revision = api(f"git/commits/{REVISION}")
    tree_id = revision["tree"]["sha"]
    response = api(f"git/trees/{tree_id}?recursive=1")
    if revision["sha"] != REVISION or response["sha"] != tree_id or response["truncated"]:
        raise ValueError("the complete pinned source tree must be available")
    tree = {entry["path"]: entry for entry in response["tree"]}
    sources = {}
    for name in SOURCES:
        entry = tree[name]
        if (entry["type"], entry["mode"]) != ("blob", "100644"):
            raise ValueError(f"unexpected source file mode for {name}")
        oid = entry["sha"]
        response = api(f"git/blobs/{oid}")
        if response["encoding"] != "base64" or response["sha"] != oid:
            raise ValueError(f"unexpected blob response for {name}")
        raw = base64.b64decode("".join(response["content"].split()), validate=True)
        git_blob = b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
        if len(raw) != entry["size"] or hashlib.sha1(git_blob).hexdigest() != oid:
            raise ValueError(f"blob integrity check failed for {name}")
        path = snapshot / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        sources[name] = {"git_blob": oid, "sha256": hashlib.sha256(raw).hexdigest()}
    return sources, compare_managed_tree(tree)


def observations(context, report, report_dir):
    manifest = json.loads((report_dir / report["manifest"]["path"]).read_bytes())
    (check,) = manifest["checks"]
    record = check["log"]
    log = (report_dir / record["path"]).read_bytes()
    if record["truncated"] or hashlib.sha256(log).hexdigest() != record["sha256"]:
        raise RuntimeError("the saved check log is incomplete or differs from its manifest")
    text = log.decode("utf-8")
    passed = sorted(PASSED.findall(text))
    ran = RAN.findall(text)
    if not passed or ran != [str(len(passed))]:
        raise RuntimeError("the check log does not list every executed test as passed")
    return {
        "observed_context": {
            "sources": sorted(section["id"] for section in context["sections"] if section["status"] == "SELECTED"),
            "size_bytes": context["size_bytes"],
            "budget_bytes": context["budget"]["limit"],
            "budget_status": context["budget_status"],
        },
        "observed_verify": {
            "check_id": check["id"], "tool_version": check["tool_version"],
            "evidence_origin": check["evidence_origin"], "exit_code": check["exit_code"],
            "stage_gate_decision": manifest["stage_gate_decision"],
            "test_cases_passed": passed, "unittest_log_sha256": record["sha256"],
        },
    }


def replay(output):
    candidate = next(skill.current for skill in load_lock(ROOT) if skill.name == "research-core")
    if (candidate.version, candidate.commit) != ("2.0.0-rc.7", CANDIDATE):
        raise ValueError("the RC2-07 locked candidate is required")
    validate(ROOT, strict_inventory=True)
    output.mkdir()
    snapshot = output / "snapshot"
    snapshot.mkdir()
    sources, baseline = fetch_sources(snapshot)
    run("git", "init", "--quiet", "-b", "main", cwd=snapshot)
    run("git", "config", "core.autocrlf", "false", cwd=snapshot)
    shutil.copyfile(ROOT / "docs/rc2-08/solaris-profile.json", snapshot / "research-context.json")
    run_distribution(snapshot, source=ROOT, dry_run=False, allow_update=False)
    validate(snapshot, source=ROOT)
    run("git", "add", "--all", cwd=snapshot)
    run("git", "-c", "user.name=Pilot replay", "-c", "user.email=pilot@example.invalid",
        "-c", "commit.gpgSign=false", "commit", "--quiet", "-m", "Pinned SOLARIS inputs and pilot runtime", cwd=snapshot)
    revision = run("git", "rev-parse", "HEAD", cwd=snapshot).decode("ascii").strip()
    script = snapshot / ".agents/skills/research-core/scripts/research_core.py"
    args = ("--project-root", str(snapshot), "--revision", revision, "--task", "S001-T02")
    context = run(sys.executable, "-I", "-B", str(script), "context", *args, cwd=output)
    (output / "context.json").write_bytes(context)
    context = json.loads(context)
    if context["state"] != "COMPLETE":
        raise RuntimeError("selective context is incomplete")
    verify = run(sys.executable, "-I", "-B", str(script), "verify", *args, "--no-cache",
                 "--report-dir", str(output / "verify"), "--save-logs", cwd=output, timeout=90)
    (output / "verification.json").write_bytes(verify)
    report = json.loads(verify)
    if report["state"] != "PASS":
        raise RuntimeError("input check did not pass")
    summary = {
        "source_revision": REVISION, "snapshot_revision": revision,
        "sources": sources, "managed_baseline": baseline,
        "candidate_commit": CANDIDATE, "launcher_python": sys.version.split()[0],
        "context_state": "COMPLETE", "verify_state": report["state"],
        **observations(context, report, output / "verify"),
    }
    (output / "receipt.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path, help="new directory outside the source checkout")
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.is_relative_to(ROOT):
        parser.error("output must be outside the source checkout")
    print(json.dumps(replay(output), indent=2))


if __name__ == "__main__":
    main()

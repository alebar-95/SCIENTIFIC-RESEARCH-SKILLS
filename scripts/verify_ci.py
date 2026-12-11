"""Choose central verification from the changed Git paths."""

import argparse
import os
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")


def select_task(root, base, revision):
    if not SHA.fullmatch(base) or not SHA.fullmatch(revision):
        return "ci-full"
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    try:
        changes = subprocess.run(
            ["git", "--no-replace-objects", "-C", str(root), "diff", "--no-ext-diff",
             "--name-only", "-z", "--no-renames", base, revision, "--"],
            env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return "ci-full"
    paths = changes.rstrip(b"\0").split(b"\0")
    if changes and all(path in {b"README.md", b"CHANGELOG.md"}
                       or (path.startswith(b"docs/") and path.endswith(b".md")) for path in paths):
        return "ci-quick"
    return "ci-full"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    print(select_task(ROOT, args.base, args.revision))


if __name__ == "__main__":
    main()

"""Validate approved skill structure and identical installed copies without writing."""

import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import argparse
import re
from pathlib import Path

from distribution import (
    DESTINATIONS,
    ROOT,
    DistributionError,
    hashes,
    load_lock,
    read_tree,
    verified_source,
)

CORE_REFERENCES = {
    "scientific-method",
    "context-management",
    "model-selection",
    "resource-management",
    "skill-routing",
    "simulation-validation",
    "manufacturing-feasibility",
    "cross-agent-handoff",
    "project-continuity",
    "scientific-audit",
    "source-validation",
}


def validate_skill(skill, files):
    text = files["SKILL.md"].decode("utf-8")
    parts = re.fullmatch(r"---\n(.*?)\n---\n(.*)", text, flags=re.S)
    if not parts:
        raise DistributionError(f"{skill.name}: missing YAML frontmatter")
    frontmatter, body = parts.groups()

    # The approved inventory uses plain, single-line scalars for these keys.
    for key, limit in (("name", 64), ("description", 1024), ("compatibility", 500)):
        matches = re.findall(rf"^{key}: ([^\n]+)$", frontmatter, re.M)
        if key == "compatibility" and not matches:
            continue
        if len(matches) != 1 or not 0 < len(matches[0].strip()) <= limit:
            raise DistributionError(f"{skill.name}: invalid {key} in SKILL.md")
        if key == "name" and matches[0] != skill.name:
            raise DistributionError(f"{skill.name}: name must match its directory")
    if not body.strip():
        raise DistributionError(f"{skill.name}: empty instructions")

    links = set(re.findall(r"\]\((references/[^)\s#]+)(?:#[^)]*)?\)", body))
    if missing := links - files.keys():
        raise DistributionError(f"{skill.name}: broken references: {', '.join(sorted(missing))}")
    if skill.name == "research-core":
        references = CORE_REFERENCES
        if skill.current.version == "1.0.0":
            references = references - {"context-management"}
        expected = {f"references/{name}.md" for name in references}
        if missing := expected - links:
            raise DistributionError(f"{skill.name}: missing reference routes: {', '.join(sorted(missing))}")
        if f'  version: "{skill.current.version}"' not in frontmatter.splitlines():
            raise DistributionError(f"{skill.name}: metadata version differs from lockfile")
        if skill.current.license != "LicenseRef-Proprietary" or "license: LICENSE.txt" not in frontmatter.splitlines() or "LICENSE.txt" not in files:
            raise DistributionError(f"{skill.name}: proprietary license notice not linked")


def validate(target, source=ROOT):
    skills = load_lock(source)
    for skill in skills:
        files = verified_source(source, skill)
        validate_skill(skill, files)
        for destination in DESTINATIONS:
            path = target / destination / skill.name
            installed = read_tree(path)
            if installed is None or hashes(installed) != skill.current.files:
                raise DistributionError(f"missing or divergent copy: {path}")
    return len(skills)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=ROOT, help="existing project directory (default: this repository)")
    parser.add_argument("--dry-run", action="store_true", help="same read-only validation as the default")
    args = parser.parse_args()
    try:
        count = validate(args.target.absolute())
    except (DistributionError, OSError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")
    print(f"Verified {count} approved skills in {len(DESTINATIONS)} destinations.")


if __name__ == "__main__":
    main()

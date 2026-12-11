"""Validate approved skill structure and identical installed copies without writing."""

import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import argparse
import os
import re
from pathlib import Path

from distribution import (
    DESTINATIONS,
    ROOT,
    DistributionError,
    hashes,
    load_lock,
    path_kind,
    read_tree,
    require_directory_path,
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


def is_central_checkout(root):
    # These files belong to the distribution service and are absent from its mirrors.
    for marker in ("scripts/rollout.py", ".github/workflows/distribute-skills.yml"):
        path = root / marker
        try:
            require_directory_path(path.parent)
            if path_kind(path) != "file":
                return False
        except DistributionError:
            return False
    return True


def unapproved_inventory(root, skills):
    approved = {
        directory / skill.name / "SKILL.md"
        for directory in (Path("skills"), *DESTINATIONS)
        for skill in skills
    }
    host_roots = {destination.parts[0] for destination in DESTINATIONS}
    issues = []

    def in_discovery(path):
        parts = path.parts
        return parts[:1] == ("skills",) or any(
            host in host_roots and child == "skills"
            for host, child in zip(parts, parts[1:])
        )

    def scan_error(error):
        path = Path(error.filename).relative_to(root)
        issues.append(f"could not inspect skill inventory directory: {path.as_posix()}")

    # Enumerate local names to find nested discovery roots, without reading skill
    # contents or walking through links, reparse points or Git internals.
    for directory, subdirectories, files in os.walk(root, onerror=scan_error):
        relative = Path(directory).relative_to(root)
        candidates = sorted(subdirectories)
        subdirectories.clear()
        for name in candidates:
            if name == ".git":
                continue
            child = relative / name
            try:
                if path_kind(root / child) == "directory":
                    subdirectories.append(name)
            except DistributionError:
                if in_discovery(child) or name in host_roots:
                    issues.append(f"unsafe skill discovery path: {child.as_posix()}")
        if in_discovery(relative):
            for name in files:
                skill_file = relative / name
                if name.casefold() == "skill.md" and skill_file not in approved:
                    issues.append(f"skill outside the lockfile: {skill_file.as_posix()}")
    return sorted(issues)


def validate(target, source=ROOT, *, strict_inventory=None):
    target = Path(os.path.abspath(target))
    source = Path(os.path.abspath(source))
    skills = load_lock(source)
    for skill in skills:
        files = verified_source(source, skill)
        validate_skill(skill, files)
        for destination in DESTINATIONS:
            path = target / destination / skill.name
            installed = read_tree(path)
            if installed is None or hashes(installed) != skill.current.files:
                raise DistributionError(f"missing or divergent copy: {path}")
    issues = unapproved_inventory(target, skills)
    if strict_inventory is None:
        strict_inventory = target == source and is_central_checkout(source)
    if issues and strict_inventory:
        raise DistributionError("\n".join(issues))
    for issue in issues:
        print(f"warning: {issue}", file=sys.stderr)
    return len(skills)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=ROOT, help="existing project directory (default: this repository)")
    parser.add_argument("--dry-run", action="store_true", help="same read-only validation as the default")
    parser.add_argument(
        "--strict-inventory", action="store_true", default=None,
        help="reject unlocked skills (the default for the full central checkout)",
    )
    args = parser.parse_args()
    try:
        count = validate(args.target, strict_inventory=args.strict_inventory)
    except (DistributionError, OSError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")
    print(f"Verified {count} approved skills in {len(DESTINATIONS)} destinations.")


if __name__ == "__main__":
    main()

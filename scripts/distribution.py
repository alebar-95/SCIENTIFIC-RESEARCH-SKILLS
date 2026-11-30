"""Portable, offline distribution of lockfile-approved skill trees."""

import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATIONS = (Path(".agents/skills"), Path(".claude/skills"))
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FILE_PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
WINDOWS_RESERVED = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", re.I)


class DistributionError(Exception):
    pass


@dataclass(frozen=True)
class Release:
    origin: str
    path: str
    commit: str
    version: str
    license: str
    files: dict[str, str]
    source_paths: dict[str, str] = field(default_factory=dict)
    version_file: str | None = None


@dataclass(frozen=True)
class Skill:
    name: str
    current: Release
    previous: tuple[Release, ...]


@dataclass(frozen=True)
class Change:
    skill: Skill
    target: Path
    baseline: dict[str, str] | None
    files: dict[str, bytes]

    @property
    def action(self):
        if self.baseline == self.skill.current.files:
            return "unchanged"
        return "install" if self.baseline is None else "update"


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DistributionError(f"duplicate lockfile key: {key}")
        result[key] = value
    return result


def valid_relative_path(path):
    return all(
        FILE_PART.fullmatch(part)
        and not part.endswith(".")
        and not WINDOWS_RESERVED.fullmatch(part.split(".")[0])
        for part in path.split("/")
    )


def parse_release(data, schema):
    optional = {"source_paths", "version_file"} if schema == 2 else set()
    required = set(Release.__annotations__) - {"source_paths", "version_file"}
    if not isinstance(data, dict) or not required <= data.keys() <= required | optional:
        raise DistributionError(f"release fields do not match schema {schema}")
    release = Release(**data)
    patterns = {
        "origin": r"https://github\.com/[\w.-]+/[\w.-]+",
        "commit": r"[a-f0-9]{40}",
        "version": r"[A-Za-z0-9][A-Za-z0-9.+_-]*",
        "license": r"[A-Za-z0-9][A-Za-z0-9.+_-]*",
    }
    for field, pattern in patterns.items():
        value = getattr(release, field)
        if not isinstance(value, str) or not re.fullmatch(pattern, value, re.ASCII):
            raise DistributionError(f"invalid release {field}: {value!r}")
    if not isinstance(release.path, str) or not valid_relative_path(release.path):
        raise DistributionError("invalid upstream skill path")
    files = release.files
    if not isinstance(files, dict) or "SKILL.md" not in files:
        raise DistributionError("release must inventory SKILL.md")
    for path, digest in files.items():
        if not valid_relative_path(path) or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise DistributionError(f"invalid portable path or SHA-256: {path}")
    check_path_collisions(files)
    if not isinstance(release.source_paths, dict) or any(
        path not in files or not isinstance(source, str) or not valid_relative_path(source)
        for path, source in release.source_paths.items()
    ):
        raise DistributionError("invalid upstream file mapping")
    version_file = release.version_file
    if version_file is not None and (not isinstance(version_file, str) or not valid_relative_path(version_file)):
        raise DistributionError("invalid upstream version file")
    if not any(path.split("/")[-1].startswith("LICENSE") for path in files):
        raise DistributionError("release must include its license notice")
    return release


def check_path_collisions(files):
    spellings = {}
    folded_files = {path.casefold() for path in files}
    for path in files:
        directory = Path(path).parent
        for component_path in (path, *(parent.as_posix() for parent in (directory, *directory.parents) if parent != Path("."))):
            folded = component_path.casefold()
            if spellings.setdefault(folded, component_path) != component_path:
                raise DistributionError(f"case-insensitive path collision: {path}")
            if component_path != path and folded in folded_files:
                raise DistributionError(f"file/directory path collision: {path}")


def load_lock(root):
    path = root / "skills-lock.json"
    if path_kind(path) != "file":
        raise DistributionError(f"missing lockfile: {path}")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or set(data) != {"schema", "skills"} or type(data["schema"]) is not int or data["schema"] not in (1, 2):
        raise DistributionError("unsupported lockfile schema")
    if not isinstance(data["skills"], dict) or "research-core" not in data["skills"]:
        raise DistributionError("lockfile must include research-core")
    skills = []
    for name, item in sorted(data["skills"].items()):
        if len(name) > 64 or not NAME.fullmatch(name):
            raise DistributionError(f"invalid skill name: {name}")
        if not isinstance(item, dict) or set(item) != {"current", "previous"} or not isinstance(item["previous"], list):
            raise DistributionError(f"{name}: expected current and previous releases")
        schema = data["schema"]
        current = parse_release(item["current"], schema)
        previous = tuple(parse_release(record, schema) for record in item["previous"])
        skills.append(Skill(name, current, previous))
    return skills


def path_kind(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return "missing"
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise DistributionError(f"symbolic link or reparse point: {path}")
    if stat.S_ISDIR(info.st_mode):
        return "directory"
    if stat.S_ISREG(info.st_mode):
        return "file"
    raise DistributionError(f"unsupported filesystem entry: {path}")


def require_directory_path(path):
    for parent in (*reversed(path.parents), path):
        if path_kind(parent) == "file":
            raise DistributionError(f"expected a directory: {parent}")


def read_tree(path):
    require_directory_path(path)
    if path_kind(path) == "missing":
        return None
    files = {}

    def visit(directory):
        children = sorted(directory.iterdir())
        for child in children:
            if path_kind(child) == "directory":
                if not visit(child):
                    raise DistributionError(f"untracked empty directory: {child}")
            else:
                files[child.relative_to(path).as_posix()] = child.read_bytes()
        return bool(children)

    visit(path)
    return files


def hashes(files):
    return {path: hashlib.sha256(content).hexdigest() for path, content in files.items()}


def verified_source(root, skill):
    path = root / "skills" / skill.name
    files = read_tree(path)
    if files is None or hashes(files) != skill.current.files:
        raise DistributionError(f"canonical tree does not match the lockfile: {path}")
    return files


def reject_case_aliases(target, path):
    current = target
    for component in path.relative_to(target).parts:
        if path_kind(current) == "directory":
            for entry in current.iterdir():
                if entry.name.casefold() == component.casefold() and entry.name != component:
                    raise DistributionError(f"case-insensitive managed path conflict: {entry}")
        current /= component


def plan(source, target, *, allow_update):
    changes = []
    for skill in load_lock(source):
        files = verified_source(source, skill)
        for destination in DESTINATIONS:
            path = target / destination / skill.name
            reject_case_aliases(target, path)
            installed = read_tree(path)
            baseline = None if installed is None else hashes(installed)
            if baseline is not None and baseline != skill.current.files:
                if not any(baseline == release.files for release in skill.previous):
                    raise DistributionError(f"conflict at {path}: local content differs from all approved releases")
                if not allow_update:
                    raise DistributionError(f"approved older release at {path}: use sync.py to update it")
            changes.append(Change(skill, path, baseline, files))
    return changes


def apply_change(change):
    if change.action == "unchanged":
        return
    parent = change.target.parent
    parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".research-core-", dir=parent))
    backup = temporary / "previous"
    try:
        staged = temporary / "staged"
        for path, content in change.files.items():
            file = staged / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(content)
        if hashes(read_tree(staged)) != change.skill.current.files:
            raise DistributionError(f"staged tree failed verification: {change.target}")

        installed = read_tree(change.target)
        if (None if installed is None else hashes(installed)) != change.baseline:
            raise DistributionError(f"destination changed during distribution: {change.target}")
        if installed is None:
            staged.rename(change.target)
            return
        change.target.rename(backup)
        try:
            staged.rename(change.target)
        except BaseException:
            try:
                backup.rename(change.target)
            except OSError:
                raise DistributionError(f"automatic rollback failed; previous copy preserved in {backup}") from None
            raise
        else:
            shutil.rmtree(backup)
    finally:
        if not backup.exists():
            shutil.rmtree(temporary)


def run_distribution(target, *, dry_run, allow_update, source=ROOT):
    target = Path(os.path.abspath(target))
    require_directory_path(target)
    if not target.is_dir():
        raise DistributionError(f"target project directory must exist: {target}")
    if dry_run:
        changes = plan(source, target, allow_update=allow_update)
    else:
        lock = target / ".research-core-sync.lock"
        try:
            lock.mkdir()
        except FileExistsError as exc:
            raise DistributionError(f"another distribution may be active: {lock}") from exc
        try:
            changes = plan(source, target, allow_update=allow_update)
            for change in changes:
                apply_change(change)
        finally:
            lock.rmdir()
    return [f"{change.action}: {change.target.relative_to(target).as_posix()}" for change in changes]

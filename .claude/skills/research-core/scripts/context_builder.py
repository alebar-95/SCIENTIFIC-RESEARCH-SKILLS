"""Build a read-only index of explicitly mapped research context."""

import hashlib
import json
import os
import re
import subprocess
import unicodedata
from pathlib import PurePosixPath


SCHEMA_VERSION = "1.0"
LEVELS = ("L0", "L1", "L2", "L3")
MAX_BLOB_BYTES = 256 * 1024
MAX_SOURCES = 64
MAX_DEPENDENCIES = 64
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
SHA = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", re.I)
TASK_STATES = {"proposed", "approved", "in_progress", "in_review", "closed", "blocked", "unknown"}


class InvalidProfile(ValueError):
    """The input cannot be interpreted safely and unambiguously."""


class Unavailable(Exception):
    """An input or prerequisite is unavailable at the requested revision."""


def identifier(value, label):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise InvalidProfile(f"{label} must be a portable identifier")
    return value


def locator_path(value):
    if not isinstance(value, str) or not value or len(value) > 512:
        raise InvalidProfile("invalid repository-relative locator")
    for part in value.split("/"):
        if (part in {"", ".", ".."} or part.endswith((".", " "))
                or re.search(r'[\\:*?"<>|\x00-\x1f\x7f\ud800-\udfff]', part)
                or DEVICE.fullmatch(part.split(".")[0])
                or part.casefold() in {".git", ".ssh", ".aws", ".netrc"}
                or part.casefold() == ".env" or part.casefold().startswith(".env.")):
            raise InvalidProfile("unsafe repository-relative locator")
    return value


def json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidProfile("duplicate key in JSON input")
        result[key] = value
    return result


def invalid_constant(_):
    raise InvalidProfile("nonfinite number in JSON input")


def read_json(contents):
    try:
        return json.loads(contents.decode("utf-8"), object_pairs_hook=json_object,
                          parse_constant=invalid_constant)
    except (UnicodeError, ValueError, RecursionError):
        raise InvalidProfile("expected unambiguous UTF-8 JSON") from None


def mapping(value, label):
    if not isinstance(value, dict):
        raise InvalidProfile(f"{label} must be a JSON object")
    return value


def array(value, label, maximum):
    if not isinstance(value, list) or len(value) > maximum:
        raise InvalidProfile(f"{label} must be an array of at most {maximum} entries")
    return value


class Revision:
    """Read immutable blobs without scanning the worktree or fetching objects."""

    def __init__(self, root, sha):
        if not SHA.fullmatch(sha):
            raise InvalidProfile("revision must be a complete lowercase Git commit ID")
        self.root = root
        self.sha = sha
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
        self.cache = {}
        if self.git("rev-parse", "--show-prefix", "--is-inside-work-tree") != b"\ntrue\n":
            raise Unavailable("use the root of a Git checkout")
        if self.git("cat-file", "-t", sha) != b"commit\n":
            raise Unavailable("the requested commit is unavailable")

    def git(self, *args):
        try:
            return subprocess.run(
                ["git", "--no-replace-objects", "--literal-pathspecs", "-c", "core.fsmonitor=false",
                 "-C", str(self.root), *args],
                env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=15,
            ).stdout
        except (OSError, subprocess.SubprocessError):
            raise Unavailable("Git checkout, command, or requested object is unavailable") from None

    def blob(self, path):
        if path not in self.cache:
            self.cache[path] = self.read_blob(path)
        return self.cache[path]

    def read_blob(self, path, *, revision=None, max_bytes=MAX_BLOB_BYTES):
        records = self.git("ls-tree", "-z", "-l", "--full-tree", revision or self.sha, "--", path)
        for record in records.rstrip(b"\0").split(b"\0"):
            header, _, name = record.partition(b"\t")
            if name != path.encode("utf-8"):
                continue
            mode, kind, oid, size = header.split()
            if kind != b"blob" or mode not in {b"100644", b"100755"}:
                raise Unavailable("locator is not a regular Git blob")
            if not size.isdigit():
                raise Unavailable("blob is unavailable in the local object store")
            if int(size) > max_bytes:
                raise Unavailable("locator exceeds the single-blob byte limit")
            contents = self.git("cat-file", "blob", oid.decode("ascii"))
            if len(contents) != int(size):
                raise Unavailable("blob size is inconsistent")
            return contents
        raise Unavailable("locator is absent at the pinned revision")


def markdown_section(text, anchor):
    headings = []
    fence = None
    for index, line in enumerate(text.splitlines(keepends=True)):
        if match := re.match(r"^ {0,3}(`{3,}|~{3,})(.*)", line):
            marker, tail = match.groups()
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence) and not tail.strip():
                fence = None
            continue
        if fence is None and (match := re.match(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$", line)):
            title = re.sub(r"[ \t]+#+$", "", match[2]).strip()
            headings.append((index, len(match[1]), title))
    matches = [(index, depth) for index, depth, title in headings if title == anchor]
    if len(matches) != 1:
        raise Unavailable("Markdown heading is missing or ambiguous")
    start, level = matches[0]
    end = next((index for index, depth, _ in headings if index > start and depth <= level), None)
    return "".join(text.splitlines(keepends=True)[start:end]).encode("utf-8")


def pointer_value(value, anchor):
    if anchor == "":
        return value
    if not anchor.startswith("/") or re.search(r"~(?![01])", anchor):
        raise Unavailable("expected a JSON Pointer")
    for segment in anchor[1:].split("/"):
        key = segment.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict) and key in value:
            value = value[key]
        elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]{0,8}", key) and int(key) < len(value):
            value = value[int(key)]
        else:
            raise Unavailable("JSON Pointer is absent")
    return value


def json_selection(contents, anchor):
    value = pointer_value(read_json(contents), anchor)
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def selection(contents, path, anchor):
    suffix = PurePosixPath(path).suffix.lower()
    if suffix not in {".md", ".markdown", ".txt", ".json"}:
        raise Unavailable("use an explicitly mapped Markdown, text or JSON source")
    text = contents.decode("utf-8")
    if "\x00" in text:
        raise Unavailable("binary sources are locator-only")
    if anchor is None:
        return contents
    if suffix in {".md", ".markdown"}:
        return markdown_section(text, anchor)
    if suffix == ".json":
        return json_selection(contents, anchor)
    raise Unavailable("this text format has no supported anchor syntax")


def structured_record(contents, path, anchor, label):
    if PurePosixPath(path).suffix.lower() == ".json":
        return pointer_value(read_json(contents), anchor or "")
    if PurePosixPath(path).suffix.lower() not in {".md", ".markdown"}:
        raise InvalidProfile("structured source must be Markdown or JSON")
    try:
        selected = selection(contents, path, anchor).decode("utf-8")
    except UnicodeError:
        raise InvalidProfile("structured Markdown must be UTF-8") from None
    marker = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
    blocks = []
    fence = None
    for line in selected.splitlines(keepends=True):
        match = marker.match(line)
        if fence is None:
            if match:
                fence, info = match.groups()
                data = [] if info.strip() == f"json {label}" else None
        elif match and match[1][0] == fence[0] and len(match[1]) >= len(fence) and not match[2].strip():
            if data is not None:
                blocks.append("".join(data).encode("utf-8"))
            fence = None
        elif data is not None:
            data.append(line)
    if len(blocks) != 1 or (fence and data is not None):
        raise InvalidProfile(f"expected a single complete {label} JSON block; review Markdown manually")
    return read_json(blocks[0])


def source_entry(raw):
    source = mapping(raw, "source")
    level = source.get("level")
    if level not in LEVELS:
        raise InvalidProfile("source level must be L0, L1, L2, or L3")
    anchor = source.get("anchor")
    if anchor is not None and (not isinstance(anchor, str) or not anchor or len(anchor) > 256
                               or re.search(r"[\x00-\x1f\x7f]", anchor)):
        raise InvalidProfile("invalid source anchor")
    required = source.get("required", False)
    if type(required) is not bool or (level == "L3" and required):
        raise InvalidProfile("required must be boolean and L3 sources are locator-only")
    return {"id": identifier(source.get("id"), "source id"), "level": level,
            "path": locator_path(source.get("path")), "anchor": anchor, "required": required}


def projected_agent(profile, *, agent=None):
    policy = mapping(profile.get("model_policy", {}), "model_policy")
    allow_id = policy.get("allow_model_id", False)
    key = policy.get("capability_key", "capability_tier")
    if type(allow_id) is not bool or key not in ("capability_tier", "model_tier"):
        raise InvalidProfile("invalid model persistence policy")
    agent = mapping(profile.get("agent", {}) if agent is None else agent, "agent")
    result = {}
    for kind in ("recommended", "observed"):
        if kind not in agent:
            continue
        fields = mapping(agent[kind], kind)
        if not allow_id and "model_id" in fields:
            raise InvalidProfile("model_id is forbidden by the persistence policy")
        if ("capability_tier" in fields and "model_tier" in fields
                and fields["capability_tier"] != fields["model_tier"]):
            raise InvalidProfile("ambiguous capability tier")
        values = {key: fields.get("capability_tier", fields.get("model_tier")),
                  "reasoning_effort": fields.get("reasoning_effort")}
        if allow_id:
            values["model_id"] = fields.get("model_id")
        if any(value is not None and (not isinstance(value, str) or len(value) > 128
                                      or re.search(r"[\x00-\x1f\x7f]", value))
               for value in values.values()):
            raise InvalidProfile("invalid model metadata")
        result[kind] = values
    return result


def read_profile(revision, path):
    profile = mapping(read_json(revision.blob(locator_path(path))), "profile")
    version = profile.get("schema_version")
    if not isinstance(version, str) or not re.fullmatch(r"1\.[0-9]+", version):
        raise InvalidProfile("unsupported profile schema_version, expected major version 1")
    identifier(profile.get("project"), "project")
    mapping(profile.get("tasks"), "tasks")
    return profile


def selected_sources(profile, task):
    sources = array(profile.get("sources", []), "profile sources", MAX_SOURCES)
    sources = sources + array(task.get("sources", []), "task sources", MAX_SOURCES)
    entries = [source_entry(raw) for raw in array(sources, "selected sources", MAX_SOURCES)]
    if len({row["id"] for row in entries}) != len(entries):
        raise InvalidProfile("duplicate source id in the selected task")
    spellings = {}
    for row in entries:
        path = row["path"]
        portable = unicodedata.normalize("NFC", path).casefold()
        if spellings.setdefault(portable, path) != path:
            raise InvalidProfile("ambiguous path aliases in the selected task")
    return entries


def collect(revision, entries, budget):
    sections = []
    counted = set()
    size = 0
    for entry in sorted(entries, key=lambda row: (not row["required"], row["level"], row["id"])):
        row = dict(entry, revision=revision.sha)
        sections.append(row)
        if row["level"] == "L3":
            row.update(status="LOCATOR_ONLY", reason="raw evidence is opened on demand")
            continue
        path, anchor = row["path"], row["anchor"]
        try:
            contents = revision.blob(path)
            section_bytes = len(selection(contents, path, anchor))
        except (Unavailable, InvalidProfile, UnicodeError, ValueError, RecursionError) as exc:
            reason = str(exc) if isinstance(exc, (Unavailable, InvalidProfile)) else "invalid text source"
            row.update(status="UNAVAILABLE", reason=reason)
            continue
        additional = 0 if (path, anchor) in counted else section_bytes
        if (budget["unit"] == "bytes" and size + additional > budget["limit"]
                and not row["required"] and additional):
            row.update(status="OMITTED", reason="optional source exceeds byte budget")
            continue
        counted.add((path, anchor))
        size += additional
        row.update(status="SELECTED", source="git_blob", sha256=hashlib.sha256(contents).hexdigest(),
                   size_bytes=section_bytes)
    return sorted(sections, key=lambda row: (row["level"], row["id"])), size


def build(root, sha, profile_path, task_id, milestone=None):
    task_id = identifier(task_id, "task")
    if milestone is not None:
        milestone = identifier(milestone, "milestone")
    try:
        revision = Revision(root, sha)
        profile = read_profile(revision, profile_path)
    except Unavailable as exc:
        return {"schema_version": SCHEMA_VERSION, "state": "BLOCKED", "revision": sha,
                "task_id": task_id, "reason": str(exc),
                "next_action": "Make the pinned checkout and profile available or use the Markdown fallback."}
    projected = projected_agent(profile)
    tasks = profile["tasks"]
    result = {"schema_version": SCHEMA_VERSION, "kind": "context-index", "project": profile["project"],
              "task_id": task_id, "revision": sha, "profile": profile_path}
    if task_id not in tasks:
        return dict(result, state="INCOMPLETE", sections=[],
                    next_action="Map the requested task to its canonical records.")
    task = mapping(tasks[task_id], "task")
    declared = task.get("milestone")
    if declared is not None:
        declared = identifier(declared, "task milestone")
    if milestone is not None and declared != milestone:
        return dict(result, state="INCOMPLETE", sections=[],
                    next_action="Reconcile the requested milestone with the canonical task mapping.")
    entries = selected_sources(profile, task)
    budget = mapping(profile.get("budget", {"unit": "tokens", "limit": 6000}), "budget")
    unit, limit = budget.get("unit"), budget.get("limit")
    if unit not in ("bytes", "tokens") or type(limit) is not int or limit < 1:
        raise InvalidProfile("budget must specify bytes or tokens and a positive integer limit")
    budget = {"unit": unit, "limit": limit}
    deps = array(task.get("dependencies", []), "dependencies", MAX_DEPENDENCIES)
    dependency_ids = [identifier(item, "dependency") for item in deps]
    if task_id in dependency_ids or len(set(dependency_ids)) != len(dependency_ids):
        raise InvalidProfile("self-dependency or duplicate task dependency")
    dependencies = []
    for key in sorted(dependency_ids):
        record = tasks.get(key)
        state = "unresolved" if record is None else mapping(record, "dependency").get("state", "unknown")
        if not isinstance(state, str) or (state != "unresolved" and state not in TASK_STATES):
            raise InvalidProfile("unsupported dependency state")
        dependencies.append({"task_id": key, "state": state})
    sections, size = collect(revision, entries, budget)
    incomplete = (not any(row["level"] == "L1" and row["status"] == "SELECTED" for row in sections)
                  or any(row["required"] and row["status"] != "SELECTED" for row in sections)
                  or any(dep["state"] == "unresolved" for dep in dependencies))
    budget_status = ("INCOMPLETE" if unit == "tokens"
                     else "OVER_BUDGET" if size > limit else "WITHIN_BUDGET")
    result.update(state="INCOMPLETE" if incomplete else "COMPLETE", milestone_id=declared,
                  budget=budget, budget_status=budget_status, size_bytes=size,
                  sections=sections, dependencies=dependencies)
    if unit == "tokens":
        result["budget_reason"] = "UTF-8 byte measurements cannot be compared to tokens."
    if incomplete:
        result["next_action"] = "Resolve unavailable required locators, the task's L1 mapping, or missing dependencies."
    if projected:
        result["agent"] = projected
    return result

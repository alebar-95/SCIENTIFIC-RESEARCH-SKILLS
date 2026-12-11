"""Compute a pinned execution identity independently of reuse policy."""

from decimal import Decimal
import hashlib
import json
import re
import unicodedata

from checkpoint import DIGEST, MAX_ITEMS, check_blob, matches, text_value
from context_builder import (
    SHA, InvalidProfile, Revision, Unavailable, array, identifier, locator_path, mapping,
    projected_agent, read_profile, selected_sources, structured_record,
)


PROFILE = "fingerprint/1"
VERSION = "1.0"
REQUIRED_FIELDS = {
    "code", "inputs", "equations", "configuration", "units", "materials", "geometry", "mesh",
    "boundary_conditions", "initial_conditions", "solver", "tolerances", "seed", "precision", "environment",
}
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?")
MAX_ARRAY_DEPTH = 4


def require_v1(record, label):
    if not matches(record.get("schema_version"), re.compile(r"1\.[0-9]+")):
        raise InvalidProfile(f"unsupported {label} schema_version, expected major version 1")


def decimal_string(value):
    if not isinstance(value, str) or len(value) > 128 or not DECIMAL.fullmatch(value):
        raise InvalidProfile("quantities need a finite decimal string and an explicit unit")
    number = Decimal(value)
    if not number:
        return "0"
    plain = format(number, "f")
    if "." in plain:
        plain = plain.rstrip("0").rstrip(".")
    return plain


def decimal_array(value, depth=0):
    """Normalize a decimal string or a rectangular nested list of decimal strings."""
    if not isinstance(value, list):
        return decimal_string(value)
    if not value or len(value) > MAX_ITEMS or depth >= MAX_ARRAY_DEPTH:
        raise InvalidProfile("array quantities need nonempty nested lists of decimal strings")
    items = [decimal_array(item, depth + 1) for item in value]
    if len({json.dumps(shape(item)) for item in items}) != 1:
        raise InvalidProfile("array quantities must be rectangular")
    return items


def shape(value):
    return [len(value), *shape(value[0])] if isinstance(value, list) else []


def flat(value):
    return [scalar for item in value for scalar in flat(item)] if isinstance(value, list) else [value]


def quantity(value):
    if not isinstance(value, dict) or not text_value(value.get("unit")):
        raise InvalidProfile("quantities need an explicit unit")
    return {"value": decimal_array(value.get("value")), "unit": value["unit"]}


def normalize(value):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            normalized = unicodedata.normalize("NFC", key)
            if normalized in result:
                raise InvalidProfile("duplicate key after NFC normalization")
            result[normalized] = normalize(item)
        if "value" in result and "unit" in result:
            result.update(quantity(result))
        return result
    if isinstance(value, list):
        return [normalize(item) for item in value]
    if value is None:
        raise Unavailable("an execution or acceptance field is unknown")
    if isinstance(value, str) or type(value) in (bool, int):
        return value
    raise InvalidProfile("use structural integers or unit-bearing decimal strings, not JSON floats")


def canonical_bytes(value):
    try:
        return json.dumps(normalize(value), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except (UnicodeError, RecursionError):
        raise InvalidProfile("cannot encode canonical fingerprint data") from None


def canonical_digest(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def ids(values, field):
    result = [identifier(item, field) for item in array(values, field, MAX_ITEMS)]
    if len(set(result)) != len(result):
        raise InvalidProfile(f"duplicate {field}")
    return sorted(result)


def git_locator(value, revision):
    path = locator_path(value.get("path"))
    sha = value.get("revision", revision)
    digest = value.get("sha256")
    if not matches(sha, SHA) or not matches(digest, DIGEST):
        raise InvalidProfile("a Git artifact requires a complete revision and SHA-256")
    return dict(path=path, revision=sha, sha256=digest)


class TaskSources:
    """Open only the evidence and request mappings selected for one pinned task."""

    def __init__(self, root, sha, profile_path, task_id, milestone=None):
        self.task = identifier(task_id, "task")
        if milestone is not None:
            identifier(milestone, "milestone")
        self.git = Revision(root, sha)
        profile = read_profile(self.git, profile_path)
        projected_agent(profile)
        self.project = profile["project"]
        task = profile["tasks"].get(self.task)
        if task is None:
            raise Unavailable("map the requested task in the pinned profile")
        task = mapping(task, "task")
        if milestone is not None and task.get("milestone") != milestone:
            raise Unavailable("the requested milestone disagrees with the task mapping")
        if task.get("evidence") is None:
            raise Unavailable("map evidence or the run request for this task")
        self.adapter = mapping(task["evidence"], "evidence mapping")
        self.sources = {entry["id"]: entry for entry in selected_sources(profile, task)}
        self.paths = {profile_path}
        self.artifact_status = {}

    def verify_artifact(self, ref):
        key = (ref["path"], ref["revision"], ref["sha256"])
        if key not in self.artifact_status:
            self.artifact_status[key] = check_blob(self.git, *key)
        if ref["revision"] == self.git.sha:
            self.paths.add(ref["path"])
        return self.artifact_status[key]

    def read(self, mapping_field, label):
        source_id = self.adapter.get(mapping_field)
        if source_id is None:
            raise Unavailable(f"no {mapping_field} configured for this task")
        ident = identifier(source_id, mapping_field)
        source = self.sources.get(ident)
        if source is None or source["level"] != "L2":
            raise InvalidProfile(f"{mapping_field} must refer to an L2 source")
        path, anchor = source["path"], source["anchor"]
        data = self.git.blob(path)
        self.paths.add(path)
        locator = dict(path=path, anchor=anchor, revision=self.git.sha, sha256=hashlib.sha256(data).hexdigest())
        return structured_record(data, path, anchor, label), locator


class Execution:
    def __init__(self, sources, request):
        require_v1(request, "run request")
        self.target = identifier(request.get("target"), "target execution node")
        self.nodes = mapping(request.get("nodes"), "execution nodes")
        if len(self.nodes) > MAX_ITEMS:
            raise InvalidProfile("execution graph exceeds the node limit")
        self.sources = sources
        self.fingerprints = {}
        self.visiting = set()

    def files(self, raw, field, node_id):
        files = []
        seen = set()
        for value in array(raw, field, MAX_ITEMS):
            item = mapping(value, field)
            ident = identifier(item.get("id"), "execution file ID")
            if ident in seen:
                raise InvalidProfile(f"duplicate execution file ID at node {node_id}")
            seen.add(ident)
            ref = git_locator(item, self.sources.git.sha)
            status = self.sources.verify_artifact(ref)
            if status != "VERIFIED":
                raise Unavailable(f"{field} at node {node_id}: {status.lower()} Git artifact")
            if "revision" not in item:
                del ref["revision"]
            files.append(dict(id=ident, **ref))
        if not files:
            raise Unavailable(f"{field} at node {node_id} need a locator or an exclusion")
        return sorted(files, key=lambda row: row["id"])

    def dependencies(self, node, inputs, node_id):
        links = {}
        available = {item["id"] for item in inputs}
        for value in array(node.get("dependencies", []), "execution dependencies", MAX_ITEMS):
            item = mapping(value, "execution dependency")
            ident = identifier(item.get("id"), "execution dependency ID")
            if ident in links:
                raise InvalidProfile(f"duplicate execution dependency at node {node_id}")
            links[ident] = ids(item.get("input_ids", []), "consumed input ID")
            if not links[ident] or set(links[ident]) - available:
                raise Unavailable(f"dependency outputs are not bound to verified inputs at node {node_id}")
        return [
            {"id": ident, "execution_sha256": self.resolve(ident), "input_ids": links[ident]}
            for ident in sorted(links)
        ]

    def resolve(self, node_id):
        if node_id in self.fingerprints:
            return self.fingerprints[node_id]
        if node_id in self.visiting:
            raise Unavailable(f"execution dependency cycle at node {node_id}")
        if node_id not in self.nodes:
            raise Unavailable(f"execution dependency is missing: {node_id}")
        self.visiting.add(node_id)
        node = mapping(self.nodes[node_id], "execution node")
        execution = mapping(node.get("execution"), "execution fields").copy()
        excluded = mapping(node.get("not_applicable", {}), "exclusions")
        if excluded.keys() - REQUIRED_FIELDS or any(not text_value(reason) for reason in excluded.values()):
            raise InvalidProfile(f"invalid execution exclusions at node {node_id}")
        if excluded.keys() & execution.keys():
            raise InvalidProfile(f"declared and excluded execution fields overlap at node {node_id}")
        if missing := sorted(REQUIRED_FIELDS - execution.keys() - excluded.keys()):
            raise Unavailable(f"execution fields missing at node {node_id}: {', '.join(missing)}")
        if not any(execution.get(field) for field in ("code", "inputs", "equations", "configuration")):
            raise Unavailable(f"no code, inputs, equations or configuration identify node {node_id}")
        if "solver" in execution:
            solver = mapping(execution["solver"], "solver")
            if not (text_value(solver.get("name")) and text_value(solver.get("version"))
                    and isinstance(solver.get("options"), dict)):
                raise Unavailable(f"solver name, version and options are required at node {node_id}")
        if "units" in execution:
            units = mapping(execution["units"], "units")
            if not units or any(not text_value(unit) for unit in units.values()):
                raise Unavailable(f"units are missing at node {node_id}")
        # Validate the settings before opening any artifacts.
        canonical_bytes(execution)
        for field in ("code", "inputs"):
            if field in execution:
                execution[field] = self.files(execution[field], field, node_id)
        dependencies = self.dependencies(node, execution.get("inputs", []), node_id)
        digest = canonical_digest(dict(profile=PROFILE, execution=execution,
                                       not_applicable=sorted(excluded), dependencies=dependencies))
        self.fingerprints[node_id] = digest
        self.visiting.remove(node_id)
        return digest

    def result(self):
        digest = self.resolve(self.target)
        return dict(profile=PROFILE, target=self.target, execution_sha256=digest, nodes=self.fingerprints)


def blocked(kind, sha, task_id, exc):
    return dict(kind=kind, schema_version=VERSION, state="BLOCKED", revision=sha, task_id=task_id, reason=str(exc))


def build(root, sha, profile_path, task_id, milestone=None):
    try:
        sources = TaskSources(root, sha, profile_path, task_id, milestone)
        data, locator = sources.read("request_source_id", "research-run")
        execution = Execution(sources, mapping(data, "run request")).result()
    except Unavailable as exc:
        return blocked("run-fingerprint", sha, task_id, exc)
    return dict(kind="run-fingerprint", schema_version=VERSION, state="COMPLETE", revision=sha,
                task_id=task_id, project=sources.project, request=locator, **execution)

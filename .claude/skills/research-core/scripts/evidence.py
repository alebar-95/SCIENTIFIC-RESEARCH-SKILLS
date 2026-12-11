"""Index canonical evidence records and assess eligibility for scientific reuse."""

import re

from checkpoint import CLAIM_TYPES, DIGEST, MAX_ITEMS, matches, text_value
from context_builder import (
    SHA, InvalidProfile, Unavailable, array, identifier, locator_path, mapping, pointer_value, selection,
)
from run_fingerprint import (
    VERSION, Execution, TaskSources, blocked, canonical_digest, flat, git_locator, ids, quantity, require_v1,
    shape,
)


PURPOSES = ("routine", "independent", "convergence", "falsification", "regression", "diagnostic", "fresh_check")
RECORD_FIELDS = {
    "id", "task_id", "claim_id", "requirement_ids", "claim_type", "local_label", "source", "scope",
    "quantities", "artifacts", "run", "verification_state", "review_state", "validity", "checks",
    "dependencies", "supersedes",
}


def scope_digest(raw):
    scope = mapping(raw, "scope")
    if any(not isinstance(scope.get(key), dict) or not scope[key] for key in ("domain", "conditions")):
        raise Unavailable("explicit domain and conditions are required")
    return canonical_digest(scope)


def definition_digest(raw):
    if not isinstance(raw, dict) or not raw:
        raise Unavailable("an explicit acceptance criterion definition is required")
    return canonical_digest(raw)


def source_locator(raw, revision):
    if raw is None:
        return None
    source = mapping(raw, "source")
    if "path" in source:
        sha = source.get("revision", revision)
        anchor = source.get("anchor")
        if not matches(sha, SHA) or (anchor is not None and (not text_value(anchor) or len(anchor) > 256
                                                           or re.search(r"[\x00-\x1f\x7f]", anchor))):
            raise InvalidProfile("invalid source revision or anchor")
        return {"path": locator_path(source["path"]), "revision": sha, "anchor": anchor}
    reference = source.get("reference")
    if (not text_value(reference) or len(reference) > 256 or not re.fullmatch(
            r"(?:doi:10\.[0-9]{4,9}(?:\.[0-9]+)*/[^\s\x00-\x1f\x7f]+|[A-Za-z0-9][A-Za-z0-9._-]{0,127})", reference)):
        raise InvalidProfile("use a project source ID, DOI, or pinned repository locator")
    return {"reference": reference}


def measurements(raw):
    result = []
    for value in array(raw, "quantities", MAX_ITEMS):
        item = mapping(value, "quantity")
        measured = quantity(item)
        uncertainty = item.get("uncertainty")
        if uncertainty is not None:
            fields = mapping(uncertainty, "uncertainty")
            if "not_applicable" in fields:
                if not text_value(fields["not_applicable"]) or {"value", "unit"} & fields.keys():
                    raise InvalidProfile("uncertainty exclusions need an unambiguous justification")
                uncertainty = {"not_applicable": fields["not_applicable"]}
            else:
                uncertainty = quantity(fields)
                if any(scalar.startswith("-") for scalar in flat(uncertainty["value"])):
                    raise InvalidProfile("uncertainty magnitude must be nonnegative")
                if uncertainty["unit"] != measured["unit"]:
                    raise InvalidProfile("uncertainty has a different unit")
                if shape(uncertainty["value"]) not in ([], shape(measured["value"])):
                    raise InvalidProfile("uncertainty must be scalar or match the quantity's shape")
        result.append(dict(id=identifier(item.get("id"), "quantity ID"), **measured, uncertainty=uncertainty))
    ids([row["id"] for row in result], "quantity ID")
    return result


def quantities_known(record):
    quantities = record["quantities"]
    if not quantities and record["claim_type"] in ("numerical_result", "measurement"):
        return False
    return all(row["uncertainty"] is not None for row in quantities)


def normalized_artifacts(raw, revision):
    artifacts = {}
    for value in array(raw, "artifacts", MAX_ITEMS):
        item = mapping(value, "artifact")
        ident = identifier(item.get("id"), "artifact ID")
        if ident in artifacts:
            raise InvalidProfile("duplicate artifact ID")
        artifacts[ident] = dict(id=ident, **git_locator(item, revision))
    return artifacts


def normalized_checks(raw, artifacts):
    checks = {}
    for value in array(raw, "checks", MAX_ITEMS):
        item = mapping(value, "check")
        ident = identifier(item.get("id"), "criterion ID")
        if ident in checks:
            raise InvalidProfile("duplicate criterion ID")
        outcome = item.get("outcome")
        if outcome not in ("pass", "fail", "incomplete", "blocked", "skipped", "not_applicable", "unknown"):
            raise InvalidProfile("unsupported check outcome")
        proofs = ids(item.get("artifact_ids", []), "check artifact ID")
        if set(proofs) - artifacts.keys():
            raise InvalidProfile("check references an unknown artifact")
        definition = item.get("definition")
        checks[ident] = {
            "id": ident, "outcome": outcome, "artifact_ids": proofs,
            "definition_sha256": definition_digest(definition) if definition is not None else None,
        }
    return checks


def recorded_run(raw):
    if raw is None:
        return None
    run = mapping(raw, "run")
    sha = run.get("revision")
    digest = run.get("execution_sha256")
    outcome = run.get("outcome")
    if not matches(sha, SHA) or (digest is not None and not matches(digest, DIGEST)):
        raise InvalidProfile("historical run needs a complete Git revision and a SHA-256 or null")
    if outcome not in ("completed", "failed", "aborted", "unknown"):
        raise InvalidProfile("unsupported run outcome")
    target = run.get("target")
    return dict(id=identifier(run.get("id"), "run ID"), revision=sha, execution_sha256=digest, outcome=outcome,
                target=identifier(target, "historical node ID") if target is not None else None)


def normalized_record(value, revision):
    record = mapping(value, "evidence record")
    result = {field: identifier(record.get(field), field) for field in ("id", "task_id", "claim_id")}
    classification = record.get("claim_type")
    if not isinstance(classification, str) or classification not in CLAIM_TYPES:
        raise InvalidProfile("map the project's claim type to a supported category")
    label = record.get("local_label")
    if not text_value(label) or len(label) > 128 or re.search(r"[\x00-\x1f\x7f]", label):
        raise InvalidProfile("record the original project label")
    for field, options in (
        ("validity", ("active", "withdrawn", "unknown")),
        ("verification_state", ("verified", "validated", "unverified", "unknown")),
        ("review_state", ("accepted", "pending", "rejected", "unknown")),
    ):
        value = record.get(field)
        if value not in options:
            raise InvalidProfile(f"unsupported {field}")
        result[field] = value

    scope = record.get("scope")
    artifacts = normalized_artifacts(record.get("artifacts", []), revision)
    checks = normalized_checks(record.get("checks", []), artifacts)
    result.update(
        claim_type=classification, local_label=label, source=source_locator(record.get("source"), revision),
        scope_sha256=scope_digest(scope) if scope is not None else None,
        requirement_ids=ids(record.get("requirement_ids", []), "requirement ID"),
        quantities=measurements(record.get("quantities", [])),
        artifacts=list(artifacts.values()), checks=list(checks.values()), run=recorded_run(record.get("run")),
        dependencies=ids(record.get("dependencies", []), "evidence dependency ID"),
        supersedes=ids(record.get("supersedes", []), "superseded evidence ID"),
    )
    return result


def map_fields(raw, fields):
    source = mapping(raw, "evidence record")
    result = {key: source[key] for key in RECORD_FIELDS & source.keys()}
    for key in sorted(RECORD_FIELDS & fields.keys()):
        pointer = fields[key]
        if not isinstance(pointer, str) or len(pointer) > 256 or re.search(r"[\x00-\x1f\x7f]", pointer):
            raise InvalidProfile("evidence field mappings must use JSON Pointers")
        try:
            result[key] = pointer_value(source, pointer)
        except Unavailable:
            result.pop(key, None)
    return result


def linked_records(records, root, relations):
    ordered = []
    visiting = set()
    seen = set()

    def visit(ident):
        if ident in seen:
            return
        if ident in visiting:
            raise Unavailable(f"evidence relation cycle at {ident}")
        if ident not in records:
            raise Unavailable(f"evidence relation is missing: {ident}")
        visiting.add(ident)
        row = records[ident]
        for relation in relations:
            for ref in row[relation]:
                visit(ref)
        visiting.remove(ident)
        seen.add(ident)
        ordered.append(row)

    visit(root)
    return ordered


def registry(sources):
    data, locator = sources.read("source_id", "research-evidence")
    if isinstance(data, dict) and "schema_version" in data:
        require_v1(data, "evidence registry")
    pointer = sources.adapter.get("records_pointer", "" if isinstance(data, list) else "/records")
    if not isinstance(pointer, str) or len(pointer) > 256 or re.search(r"[\x00-\x1f\x7f]", pointer):
        raise InvalidProfile("records_pointer must be a JSON Pointer")
    fields = mapping(sources.adapter.get("fields", {}), "evidence field mapping")
    records, issues = {}, []
    for index, row in enumerate(array(pointer_value(data, pointer), "evidence records", MAX_ITEMS)):
        try:
            record = normalized_record(map_fields(row, fields), sources.git.sha)
        except (InvalidProfile, Unavailable) as exc:
            issues.append(dict(record_index=index, reason=str(exc)))
            continue
        if record["id"] in records:
            raise InvalidProfile("duplicate evidence ID")
        record["record"] = dict(locator, pointer=f"{pointer}/{index}")
        records[record["id"]] = record
    superseded = {ident for record in records.values() for ident in record["supersedes"]}
    for ident, record in records.items():
        record["effective_validity"] = "superseded" if ident in superseded else record["validity"]
        try:
            linked_records(records, ident, ("dependencies", "supersedes"))
        except Unavailable as exc:
            record["relation_issue"] = str(exc)
    return records, issues, locator


def index(root, sha, profile_path, task_id, milestone=None, *, claim=None):
    if claim is not None:
        identifier(claim, "claim ID")
    try:
        sources = TaskSources(root, sha, profile_path, task_id, milestone)
        records, issues, locator = registry(sources)
    except Unavailable as exc:
        return blocked("evidence-index", sha, task_id, exc)
    selected = [rows for _, rows in sorted(records.items()) if claim is None or rows["claim_id"] == claim]
    incomplete = issues or any("relation_issue" in row for row in selected)
    return dict(kind="evidence-index", schema_version=VERSION, state="INCOMPLETE" if incomplete else "COMPLETE",
                revision=sha, project=sources.project, task_id=task_id, source=locator, records=selected, issues=issues)


def requested_criteria(raw):
    criteria = {}
    fresh = False
    for value in array(raw, "acceptance criteria", MAX_ITEMS):
        item = mapping(value, "criterion")
        ident = identifier(item.get("id"), "criterion ID")
        if ident in criteria:
            raise InvalidProfile("duplicate requested criterion ID")
        fresh_required = item.get("fresh_required", False)
        if type(fresh_required) is not bool:
            raise InvalidProfile("fresh_required must be boolean")
        fresh |= fresh_required
        criteria[ident] = definition_digest(item.get("definition"))
    if not criteria:
        raise Unavailable("the current acceptance criteria are missing")
    return criteria, fresh


def verify_checkout(sources):
    revision = sources.git
    if revision.git("rev-parse", "--verify", "HEAD").decode("ascii").strip() != revision.sha:
        raise Unavailable("checkout HEAD differs from the requested revision")
    paths = sorted(sources.paths)
    for start in range(0, len(paths), 24):
        batch = paths[start:start + 24]
        entries = revision.git("ls-files", "-v", "-z", "--", *batch).split(b"\0")
        if any(entry[:1] == b"S" or entry[:1].islower() for entry in entries):
            raise Unavailable("scoped inputs or records are hidden from ordinary checkout checks")
        if revision.git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames",
                        "--ignore-submodules=dirty", "--", *batch):
            raise Unavailable("scoped inputs or records have uncommitted changes")
    if revision.git("rev-parse", "--verify", "HEAD").decode("ascii").strip() != revision.sha:
        raise Unavailable("checkout HEAD changed while checking reuse")


def refusal(report, code, reason, *, bypass=False):
    return dict(report, state="BLOCKED", decision="BYPASS" if bypass else "NO_REUSE",
                reason_code=code, reason=reason)


def verify_lineage(sources, records, ident):
    for record in linked_records(records, ident, ("dependencies",)):
        if "relation_issue" in record:
            raise Unavailable(record["relation_issue"])
        if record["effective_validity"] != "active":
            raise Unavailable(f"evidence is withdrawn, superseded or of unknown validity: {record['id']}")
        if (record["review_state"] != "accepted" or record["verification_state"] not in ("verified", "validated")
                or record["source"] is None):
            raise Unavailable(f"evidence lacks applicable verification, review or provenance: {record['id']}")
        if record["id"] != ident and (record["scope_sha256"] is None or not quantities_known(record)):
            raise Unavailable(f"a dependency lacks a known scope or quantitative uncertainty: {record['id']}")
        run = record["run"]
        if run is not None:
            if run["outcome"] != "completed":
                raise Unavailable(f"evidence refers to a run that did not complete: {record['id']}")
            try:
                sources.git.git("merge-base", "--is-ancestor", run["revision"], sources.git.sha)
            except Unavailable:
                raise Unavailable(f"original run revision is unavailable or outside this history: {record['id']}") from None
        if not record["artifacts"]:
            raise Unavailable(f"supporting artifacts are absent: {record['id']}")
        for artifact in record["artifacts"]:
            if (status := sources.verify_artifact(artifact)) != "VERIFIED":
                raise Unavailable(f"artifact {status.lower()}: {record['id']}/{artifact['id']}")
        source = record["source"]
        if "path" in source:
            verified = any(artifact["path"] == source["path"] and artifact["revision"] == source["revision"]
                           for artifact in record["artifacts"])
            if verified and source["anchor"] is None:
                continue
            try:
                if source["revision"] != sources.git.sha and not verified:
                    sources.git.git("merge-base", "--is-ancestor", source["revision"], sources.git.sha)
                contents = sources.git.read_blob(source["path"], revision=source["revision"])
                if source["anchor"] is not None:
                    selection(contents, source["path"], source["anchor"])
            except (ValueError, Unavailable):
                raise Unavailable(f"pinned provenance is unavailable: {record['id']}") from None
            if source["revision"] == sources.git.sha:
                sources.paths.add(source["path"])


def reuse(root, sha, profile_path, task_id, milestone=None, *, evidence_id, no_cache=False, purpose="routine"):
    identifier(task_id, "task")
    identifier(evidence_id, "evidence ID")
    if not matches(sha, SHA):
        raise InvalidProfile("revision must be a complete lowercase Git commit ID")
    kind = "reuse-assessment"
    report = dict(kind=kind, schema_version=VERSION, revision=sha, task_id=task_id, evidence_id=evidence_id)
    if no_cache or purpose != "routine":
        return refusal(report, "explicit_bypass", "This activity requires a new execution.", bypass=True)
    try:
        sources = TaskSources(root, sha, profile_path, task_id, milestone)
        report["project"] = sources.project
        data, locator = sources.read("request_source_id", "research-run")
        request = mapping(data, "run request")
        require_v1(request, "run request")
        policy = mapping(request.get("reuse", {}), "reuse policy")
        purpose = policy.get("purpose", "routine")
        if purpose not in PURPOSES:
            raise InvalidProfile("unsupported run purpose")
        if purpose != "routine" or policy.get("fresh_required") is True:
            return refusal(report, "fresh_required", "The pinned protocol requires a new execution.", bypass=True)
        if policy.get("allow_reuse") is not True or policy.get("fresh_required") is not False:
            return refusal(report, "policy", "Explicit reuse permission and a known freshness policy are required.")
        criteria, fresh = requested_criteria(policy.get("criteria", []))
        if fresh:
            return refusal(report, "fresh_required", "An acceptance criterion requires a new execution.", bypass=True)
        requirements = set(ids(policy.get("requirement_ids", []), "requested requirement ID"))
        if not requirements:
            raise Unavailable("the current requirement IDs are missing")
        scope = scope_digest(policy.get("scope"))
        records, issues, _ = registry(sources)
        if issues:
            raise Unavailable("resolve invalid evidence records in the pinned registry")
        record = records.get(evidence_id)
        if record is None:
            raise Unavailable("the requested evidence ID is absent")
        if record["scope_sha256"] != scope or not requirements.issubset(record["requirement_ids"]):
            return refusal(report, "applicability_changed", "Domain, conditions or requirement coverage differ.")
        checks = {check["id"]: check for check in record["checks"]}
        for ident, digest in sorted(criteria.items()):
            check = checks.get(ident)
            if check is None or check["definition_sha256"] != digest or check["outcome"] != "pass" or not check["artifact_ids"]:
                return refusal(report, "acceptance_unproven", f"Current criterion {ident} lacks a matching supported pass.")
        if not quantities_known(record):
            return refusal(report, "uncertainty_unknown", "Quantitative evidence lacks a value, uncertainty or justified exclusion.")
        run = record["run"]
        if run is None or run["outcome"] != "completed" or run["execution_sha256"] is None:
            return refusal(report, "no_completed_run", "A completed original run with a recorded fingerprint is required.")
        if record["effective_validity"] != "active":
            return refusal(report, "evidence_inactive", "The evidence is withdrawn, superseded or of unknown validity.")
        execution = Execution(sources, request)
        current = execution.result()
        report["request"] = locator
        report["execution"] = current
        if run["target"] != current["target"] or run["execution_sha256"] != current["execution_sha256"]:
            return refusal(report, "execution_changed", "The execution identity differs, including its transitive inputs.")
        verify_lineage(sources, records, evidence_id)
        verify_checkout(sources)
        return dict(report, state="COMPLETE", decision="REUSE", evidence_origin="reused", original_run=run,
                    record=record["record"], artifacts=record["artifacts"], scope_sha256=scope,
                    criterion_ids=sorted(criteria), requirement_ids=sorted(requirements))
    except Unavailable as exc:
        return refusal(report, "unverified", str(exc))

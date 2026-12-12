"""Project pinned usage observations and export the historical benchmark CSV."""

import csv
import hashlib
import io
import json
from datetime import datetime
from fractions import Fraction

from checkpoint import DIGEST, MAX_ITEMS, matches, text_value
from context_builder import (
    SHA, InvalidProfile, Revision, Unavailable, array, identifier, mapping, projected_agent, selected_sources,
    structured_record, read_profile,
)
from evidence import PURPOSES
from run_fingerprint import canonical_digest, decimal_string, ids, require_v1


VERSION = "1.0"
HOSTS = ("codex", "claude-code")
SURFACES = ("web", "local")
OUTCOMES = ("completed", "failed", "blocked", "refused", "aborted", "unknown")
CLASSES = ("T0", "T1", "T2", "T3", "T4")
DATASETS = ("observed", "synthetic")
RUBRIC = ("objective_gate", "scientific_correctness", "reproducibility", "uncertainty", "continuity")
SNAPSHOTS = ("quota_remaining_pct", "context_occupancy_pct")
CONFIG_FIELDS = ("environment_sha256", "tools_sha256", "permissions_sha256", "budget_sha256", "policy_sha256")
TOKEN_FIELDS = ("input_tokens", "output_tokens", "cached_input_tokens", "reasoning_tokens")
V1_COLUMNS = (
    "pair_id", "host", "surface", "revision", "case_id", "repeat", "arm", "model", "reasoning", "config_hash",
    "activation", "quality_0_to_10", "hard_failure", *TOKEN_FIELDS, "wall_seconds", "tool_calls",
    "redundant_calls", "duplicate_compute_seconds", "notes",
)
V1_METRICS = V1_COLUMNS[13:-1]
METRICS = {
    **dict.fromkeys(TOKEN_FIELDS, "tokens"),
    **dict.fromkeys(("tool_calls", "redundant_calls", "repeated_reads", "gates_accepted", "deliverables_accepted",
                     "checks_executed", "checks_reused"), "count"),
    **dict.fromkeys(("wall_seconds", "duplicate_compute_seconds", "resume_seconds", "activation_seconds",
                     "preparation_seconds", "review_seconds", "maintenance_seconds", "ci_runner_seconds",
                     "verification_seconds"), "s"),
    "storage_bytes": "bytes",
    **dict.fromkeys(SNAPSHOTS, "%"),
}
SOURCES = ("host_counter", "documented_trace", "manual", "verification_manifest", "fixture", "legacy_csv")
ACTIVATION = ("triggered", "not_triggered", "unknown")


def short_text(value, label):
    if not text_value(value) or len(value) > 160 or any(not char.isprintable() for char in value):
        raise InvalidProfile(f"{label} needs short printable text")
    return value


def choice(value, options, label):
    if value not in options:
        raise InvalidProfile(f"unsupported {label}")
    return value


def optional_flag(raw, field):
    value = raw.get(field)
    if value is not None and type(value) is not bool:
        raise InvalidProfile(f"{field} must be boolean or null")
    return value


def digest_value(value, pattern, label):
    if not matches(value, pattern):
        raise InvalidProfile(f"{label} needs a full digest or commit ID")
    return value


def utc_stamp(value):
    if not isinstance(value, str) or not value.endswith("Z") or "T" not in value:
        raise InvalidProfile("observation time must be an ISO 8601 UTC timestamp")
    try:
        datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise InvalidProfile("invalid UTC observation timestamp") from None
    return value


def observation(raw, dataset):
    row = mapping(raw, "usage observation")
    metric = identifier(row.get("metric"), "metric")
    if metric not in METRICS or row.get("unit") != METRICS[metric]:
        raise InvalidProfile("record a supported metric and its declared unit")
    unit = METRICS[metric]
    source = mapping(row.get("source"), "observation source")
    method = choice(source.get("kind"), SOURCES, "observation source kind")
    source_id = identifier(source.get("id"), "measurement source ID")
    if method == "fixture" and dataset != "synthetic":
        raise InvalidProfile("fixture counters belong to a synthetic run")
    window = identifier(row.get("window"), "measurement window")
    if metric in SNAPSHOTS and window == "run":
        raise InvalidProfile("quota and context snapshots need their own measurement window")
    timestamp = row.get("observed_at")
    if timestamp is not None or metric in SNAPSHOTS:
        timestamp = utc_stamp(timestamp)
    value = row.get("value")
    reason = None
    if value is None:
        reason = identifier(row.get("missing_reason"), "missing observation reason")
    else:
        if dataset == "observed" and metric in TOKEN_FIELDS and method not in ("host_counter", "documented_trace"):
            raise InvalidProfile("observed tokens require a documented counter or trace")
        if unit in ("tokens", "count", "bytes"):
            if type(value) is not int or value < 0:
                raise InvalidProfile("a measured count must be a nonnegative integer")
        else:
            value = decimal_string(str(value) if type(value) is int else value)
            if value.startswith("-") or (unit == "%" and Fraction(value) > 100):
                raise InvalidProfile("measurement outside its unit's range")
    return dict(metric=metric, unit=unit, value=value, source={"id": source_id, "kind": method},
                window=window, observed_at=timestamp, missing_reason=reason)


def assessment(raw):
    if raw is None:
        return None
    review = mapping(raw, "quality assessment")
    rubric = mapping(review.get("rubric", {}), "quality rubric")
    scores = {}
    for key in RUBRIC:
        value = rubric.get(key)
        if value is not None and (type(value) is not int or not 0 <= value <= 2):
            raise InvalidProfile("rubric scores must be integers between 0 and 2")
        scores[key] = value
    reference = review.get("record_id")
    return dict(rubric=scores, quality_0_to_10=sum(scores.values()) if None not in scores.values() else None,
                reviewers=ids(review.get("reviewers", []), "reviewer ID"),
                hard_failure=optional_flag(review, "hard_failure"),
                mandatory_met=optional_flag(review, "mandatory_met"),
                record_id=identifier(reference, "quality record ID") if reference is not None else None)


def pairing(raw):
    if raw is None:
        return None
    pair = mapping(raw, "paired run")
    repeat, order = pair.get("repeat"), pair.get("order")
    if type(repeat) is not int or repeat < 1 or type(order) is not int or order not in (1, 2):
        raise InvalidProfile("record the repetition and the observed order of the paired run")
    attestation = None
    if pair.get("attestation") is not None:
        record = mapping(pair["attestation"], "configuration attestation")
        attestation = {field: identifier(record.get(field), f"attestation {field}") for field in ("by", "record_id")}
    return dict(
        pair_id=identifier(pair.get("pair_id"), "pair ID"), case_id=identifier(pair.get("case_id"), "case ID"),
        arm=choice(pair.get("arm"), ("A", "B"), "benchmark arm"), repeat=repeat, order=order,
        skill_commit=digest_value(pair.get("skill_commit"), SHA, "skill commit"),
        fixture_sha256=digest_value(pair.get("fixture_sha256"), DIGEST, "fixture SHA-256"),
        protocol_revision=digest_value(pair.get("protocol_revision"), SHA, "frozen protocol revision"),
        fresh_session=optional_flag(pair, "fresh_session"), workspace_reset=optional_flag(pair, "workspace_reset"),
        attestation=attestation,
    )


def native_run(raw, profile):
    row = mapping(raw, "usage run")
    run = {key: identifier(row.get(key), key) for key in ("run_id", "task_id")}
    run.update(
        host=choice(row.get("host"), HOSTS, "host"), surface=choice(row.get("surface"), SURFACES, "surface"),
        revision=digest_value(row.get("revision"), SHA, "project revision"),
        dataset=choice(row.get("dataset", "observed"), DATASETS, "dataset"),
        outcome=choice(row.get("outcome", "unknown"), OUTCOMES, "run outcome"),
        activation=choice(row.get("activation", "unknown"), ACTIVATION, "activation observation"),
    )
    for field in ("host_build", "measurement_profile", "protocol_version", "author", "verification_source_id"):
        value = row.get(field)
        run[field] = identifier(value, field) if value is not None else None
    for field, options in (("purpose", PURPOSES), ("task_class", CLASSES)):
        run[field] = choice(row[field], options, field) if row.get(field) is not None else None
    model_policy = mapping(profile.get("model_policy", {}), "model policy")
    allow = model_policy.get("allow_model_id", False)
    agent = mapping(row.get("observed", {}), "observed capability")
    safe_agent = {key: agent[key] for key in ("capability_tier", "model_tier", "reasoning_effort", "model_id")
                  if key in agent and (key != "model_id" or allow)}
    run["observed"] = projected_agent(profile, agent={"observed": safe_agent})["observed"]
    configuration = mapping(row.get("configuration", {}), "run configuration")
    components = {key: digest_value(configuration[key], DIGEST, key) for key in CONFIG_FIELDS if key in configuration}
    tier = model_policy.get("capability_key", "capability_tier")
    run["config_hash"] = None
    if (len(components) == len(CONFIG_FIELDS) and run["host_build"] and run["measurement_profile"]
            and run["observed"][tier] and run["observed"]["reasoning_effort"]):
        run["config_hash"] = canonical_digest(dict(
            components=components, host=run["host"], surface=run["surface"], host_build=run["host_build"],
            measurement_profile=run["measurement_profile"],
            observed={key: value for key, value in run["observed"].items() if value is not None},
        ))
    run["quality"] = assessment(row.get("quality"))
    run["pair"] = pairing(row.get("pair"))
    return run, array(row.get("observations", []), "run observations", MAX_ITEMS)


def legacy_rows(data, profile):
    try:
        rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(rows.fieldnames or ()) != V1_COLUMNS:
            raise InvalidProfile("legacy CSV header differs from the v1 benchmark contract")
        for row in rows:
            if None in row or None in row.values():
                raise InvalidProfile("legacy CSV row does not match the v1 header")
            fields = {}
            for key in ("pair_id", "case_id", "repeat", "arm", "host", "surface", "revision", "activation"):
                fields[key] = short_text(row[key], key) if row[key] not in ("", "NA") else None
            identity = {key: value for key, value in fields.items() if key != "activation" and value is not None}
            status = row["hard_failure"].lower()
            score = legacy_number(row["quality_0_to_10"], "count")
            if score is not None and score > 10:
                raise InvalidProfile("legacy quality score is outside the rubric")
            quality = dict(quality_0_to_10=score, hard_failure={"true": True, "false": False, "1": True, "0": False}.get(status))
            observed = {}
            if profile.get("model_policy", {}).get("allow_model_id", False) and row["model"] not in ("", "NA"):
                observed["model_id"] = short_text(row["model"], "legacy model")
            if row["reasoning"] not in ("", "NA"):
                observed["reasoning_effort"] = short_text(row["reasoning"], "legacy reasoning")
            run = dict(**fields, run_id="legacy-" + canonical_digest(identity), task_id=None, dataset="legacy",
                       outcome="unknown", purpose=None, host_build=None, measurement_profile=None, protocol_version=None,
                       config_hash=None, task_class=None, pair=None, quality=quality, observed=observed)
            observations = [
                dict(metric=metric, unit=METRICS[metric], source={"kind": "legacy_csv", "id": "benchmark-v1"}, window="run",
                     value=legacy_number(row[metric], METRICS[metric]), missing_reason="legacy_unavailable")
                for metric in V1_METRICS
            ]
            yield run, observations
    except (UnicodeError, ValueError, csv.Error):
        raise InvalidProfile("invalid legacy benchmark CSV") from None


def legacy_number(value, unit):
    if value in ("", "NA"):
        return None
    decimal = decimal_string(value)
    if unit == "s":
        return decimal
    if not decimal.lstrip("-").isdigit() or decimal.startswith("-"):
        raise InvalidProfile("invalid legacy count")
    return int(decimal)


class Usage:
    def __init__(self, root, sha, profile_path):
        self.git = Revision(root, sha)
        self.profile = read_profile(self.git, profile_path)
        projected_agent(self.profile)
        if "usage" not in self.profile:
            raise Unavailable("map usage traces in the pinned profile")
        self.adapter = mapping(self.profile["usage"], "usage mapping")
        self.runs = {}
        self.observations = {}
        self.conflicts = set()
        self.run_conflicts = set()
        self.issues = []
        self.sources = []

    def source(self, source_id, task=None):
        name = identifier(source_id, "usage source ID")
        for entry in selected_sources(self.profile, task or {}):
            if entry["id"] == name:
                if entry["level"] != "L2":
                    raise Unavailable("select an L2 usage source")
                data = self.git.blob(entry["path"])
                return data, dict(id=name, path=entry["path"], anchor=entry["anchor"], revision=self.git.sha,
                                  sha256=hashlib.sha256(data).hexdigest())
        raise Unavailable("usage source is not mapped at this revision")

    def ingest(self, task_id=None):
        task = self.profile["tasks"].get(task_id, {})
        task = mapping(task, "usage task")
        for name in ids(self.adapter.get("source_ids", []), "usage source ID"):
            try:
                data, locator = self.source(name, task)
                self.sources.append(locator)
                legacy = locator["path"].lower().endswith(".csv")
                if legacy:
                    if locator["anchor"] is not None:
                        raise InvalidProfile("a legacy CSV source must select the whole file")
                    imported = legacy_rows(data, self.profile)
                else:
                    document = mapping(structured_record(data, locator["path"], locator["anchor"], "research-usage"),
                                       "usage trace")
                    require_v1(document, "usage trace")
                    for index, row in enumerate(array(document.get("runs"), "usage runs", 1024)):
                        if task_id is not None and isinstance(row, dict) and row.get("task_id") != task_id:
                            continue
                        try:
                            run, observations = native_run(row, self.profile)
                            self.add(run, observations)
                        except InvalidProfile as exc:
                            self.issues.append(dict(source_id=name, row_index=index, code="invalid_run", reason=str(exc)))
                    continue
                for run, observations in imported:
                    if task_id is not None and run["task_id"] != task_id:
                        continue
                    self.add(run, observations)
            except (InvalidProfile, Unavailable) as exc:
                self.issues.append(dict(source_id=name, code="invalid_source", reason=str(exc)))
        for run in sorted(self.runs.values(), key=lambda row: row["run_id"]):
            if run.get("verification_source_id") is not None:
                self.verification(run)

    def add(self, run, observations):
        ident = run["run_id"]
        if ident in self.run_conflicts:
            return
        if ident in self.runs and self.runs[ident] != run:
            self.run_conflicts.add(ident)
            del self.runs[ident]
            self.issues.append(dict(run_id=ident, code="conflicting_run"))
            return
        self.runs[ident] = run
        for raw in observations:
            try:
                row = observation(raw, run["dataset"])
            except InvalidProfile as exc:
                self.issues.append(dict(run_id=ident, code="invalid_observation", reason=str(exc)))
                continue
            key = ident, row["metric"], row["source"]["id"], row["window"]
            if key in self.conflicts:
                continue
            if key in self.observations and self.observations[key] != row:
                self.conflicts.add(key)
                del self.observations[key]
                self.issues.append(dict(run_id=ident, metric=row["metric"], code="conflicting_observation"))
            else:
                self.observations[key] = row

    def verification(self, run):
        try:
            task = mapping(self.profile["tasks"].get(run["task_id"], {}), "verification task")
            data, locator = self.source(run["verification_source_id"], task)
            report = mapping(structured_record(data, locator["path"], locator["anchor"], "research-verification"),
                             "verification manifest")
            require_v1(report, "verification manifest")
            if (report.get("kind") != "research-verification" or report.get("project") != self.profile["project"]
                    or report.get("revision") != run["revision"] or report.get("task_id") != run["task_id"]):
                raise Unavailable("the verification manifest does not describe the pinned run task")
            checks = [mapping(row, "reported check") for row in array(report.get("checks"), "reported checks", MAX_ITEMS)]
            ids([row.get("id") for row in checks], "reported check ID")
            origins = [row.get("evidence_origin") for row in checks]
            if any(origin not in ("executed_now", "reused", None) for origin in origins):
                raise InvalidProfile("unsupported check provenance")
            duration = report.get("duration_ms")
            if duration is not None and (type(duration) is not int or duration < 0):
                raise InvalidProfile("invalid recorded verification duration")
            values = {
                "verification_seconds": None if duration is None else f"{duration // 1000}.{duration % 1000:03d}",
                "checks_executed": origins.count("executed_now"), "checks_reused": origins.count("reused"),
            }
            if locator not in self.sources:
                self.sources.append(locator)
            self.add(run, [
                dict(metric=metric, unit=METRICS[metric], value=value, window="run",
                     source={"id": locator["id"], "kind": "verification_manifest"},
                     missing_reason="unobserved_duration")
                for metric, value in values.items()
            ])
        except (InvalidProfile, Unavailable) as exc:
            self.issues.append(dict(run_id=run["run_id"], code="verification_unavailable", reason=str(exc)))

    def rows(self):
        observations = {ident: [] for ident in self.runs}
        for (ident, _, _, _), row in sorted(self.observations.items()):
            if ident in observations:
                observations[ident].append(row)
        conflicts = {ident: set() for ident in self.runs}
        for ident, metric, _, _ in self.conflicts:
            if ident in conflicts:
                conflicts[ident].add(metric)
        return [
            dict(run, observations=observations[ident], conflicted_metrics=sorted(conflicts[ident]))
            for ident, run in sorted(self.runs.items())
        ]


def run_metric(run, metric):
    if metric in run["conflicted_metrics"]:
        return None, "conflict"
    values = [row for row in run["observations"] if row["metric"] == metric and row["window"] == "run"]
    if len(values) > 1:
        return None, "ambiguous_source"
    if not values:
        return None, "unobserved"
    return values[0]["value"], values[0]["missing_reason"]


def number(value):
    rounded = round(value, 9)
    if rounded.denominator == 1:
        return int(rounded)
    whole, fraction = divmod(int(abs(rounded) * 10**9), 10**9)
    sign = "-" if rounded < 0 else ""
    return f"{sign}{whole}.{fraction:09d}".rstrip("0")


def coverage(rows):
    groups = {}
    for run in rows:
        group = (run["dataset"], run["host"], run["surface"], run["host_build"], run["measurement_profile"])
        if not (run["host_build"] and run["measurement_profile"]):
            group += (run["run_id"],)
        groups.setdefault(group, []).append(run)
    result = []
    for key, cohort in groups.items():
        metrics = {}
        deliveries = [run_metric(run, "deliverables_accepted")[0] for run in cohort]
        denominator = sum(deliveries) if None not in deliveries else None
        for metric, unit in METRICS.items():
            if metric in SNAPSHOTS:
                continue
            readings = [run_metric(run, metric) for run in cohort]
            values = [Fraction(value) for value, _ in readings if value is not None]
            missing = {}
            for _, reason in readings:
                if reason is not None:
                    missing[reason] = missing.get(reason, 0) + 1
            total = sum(values, Fraction())
            entry = dict(unit=unit, observed=len(values), eligible=len(readings), missing=missing,
                         total_observed=number(total) if values else None)
            if metric in ("wall_seconds", "tool_calls", *TOKEN_FIELDS):
                entry["per_accepted_deliverable"] = number(total / denominator) if denominator and not missing else None
            metrics[metric] = entry
        result.append(dict(zip(("dataset", "host", "surface", "host_build", "measurement_profile", "run_id"), key),
                           accepted_deliverables=denominator, metrics=metrics))
    return result


def build(root, sha, profile_path, task_id=None):
    if task_id is not None:
        identifier(task_id, "usage task ID")
    result = dict(kind="usage-report", schema_version=VERSION, revision=sha, task_id=task_id)
    try:
        data = Usage(root, sha, profile_path)
        data.ingest(task_id)
        rows = data.rows()
        tier = data.profile.get("model_policy", {}).get("capability_key", "capability_tier")
        return dict(result, state="INCOMPLETE" if data.issues or not rows else "COMPLETE", project=data.profile["project"],
                    capability_key=tier, sources=data.sources, runs=rows, issues=data.issues, coverage=coverage(rows))
    except Unavailable as exc:
        return dict(result, state="BLOCKED", reason=str(exc))


def export_csv(report, *, legacy):
    metadata = ("run_id", "task_id", "host_build", "task_class", "protocol_version", "purpose", "outcome",
                "dataset", "measurement_profile")
    tier = report["capability_key"]
    extra_metrics = tuple(key for key in METRICS if key not in (*V1_METRICS, *SNAPSHOTS))
    extended = (*metadata, tier, *extra_metrics, "snapshots", "measurement_sources", "availability")
    stream = io.StringIO(newline="")
    columns = V1_COLUMNS if legacy else (*V1_COLUMNS, *extended)
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for run in report["runs"]:
        pair = run["pair"] or run
        quality = run["quality"] or {}
        row = {field: run.get(field) for field in ("host", "surface", "revision", "config_hash", "activation")}
        row.update({field: pair.get(field) for field in ("pair_id", "case_id", "repeat", "arm")})
        row.update(model=run["observed"].get("model_id"), reasoning=run["observed"].get("reasoning_effort"),
                   quality_0_to_10=quality.get("quality_0_to_10"), hard_failure=quality.get("hard_failure"), notes="")
        row.update({key: run_metric(run, key)[0] for key in V1_METRICS})
        if not legacy:
            row.update({key: run.get(key) for key in metadata})
            row[tier] = run["observed"].get(tier)
            row.update({key: run_metric(run, key)[0] for key in extra_metrics})
            row["snapshots"] = json.dumps([item for item in run["observations"] if item["metric"] in SNAPSHOTS],
                                          sort_keys=True)
            row["measurement_sources"] = json.dumps([
                {key: item[key] for key in ("metric", "unit", "source", "window", "observed_at")}
                for item in run["observations"]
            ], sort_keys=True)
            row["availability"] = json.dumps({key: run_metric(run, key)[1] for key in (*V1_METRICS, *extra_metrics)},
                                             sort_keys=True)
        writer.writerow({key: csv_cell(value)
                         for key, value in row.items()})
    return stream.getvalue()


def csv_cell(value):
    if value is None:
        return "NA"
    if type(value) is bool:
        return str(value).lower()
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value

"""Evaluate the frozen paired protocol using recorded quality and resource observations."""

import json
import random
from fractions import Fraction

from checkpoint import SHA
from context_builder import InvalidProfile, Unavailable, array, identifier, mapping, structured_record
from run_fingerprint import decimal_string, require_v1
from usage_tracker import HOSTS, METRICS, SNAPSHOTS, SURFACES, Usage, choice, digest_value, number, run_metric


VERSION = "1.0"


def positive_int(value, label, maximum):
    if type(value) is not int or not 1 <= value <= maximum:
        raise InvalidProfile(f"{label} needs a positive integer in range")
    return value


def protocol(raw):
    require_v1(raw, "benchmark protocol")
    name = identifier(raw.get("id"), "benchmark protocol ID")
    mode = choice(raw.get("mode"), ("pilot", "confirmatory"), "benchmark mode")
    approval = raw.get("approval")
    if approval is not None:
        approval = mapping(approval, "protocol approval")
        approval = {key: identifier(approval.get(key), f"approval {key}") for key in ("by", "record_id")}
    arms = mapping(raw.get("arms"), "benchmark arms")
    commits = {label: digest_value(arms.get(label), SHA, f"arm {label} skill commit") for label in ("A", "B")}
    if commits["A"] == commits["B"]:
        raise InvalidProfile("pin distinct baseline and candidate skill commits")
    pairs = {}
    scheduled = set()
    for spec in array(raw.get("pairs"), "scheduled pairs", 1024):
        pair = mapping(spec, "scheduled pair")
        ident = identifier(pair.get("id"), "scheduled pair ID")
        row = dict(id=ident, host=choice(pair.get("host"), HOSTS, "scheduled host"),
                   surface=choice(pair.get("surface"), SURFACES, "scheduled surface"),
                   task_id=identifier(pair.get("task_id"), "scheduled task"),
                   case_id=identifier(pair.get("case_id"), "scheduled case"),
                   repeat=positive_int(pair.get("repeat"), "scheduled repetition", 1024),
                   kind=choice(pair.get("kind"), ("research", "negative_control"), "case kind"),
                   first_arm=choice(pair.get("first_arm"), ("A", "B"), "first arm"))
        slot = tuple(row[key] for key in ("host", "surface", "task_id", "case_id", "repeat"))
        if ident in pairs or slot in scheduled:
            raise InvalidProfile("duplicate planned pair ID or slot")
        scheduled.add(slot)
        pairs[ident] = row
    weights = {}
    case_ids = {row["case_id"] for row in pairs.values() if row["kind"] == "research"}
    for key, value in mapping(raw.get("case_weights"), "case weights").items():
        weight = Fraction(decimal_string(value))
        if weight <= 0:
            raise InvalidProfile("case weight must be positive")
        weights[identifier(key, "case weight ID")] = weight
    if case_ids != weights.keys():
        raise InvalidProfile("record a weight for every planned research case")
    seed = raw.get("seed")
    if type(seed) is not int:
        raise InvalidProfile("record the bootstrap seed as an integer")
    return dict(id=name, mode=mode, approval=approval, arms=commits, pairs=pairs, weights=weights, seed=seed,
                min_clusters=positive_int(raw.get("min_clusters"), "minimum independent clusters", 1024),
                resamples=positive_int(raw.get("resamples"), "bootstrap resamples", 10000))


def canonical_record(record):
    return json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def frozen_protocol(git, locator, revision, current):
    """Compare the protocol record itself, so traces may share its document after the freeze."""
    try:
        git.git("merge-base", "--is-ancestor", revision, git.sha)
        contents = git.read_blob(locator["path"], revision=revision)
        record = structured_record(contents, locator["path"], locator["anchor"], "research-benchmark")
    except (InvalidProfile, Unavailable, ValueError, RecursionError):
        return False
    return canonical_record(record) == current


def independently_scored(run):
    quality = run["quality"]
    return bool(quality and quality["quality_0_to_10"] is not None and quality["record_id"]
                and run["author"] and len(quality["reviewers"]) >= 2 and run["author"] not in quality["reviewers"]
                and quality["hard_failure"] is not None and quality["mandatory_met"] is not None)


def pair_identity(spec, baseline, candidate, plan, frozen):
    a, b = baseline["pair"], candidate["pair"]
    reasons = []
    for run in (baseline, candidate):
        if any(run[key] != spec[key] for key in ("host", "surface", "task_id")):
            reasons.append("wrong_host_surface_or_task")
        if any(run["pair"][key] != spec[key] for key in ("case_id", "repeat")):
            reasons.append("wrong_case_or_repetition")
        if run["pair"]["skill_commit"] != plan["arms"][run["pair"]["arm"]]:
            reasons.append("wrong_skill_revision")
        if run["protocol_version"] != plan["id"]:
            reasons.append("wrong_protocol")
        if run["outcome"] == "unknown":
            reasons.append("unknown_run_outcome")
        expected_order = 1 if run["pair"]["arm"] == spec["first_arm"] else 2
        if run["pair"]["order"] != expected_order:
            reasons.append("wrong_arm_order")
        if run["pair"]["fresh_session"] is not True or run["pair"]["workspace_reset"] is not True:
            reasons.append("fresh_session_or_reset_unconfirmed")
    if a["fixture_sha256"] != b["fixture_sha256"] or baseline["revision"] != candidate["revision"]:
        reasons.append("project_input_changed")
    if a["protocol_revision"] != b["protocol_revision"] or not frozen(a["protocol_revision"]):
        reasons.append("protocol_not_frozen")
    if (baseline["config_hash"] is None or baseline["config_hash"] != candidate["config_hash"]
            or a["attestation"] is None or a["attestation"] != b["attestation"]):
        reasons.append("configuration_unconfirmed")
    if baseline["dataset"] != candidate["dataset"]:
        reasons.append("mixed_observation_sources")
    return sorted(set(reasons))


def compare_pair(spec, arms, plan, frozen):
    baseline = arms.get("A", [])
    candidate = arms.get("B", [])
    candidate_failure = any(
        run["quality"] and (run["quality"]["hard_failure"] is True or run["quality"].get("mandatory_met") is False)
        for run in candidate
    )
    row = dict(spec, baseline_run_ids=[run["run_id"] for run in baseline],
               candidate_run_ids=[run["run_id"] for run in candidate],
               outcomes={label: [run["outcome"] for run in arms.get(label, [])] for label in ("A", "B")},
               candidate_hard_failure=candidate_failure, quality_delta=None, quality_comparable=False)
    if len(baseline) != 1 or len(candidate) != 1:
        row["pair_issues"] = ["missing_or_duplicate_arm"]
        return row, None
    a, b = baseline[0], candidate[0]
    reasons = pair_identity(spec, a, b, plan, frozen)
    row["pair_issues"] = reasons
    row.update(dataset=a["dataset"] if a["dataset"] == b["dataset"] else "mixed",
               host_build=a["host_build"], measurement_profile=a["measurement_profile"])
    if spec["kind"] == "negative_control":
        row["activation"] = dict(A=a["activation"], B=b["activation"])
        row["control_pass"] = not reasons and a["activation"] == b["activation"] == "not_triggered"
    else:
        scores = [run["quality"]["quality_0_to_10"] if run["quality"] else None for run in (a, b)]
        if None not in scores:
            row["quality_delta"] = scores[1] - scores[0]
        row["quality_comparable"] = not reasons and independently_scored(a) and independently_scored(b)
    return row, (a, b) if not reasons else None


def case_values(rows, field):
    values = {}
    for row in rows:
        case = values.setdefault(row["case_id"], [0, 0])
        case[0] += row[field]
        case[1] += 1
    return values


def weighted_mean(values, weights):
    total_weight = sum(weights[key] for key in values)
    return sum(Fraction(total, count) * weights[key] for key, (total, count) in values.items()) / total_weight


def clusters(rows, field):
    tasks = {}
    for row in rows:
        tasks.setdefault(row["task_id"], []).append(row)
    strata = {}
    for _, task in sorted(tasks.items()):
        values = case_values(task, field)
        strata.setdefault(tuple(sorted(values)), []).append(values)
    return strata


def bootstrap_means(strata, plan):
    randomizer = random.Random(plan["seed"])
    means = []
    for _ in range(plan["resamples"]):
        values = {}
        for group in strata.values():
            for _ in group:
                sampled = randomizer.choice(group)
                for case, (total, count) in sampled.items():
                    aggregate = values.setdefault(case, [0, 0])
                    aggregate[0] += total
                    aggregate[1] += count
        means.append(weighted_mean(values, plan["weights"]))
    return sorted(means)


def quality_gate(rows, plan, input_issues):
    research = [row for row in rows if row["kind"] == "research"]
    comparable = [row for row in research if row["quality_comparable"]]
    independent = {
        case: len({row["task_id"] for row in comparable if row["case_id"] == case})
        for case in sorted({row["case_id"] for row in research})
    }
    mean = weighted_mean(case_values(comparable, "quality_delta"), plan["weights"]) if comparable else None
    result = dict(state="HOLD", eligible_pairs=len(research), scored_pairs=len(comparable),
                  independent_tasks_by_case=independent, mean_delta=number(mean) if mean is not None else None,
                  lower_bound_95=None, margin=0, reasons=[])
    reasons = result["reasons"]
    if any(row["candidate_hard_failure"] for row in rows):
        result["state"] = "BLOCKING_FAILURE"
        reasons.append("candidate_scientific_failure")
    if any(row["kind"] == "negative_control" and not row.get("control_pass") for row in rows):
        reasons.append("negative_control_unresolved")
    if input_issues:
        reasons.append("unresolved_trace_issues")
    if not research or len(comparable) != len(research):
        reasons.append("missing_comparable_quality")
    if not independent or min(independent.values()) < plan["min_clusters"]:
        reasons.append("insufficient_independent_tasks")
    if plan["approval"] is None:
        reasons.append("protocol_approval_unrecorded")
    if plan["mode"] != "confirmatory":
        reasons.append("pilot_only")
    if any(row.get("dataset") != "observed" for row in rows):
        reasons.append("non_observed_or_missing_runs")
    if plan["resamples"] < 20:
        reasons.append("insufficient_bootstrap_resamples")
    strata = clusters(comparable, "quality_delta")
    if any(len(group) < 2 for group in strata.values()):
        reasons.append("insufficient_tasks_in_resampling_stratum")
    if comparable and all(row["quality_delta"] == 0 for row in comparable):
        reasons.append("observed_parity")
        if len(reasons) == 1:
            result["lower_bound_95"] = 0
    if reasons:
        return result
    means = bootstrap_means(strata, plan)
    lower = means[(len(means) + 19) // 20 - 1]
    result["lower_bound_95"] = number(lower)
    if means[0] == means[-1]:
        reasons.append("degenerate_interval")
    elif lower < 0:
        reasons.append("lower_bound_below_margin")
    else:
        result["state"] = "QUALITY_GATE_MET"
    return result


def comparison_metrics(rows, matches_by_pair, allow_review, plan):
    research = [row for row in rows if row["kind"] == "research"]
    result = {}
    for metric, unit in METRICS.items():
        if metric in (*SNAPSHOTS, "gates_accepted", "deliverables_accepted"):
            continue
        samples = []
        scopes = set()
        missing = {}
        for pair in research:
            ident = pair["id"]
            arms = matches_by_pair.get(ident)
            if arms is None:
                missing[ident] = "pair_unconfirmed"
                continue
            a, b = arms
            baseline, left_reason = run_metric(a, metric)
            candidate, right_reason = run_metric(b, metric)
            if baseline is None or candidate is None:
                missing[ident] = {"A": left_reason, "B": right_reason}
                continue
            source = [
                next(row["source"] for row in run["observations"] if row["metric"] == metric and row["window"] == "run")
                for run in arms
            ]
            if source[0] != source[1]:
                missing[ident] = "different_measurement_source"
                continue
            scopes.add((a["host_build"], a["measurement_profile"], source[0]["kind"], source[0]["id"]))
            samples.append(dict(pair_id=ident, delta=Fraction(candidate) - Fraction(baseline),
                                host_build=a["host_build"], measurement_profile=a["measurement_profile"],
                                task_id=pair["task_id"], case_id=pair["case_id"]))
        entry = dict(unit=unit, eligible=len(research), observed=len(samples), missing=missing,
                     deltas=[dict(sample, delta=number(sample["delta"])) for sample in samples],
                     mean_delta=None, interval_95=None, use="descriptive")
        if allow_review and not missing and len(scopes) == 1:
            entry["use"] = "paired_cost_review"
            entry["mean_delta"] = number(weighted_mean(case_values(samples, "delta"), plan["weights"]))
            if plan["resamples"] >= 40:
                means = bootstrap_means(clusters(samples, "delta"), plan)
                if means[0] != means[-1]:
                    lower = (len(means) + 39) // 40 - 1
                    upper = (39 * len(means) + 39) // 40 - 1
                    entry["interval_95"] = {"lower": number(means[lower]), "upper": number(means[upper])}
        result[metric] = entry
    return result


def accounting(rows):
    result = {}
    for arm in ("A", "B"):
        counts = {}
        for pair in rows:
            for outcome in pair["outcomes"][arm]:
                counts[outcome] = counts.get(outcome, 0) + 1
        result[arm] = dict(planned=len(rows), recorded=sum(counts.values()), outcomes=counts)
    return result


def build(root, sha, profile_path):
    result = dict(kind="paired-benchmark", schema_version=VERSION, revision=sha)
    try:
        usage = Usage(root, sha, profile_path)
        if "benchmark_source_id" not in usage.adapter:
            raise Unavailable("map a frozen benchmark protocol in the pinned profile")
        data, locator = usage.source(usage.adapter["benchmark_source_id"])
        record = mapping(structured_record(data, locator["path"], locator["anchor"], "research-benchmark"),
                         "benchmark protocol")
        plan = protocol(record)
        current = canonical_record(record)
        usage.ingest()
    except Unavailable as exc:
        return dict(result, state="BLOCKED", reason=str(exc))
    cached = {}

    def frozen(revision):
        if revision not in cached:
            cached[revision] = revision != sha and frozen_protocol(usage.git, locator, revision, current)
        return cached[revision]

    runs_by_pair = {}
    off_plan = []
    for run in usage.rows():
        pair = run["pair"]
        if pair is None or pair["pair_id"] not in plan["pairs"]:
            off_plan.append(run["run_id"])
        else:
            arms = runs_by_pair.setdefault(pair["pair_id"], {})
            arms.setdefault(pair["arm"], []).append(run)
    groups = {}
    matched = {}
    for ident, spec in sorted(plan["pairs"].items()):
        row, arms = compare_pair(spec, runs_by_pair.get(ident, {}), plan, frozen)
        if arms is not None:
            matched[ident] = arms
        groups.setdefault((row["host"], row["surface"]), []).append(row)
    cohorts = []
    identity_issues = [issue for issue in usage.issues if issue["code"] in
                       ("invalid_source", "invalid_run", "conflicting_run")]
    for (host, surface), rows in sorted(groups.items()):
        gate = quality_gate(rows, plan, identity_issues)
        allow_review = gate["state"] == "QUALITY_GATE_MET" and not usage.issues
        cohorts.append(dict(host=host, surface=surface, pairs=rows, quality=gate, run_accounting=accounting(rows),
                            costs=comparison_metrics(rows, matched, allow_review, plan)))
    return dict(result, state="INCOMPLETE" if usage.issues or not cohorts else "COMPLETE",
                project=usage.profile["project"], source=locator, protocol_id=plan["id"], mode=plan["mode"], arms=plan["arms"],
                cohorts=cohorts, issues=usage.issues, off_plan_run_ids=off_plan,
                stage_gate_decision=None)

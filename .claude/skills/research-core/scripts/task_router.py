"""Propose a task assignment using the same pinned roadmap and Git state."""

from checkpoint import DIGEST, MAX_ITEMS, check_blob, matches, path_in_scope, portable_path, project_record, text_value
from context_builder import SHA, InvalidProfile, Unavailable, array, identifier, locator_path, mapping, projected_agent
from roadmap import Roadmap, VERSION, node_ref
from run_fingerprint import ids


GUIDANCE = {
    "T0": ("deterministic", None),
    "T1": ("general", "medium"),
    "T2": ("advanced", "high"),
    "T3": ("advanced", "extra_high"),
    "T4": ("highest_available", "max"),
}
ACTIVE = {"in_progress", "in_review"}


def responsibility(roadmap, task_id):
    task = roadmap.tasks[task_id]
    profile_task = roadmap.profile["tasks"].get(task_id, {})
    plan = roadmap.task_plans[task_id]
    checkpoint = {}
    source = None
    issues = []
    if "checkpoint" in profile_task:
        adapter = mapping(profile_task["checkpoint"], "checkpoint mapping")
        try:
            data, source = roadmap.read_source(profile_task, adapter.get("source_id"), "research-checkpoint")
            fields = mapping(adapter["fields"], "checkpoint fields") if "fields" in adapter else None
            checkpoint = project_record(data, fields)
            for name, value in (("task_id", task_id), ("project", roadmap.profile["project"]),
                                ("owner", task["owner"]), ("milestone_id", task["milestone_id"])):
                if checkpoint.get(name) != value:
                    issues.append(f"The checkpoint and task mapping disagree on {name}.")
        except Unavailable:
            issues.append("The mapped checkpoint is unavailable.")
    declared = plan.get("claimed_paths")
    recorded = checkpoint.get("claimed_paths")

    def paths(raw):
        output = {}
        for value in array(raw, "claimed paths", MAX_ITEMS):
            if isinstance(value, dict):
                if value.get("owner") != task["owner"]:
                    issues.append("A claimed path has a different recorded owner.")
                value = value.get("path")
            path = locator_path(value)
            folded = portable_path(path)
            if folded in output:
                issues.append("Claimed paths have duplicate or ambiguous spellings.")
            output[folded] = path
        return sorted(output.values())

    current_scope = paths(declared) if declared is not None else None
    stored_scope = paths(recorded) if recorded is not None else None
    if current_scope is not None and stored_scope is not None and current_scope != stored_scope:
        issues.append("Reconcile the claimed paths in the roadmap and checkpoint.")
    proposed_git = mapping(plan.get("git", {}), "task Git coordinate")
    recorded_git = mapping(checkpoint.get("git", {}), "checkpoint Git coordinate")
    git = {}
    for field in ("branch", "head", "base"):
        if field in proposed_git and field in recorded_git and proposed_git[field] != recorded_git[field]:
            issues.append(f"Reconcile the recorded Git {field} in the roadmap and checkpoint.")
        git[field] = proposed_git.get(field, recorded_git.get(field))
    pr = plan.get("pr")
    if pr is not None and (type(pr) is not int or pr <= 0):
        raise InvalidProfile("PR must be a positive number or null")
    independent = plan.get("independent_review", False)
    if type(independent) is not bool:
        raise InvalidProfile("independent_review must be boolean")
    changes = recorded_git.get("changes", [])
    return dict(paths=current_scope if current_scope is not None else (stored_scope or []),
                git=git, pr=pr, checkpoint=source, issues=issues,
                changes=changes if isinstance(changes, list) else [],
                independent=independent or checkpoint.get("review_requirement") == "independent")


def overlaps(left, right):
    return path_in_scope(portable_path(left), portable_path(right)) or path_in_scope(portable_path(right), portable_path(left))


def verified_changes(revision, coordinate, owner):
    """Producer changes recorded in the checkpoint and committed with their agreed digest."""
    verified = set()
    for raw in coordinate["changes"][:MAX_ITEMS]:
        if not isinstance(raw, dict):
            continue
        try:
            path = locator_path(raw.get("path"))
        except InvalidProfile:
            continue
        digest = raw.get("sha256")
        if (raw.get("owner") == owner and matches(digest, DIGEST)
                and any(path_in_scope(path, claim) for claim in coordinate["paths"])
                and check_blob(revision, path, revision.sha, digest) == "VERIFIED"):
            verified.add(path)
    return verified


def checkout_issues(revision, coordinates, paths, exempt=()):
    branch, head, base = (coordinates[field] for field in ("branch", "head", "base"))
    if (not text_value(branch) or len(branch) > 255 or branch.startswith("-")
            or any(not char.isprintable() or char.isspace() for char in branch)
            or not matches(head, SHA) or not matches(base, SHA)):
        return ["Record a branch, base and full HEAD before proposing an assignment."]
    issues = []
    try:
        revision.git("check-ref-format", f"refs/heads/{branch}")
        checkout = revision.git("rev-parse", "--verify", "HEAD").decode("ascii").strip()
        if checkout != revision.sha:
            issues.append("The checkout is at a different revision.")
        revision.git("merge-base", "--is-ancestor", base, head)
        revision.git("merge-base", "--is-ancestor", head, revision.sha)
        refs = {f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"}
        tips = revision.git("for-each-ref", "--format=%(refname) %(objectname)", *sorted(refs)).decode("utf-8")
        for line in tips.splitlines():
            ref, tip = line.split()
            if ref in refs and tip not in (head, revision.sha):
                issues.append("A locally visible branch tip differs from the agreed and recorded revisions.")
                break
        for offset in range(0, len(paths), 24):
            scope = paths[offset:offset + 24]
            changed = revision.git("diff", "--name-only", "-z", "--no-renames", "--no-ext-diff",
                                   "--no-textconv", head, revision.sha, "--", *scope)
            # As in the Checkpoint Validator, the commit that saves the checkpoint may follow the
            # recorded HEAD and carry the producer changes verified by their digests.
            if set(changed.decode("utf-8").split("\0")) - {"", *exempt}:
                issues.append("A claimed path changed after the recorded task HEAD.")
                break
        entries = revision.git("ls-files", "-v", "-z").decode("utf-8").split("\0")
        if any((entry[:1] == "S" or entry[:1].islower()) and any(overlaps(entry[2:], path) for path in paths)
               for entry in entries):
            issues.append("A claimed path has an index flag that hides changes.")
        changes = revision.git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames",
                               "--ignore-submodules=none").decode("utf-8").split("\0")
        if any(any(overlaps(entry[3:], path) for path in paths) for entry in changes if entry):
            issues.append("A claimed path has staged, unstaged or untracked changes.")
        if revision.git("rev-parse", "--verify", "HEAD").decode("ascii").strip() != checkout:
            issues.append("The checkout HEAD changed during routing.")
    except (Unavailable, UnicodeError):
        issues.append("The branch, recorded ancestry or scoped checkout cannot be verified locally.")
    return issues


def observed(profile, agents, owner):
    row = mapping(agents.get(owner, {}), "owner observation")
    permitted = profile.get("model_policy", {}).get("allow_model_id", False)
    values = {key: row[key] for key in ("capability_tier", "model_tier", "reasoning_effort", "model_id")
              if key in row and (key != "model_id" or permitted)}
    status = projected_agent(profile, agent={"observed": values})["observed"]
    raw_quota = mapping(row.get("quota", {}), "quota observation")
    quota = raw_quota.get("state", "unknown")
    if quota not in ("available", "exhausted", "unknown"):
        raise InvalidProfile("unsupported observed quota state")
    stamp, window = raw_quota.get("observed_at"), raw_quota.get("window")
    if quota != "unknown" and not (text_value(stamp) and text_value(window)):
        quota = "unknown"
    status["quota"] = dict(state=quota, observed_at=stamp if text_value(stamp) else None,
                           window=window if text_value(window) else None)
    return status


def route(root, sha, profile_path, task_id, milestone=None, *, propose_owner=None):
    identifier(task_id, "task")
    if milestone is not None:
        identifier(milestone, "milestone")
    if propose_owner is not None:
        identifier(propose_owner, "proposed owner")
    result = dict(kind="task-route", schema_version=VERSION, revision=sha, task_id=task_id)
    try:
        roadmap = Roadmap(root, sha, profile_path, task_id=task_id)
        task = roadmap.tasks.get(task_id)
        if task is None:
            raise Unavailable("map the task in its pinned roadmap")
        if milestone is not None and task["milestone_id"] != milestone:
            raise Unavailable("the requested milestone disagrees with the task")
        plan = roadmap.task_plans[task_id]
        coordinate = responsibility(roadmap, task_id)
        problems = coordinate["issues"]
        blockers = roadmap.blockers(task_id)
        if blockers:
            problems.append("Resolve the listed roadmap blockers before assignment.")
        if task["state"] not in ("approved", "in_progress"):
            problems.append("The recorded task state does not authorize work.")
        if not coordinate["paths"]:
            problems.append("Record the proposed task's file scope.")
        owner = task["owner"]
        if owner is None:
            problems.append("Record one current operational owner.")
        classification = plan.get("class")
        if not isinstance(classification, str) or classification not in GUIDANCE:
            problems.append("Classify the proposed task in T0–T4.")
            classification = None
        reviewer = plan.get("reviewer")
        if reviewer is not None:
            identifier(reviewer, "reviewer")
        independent = coordinate["independent"] or classification in ("T3", "T4")
        producers = set(ids(plan.get("producer_ids", []), "producer ID")) | {owner}
        alternatives = ids(plan.get("owner_candidates", []), "eligible owner ID")
        routing = mapping(roadmap.profile.get("routing", {}), "routing policy")
        agents = mapping(routing.get("agents", {}), "owner observations")
        current = observed(roadmap.profile, agents, owner)
        selected = propose_owner or owner
        if propose_owner and propose_owner not in {*alternatives, owner}:
            problems.append("The proposed owner is outside the task's recorded assignment options.")
        if propose_owner is None and current["quota"]["state"] == "exhausted":
            selected = next((candidate for candidate in alternatives if (not independent or reviewer != candidate)
                             and observed(roadmap.profile, agents, candidate)["quota"]["state"] == "available"), owner)
        proposed = current if selected == owner else observed(roadmap.profile, agents, selected)
        if proposed["quota"]["state"] == "exhausted":
            problems.append("The proposed owner has a recorded exhausted quota.")
        if independent and (reviewer is None or reviewer in producers | {selected}):
            problems.append("Record an independent reviewer outside the producer and proposed owner roles.")

        conflicts = []
        for peer, row in roadmap.tasks.items():
            if peer == task_id or row["state"] not in ACTIVE:
                continue
            reservation = responsibility(roadmap, peer)
            if reservation["issues"] or not reservation["paths"]:
                problems.append(f"Reconcile the file claims of active task {peer}.")
            for path in coordinate["paths"]:
                if any(overlaps(path, claim) for claim in reservation["paths"]):
                    conflicts.append(dict(task_id=peer, owner=row["owner"], path=path))
        if conflicts:
            problems.append("The proposed file scope overlaps an active task.")
        exempt = {roadmap.profile_path, *verified_changes(roadmap.git, coordinate, owner)}
        if coordinate["checkpoint"] is not None:
            exempt.add(coordinate["checkpoint"]["path"])
        problems.extend(checkout_issues(roadmap.git, coordinate["git"], coordinate["paths"], exempt))

        recommendation = None
        if classification is not None:
            tier, effort = GUIDANCE[classification]
            recommendation = projected_agent(roadmap.profile, agent={"recommended": {
                "capability_tier": tier, "reasoning_effort": effort,
            }})["recommended"]
        result.update(
            state="BLOCKED" if problems else "COMPLETE", project=roadmap.profile["project"], source=roadmap.source,
            milestone_id=task["milestone_id"], task_state=task["state"], task_class=classification,
            owner=owner, proposed_owner=selected, ownership_change=selected != owner,
            reviewer=reviewer, independent_review=independent, pr=coordinate["pr"], git=coordinate["git"],
            claimed_paths=coordinate["paths"], checkpoint=coordinate["checkpoint"],
            recommended=recommendation, observed={"current": current, "proposed": proposed},
            dependencies=task["dependencies"], roadmap_blockers=[node_ref(node) for node in blockers],
            conflicts=conflicts, issues=problems,
        )
    except Unavailable as exc:
        result.update(state="BLOCKED", reason=str(exc))
    return result

"""Project a pinned WBS, requirement trace and human gate decisions."""

import hashlib

import evidence
from checkpoint import DIGEST, MAX_ITEMS, matches, text_value
from context_builder import (
    SHA, TASK_STATES, InvalidProfile, Revision, Unavailable, array, identifier, mapping, pointer_value,
    projected_agent, read_profile, selected_sources, structured_record,
)
from run_fingerprint import TaskSources, canonical_digest, ids, require_v1


VERSION = "1.0"
KINDS = ("task", "gate", "milestone")
PHASES = tuple(f"M{i}" for i in range(10))
DECISIONS = ("GO", "CONDITIONAL_GO", "HOLD", "PIVOT", "NO_GO")
SECTIONS = ("vision", "demonstrator", "requirements", "milestones", "work_packages", "tasks", "gates")
TASK_FIELDS = ("milestone", "owner", "state", "dependencies", "planning")
GOAL_FIELDS = ("objective", "scope", "baseline", "assumptions", "limits", "resources")


def entries(raw, label):
    """Accept ID-keyed local mappings or lists of named records."""
    if raw is None:
        return {}
    pairs = raw.items() if isinstance(raw, dict) else ((None, item) for item in array(raw, label, MAX_ITEMS))
    result = {}
    for key, value in pairs:
        row = mapping(value, label)
        ident = identifier(row.get("id", key), label)
        if ident in result or (key is not None and ident != key):
            raise InvalidProfile(f"duplicate or inconsistent {label} ID")
        result[ident] = row
    return dict(sorted(result.items()))


def pointer(record, selector):
    if not isinstance(selector, str) or len(selector) > 256 or any(not char.isprintable() for char in selector):
        raise InvalidProfile("roadmap selectors must be JSON Pointers")
    return pointer_value(record, selector)


def node_ref(node):
    return dict(kind=node[0], id=node[1])


def references(raw):
    nodes = set()
    for value in array(raw, "typed dependencies", MAX_ITEMS):
        entry = mapping(value, "typed dependency")
        kind = entry.get("kind")
        if kind not in KINDS:
            raise InvalidProfile("dependency kind must be task, gate or milestone")
        node = kind, identifier(entry.get("id"), "dependency ID")
        if node in nodes:
            raise InvalidProfile("duplicate typed dependency")
        nodes.add(node)
    return nodes


def unresolved_nodes(graph):
    """Return cycles and their dependents after removing acyclic prerequisites."""
    degrees = {node: 0 for node in graph}
    followers = {node: [] for node in graph}
    for node, dependencies in graph.items():
        for dependency in dependencies & graph.keys():
            degrees[node] += 1
            followers[dependency].append(node)
    ready = [node for node, degree in degrees.items() if degree == 0]
    while ready:
        node = ready.pop()
        for follower in followers[node]:
            degrees[follower] -= 1
            if degrees[follower] == 0:
                ready.append(follower)
    return sorted(node for node, degree in degrees.items() if degree)


class Roadmap:
    def __init__(self, root, sha, profile_path, *, task_id=None, milestone=None):
        self.git = Revision(root, sha)
        self.profile_path = profile_path
        self.profile = read_profile(self.git, profile_path)
        projected_agent(self.profile)
        if "roadmap" not in self.profile:
            raise Unavailable("map the project's canonical roadmap in the pinned profile")
        self.adapter = mapping(self.profile["roadmap"], "roadmap mapping")
        raw, self.source = self.read_source({}, self.adapter.get("source_id"), "research-roadmap")
        fields = mapping(self.adapter.get("fields", {}), "roadmap fields")
        if "schema_version" in fields:
            require_v1({"schema_version": pointer(raw, fields["schema_version"])}, "mapped roadmap")
        elif "schema_version" in raw:
            require_v1(raw, "roadmap")
        self.issues = []
        self.invalid = set()
        self.graph = {}
        self.registries = {}
        document = {}
        for key in SECTIONS:
            try:
                document[key] = pointer(raw, fields[key]) if key in fields else raw.get(key)
            except Unavailable:
                self.issue(("roadmap", key), "missing_section", "The mapped section is unavailable.")
        self.goals = {name: self.goal(name, document.get(name)) for name in ("vision", "demonstrator")}
        self.requirements = self.requirement_rows(entries(document.get("requirements"), "requirement"))
        self.milestones = self.milestone_rows(entries(document.get("milestones"), "milestone"))
        self.packages = self.package_rows(entries(document.get("work_packages"), "work package"))
        self.task_plans = {}
        self.tasks = self.task_rows(entries(document.get("tasks"), "roadmap task"))
        raw_gates = entries(document.get("gates"), "gate")
        self.gates = self.gate_rows(raw_gates)
        for milestone_id, milestone_row in self.milestones.items():
            gates = {("gate", key) for key, row in self.gates.items() if row["milestone_id"] == milestone_id}
            node = "milestone", milestone_id
            if not gates:
                self.issue(node, "missing_gate", "The milestone has no acceptance gate.", invalid=True)
            self.graph[node].update(gates)
            milestone_row["dependencies"] = [node_ref(ref) for ref in sorted(self.graph[node])]
            covered = {requirement for _, gate_id in gates for criterion in self.gates[gate_id]["criteria"]
                       for requirement in criterion["requirement_ids"]}
            for requirement in sorted(set(milestone_row["requirement_ids"]) - covered):
                self.issue(node, "requirement_without_criterion", "The milestone requirement has no acceptance criterion.",
                           reference=("requirement", requirement), invalid=True)
        for node, prerequisites in sorted(self.graph.items()):
            for missing in sorted(prerequisites - self.graph.keys()):
                self.issue(node, "unknown_dependency", "A prerequisite is absent.", reference=missing, invalid=True)
        for node in unresolved_nodes(self.graph):
            self.issue(node, "dependency_cycle", "The record is in or depends on a dependency cycle.", invalid=True)
        if task_id is not None:
            scope = [("task", task_id)]
        elif milestone is not None:
            scope = [("milestone", milestone), *(("task", key) for key, row in self.tasks.items()
                                                 if row["milestone_id"] == milestone)]
        else:
            scope = list(self.graph)
        selected = self.reachable(scope)
        for gate_id in sorted(key for kind, key in selected if kind == "gate" and key in self.gates):
            self.inspect_gate(gate_id, raw_gates[gate_id])

    def issue(self, node, code, reason, *, reference=None, invalid=False):
        entry = dict(node_ref(node), code=code, reason=reason)
        if reference is not None:
            entry["reference"] = node_ref(reference)
        self.issues.append(entry)
        if invalid:
            self.invalid.add(node)

    def require_text(self, row, fields, node):
        result = {key: row.get(key) if text_value(row.get(key)) else None for key in fields}
        for key, value in result.items():
            if value is None:
                self.issue(node, "missing_field", f"Record {key} in the canonical source.", invalid=True)
        return result

    def reachable(self, nodes):
        found = set()
        pending = list(nodes)
        while pending:
            node = pending.pop()
            if node not in found:
                found.add(node)
                pending.extend(self.graph.get(node, ()))
        return found

    def read_source(self, task, source_id, label):
        ident = identifier(source_id, "source ID")
        entries_by_id = {entry["id"]: entry for entry in selected_sources(self.profile, task)}
        source = entries_by_id.get(ident)
        if source is None or source["level"] == "L3":
            raise Unavailable("use an explicitly mapped L0, L1 or L2 source")
        path, anchor = source["path"], source["anchor"]
        data = self.git.blob(path)
        locator = dict(path=path, anchor=anchor, revision=self.git.sha, sha256=hashlib.sha256(data).hexdigest())
        return mapping(structured_record(data, path, anchor, label), "mapped record"), locator

    def goal(self, name, raw):
        node = "roadmap", name
        row = mapping(raw, name) if raw is not None else {}
        goal = self.require_text(row, GOAL_FIELDS, node)
        goal["kpis"] = [
            self.require_text(mapping(item, "KPI"), ("metric", "unit", "target"), node)
            for item in array(row.get("kpis", []), "KPIs", MAX_ITEMS)
        ]
        if not goal["kpis"]:
            self.issue(node, "missing_kpi", "Record at least one KPI and its unit.", invalid=True)
        return goal

    def requirement_rows(self, rows):
        result = {}
        for ident, raw in rows.items():
            node = "requirement", ident
            fields = self.require_text(raw, ("statement", "level"), node)
            if fields["level"] and fields["level"] not in ("need", "system", "interface", "component"):
                self.issue(node, "invalid_level", "Use a V-model requirement level.", invalid=True)
            result[ident] = dict(id=ident, **fields)
        if not rows:
            self.issue(("roadmap", "requirements"), "missing_requirements", "Record the requirements governing the demonstrator.")
        return result

    def requirement_ids(self, row, node):
        requirements = ids(row.get("requirement_ids", []), "requirement ID")
        for ident in requirements:
            reference = "requirement", ident
            if ident not in self.requirements or reference in self.invalid:
                self.issue(node, "unknown_requirement", "A requirement is absent or incomplete.", reference=reference, invalid=True)
        return requirements

    def milestone_rows(self, rows):
        result = {}
        for ident, raw in rows.items():
            node = "milestone", ident
            fields = self.require_text(raw, ("title", "deliverable", "definition_of_done", "budget", "stop_rule"), node)
            phase, kind = raw.get("phase"), raw.get("deliverable_kind")
            if phase not in PHASES or kind not in ("virtual", "software", "physical") or (phase == "M9" and kind != "physical"):
                self.issue(node, "milestone_phase", "Record a valid maturity phase and deliverable kind.", invalid=True)
            stop = raw.get("stop_reached", False)
            if type(stop) is not bool:
                raise InvalidProfile("milestone stop_reached must be boolean")
            authorization = raw.get("physical_authorization")
            approved = None
            if authorization is not None:
                fields_auth = self.require_text(mapping(authorization, "physical authorization"), ("by", "record"), node)
                if all(fields_auth.values()):
                    approved = fields_auth
            result[ident] = dict(id=ident, **fields, phase=phase if phase in PHASES else None,
                                 deliverable_kind=kind if isinstance(kind, str) else None, stop_reached=stop,
                                 requirement_ids=self.requirement_ids(raw, node), physical_authorization=approved)
            self.graph[node] = references(raw.get("dependencies", []))
        return result

    def package_rows(self, rows):
        result = {}
        for ident, raw in rows.items():
            node = "work_package", ident
            milestone_id = raw.get("milestone_id")
            if not isinstance(milestone_id, str) or milestone_id not in self.milestones:
                self.issue(node, "unknown_milestone", "Map the work package to an existing milestone.", invalid=True)
            fields = self.require_text(raw, ("title", "deliverable"), node)
            result[ident] = dict(id=ident, milestone_id=milestone_id if isinstance(milestone_id, str) else None, **fields)
        return result

    def task_rows(self, rows):
        result = {}
        local = self.profile["tasks"]
        for ident in sorted(rows.keys() | local.keys()):
            identifier(ident, "task ID")
            node = "task", ident
            row = rows.get(ident, {})
            config = mapping(local.get(ident, {}), "profile task")
            values = {}
            for key in TASK_FIELDS:
                if key == "planning" and key in row and key in config:
                    old_plan = mapping(row[key], "canonical task plan")
                    local_plan = mapping(config[key], "profile task plan")
                    for field in sorted(old_plan.keys() & local_plan.keys()):
                        if old_plan[field] != local_plan[field]:
                            self.issue(node, "ambiguous_task", f"Reconcile the canonical value for {field}.", invalid=True)
                    values[key] = {**old_plan, **local_plan}
                    continue
                if key in row and key in config and row[key] != config[key]:
                    self.issue(node, "ambiguous_task", f"Reconcile the canonical value for {key}.", invalid=True)
                values[key] = config.get(key, row.get(key))
            plan = mapping(values["planning"], "task plan") if values["planning"] is not None else {}
            self.task_plans[ident] = plan
            state = "unknown" if values["state"] is None else values["state"]
            if not isinstance(state, str) or state not in TASK_STATES:
                raise InvalidProfile("unsupported task state")
            milestone_id, package_id = values["milestone"], plan.get("work_package_id")
            if not isinstance(milestone_id, str) or milestone_id not in self.milestones:
                self.issue(node, "unknown_milestone", "Map the task to an existing milestone.", invalid=True)
                milestone_id = None
            package = self.packages.get(package_id) if isinstance(package_id, str) else None
            if not package or package["milestone_id"] != milestone_id or ("work_package", package_id) in self.invalid:
                self.issue(node, "unknown_work_package", "Map the task to a work package in its milestone.", invalid=True)
            requirements = self.requirement_ids(plan, node)
            contribution = None
            if plan.get("contribution") is not None:
                raw = mapping(plan["contribution"], "task contribution")
                if raw.get("kind") in ("decision", "uncertainty", "service") and text_value(raw.get("statement")):
                    contribution = {"kind": raw["kind"], "statement": raw["statement"]}
            if not requirements and contribution is None:
                self.issue(node, "missing_contribution", "Link a requirement or record a decision, uncertainty or service.", invalid=True)
            details = self.require_text(plan, ("deliverable", "definition_of_done"), node)
            priority = plan.get("priority")
            if priority is not None and (type(priority) is not int or priority < 0):
                raise InvalidProfile("task priority must be a nonnegative integer")
            owner = values["owner"]
            if owner is not None:
                identifier(owner, "task owner")
            if owner is None and state == "approved":
                self.issue(node, "missing_owner", "Record the operational owner of the approved task.", invalid=True)
            stop = plan.get("stop_reached", False)
            if type(stop) is not bool:
                raise InvalidProfile("task stop_reached must be boolean")
            dependencies = {("task", item) for item in ids(
                [] if values["dependencies"] is None else values["dependencies"], "task dependency",
            )}
            dependencies.update(references(plan.get("dependencies", [])))
            if milestone_id in self.milestones:
                dependencies.update(self.graph[("milestone", milestone_id)])
            self.graph[node] = dependencies
            backlog = {}
            if state == "proposed":
                backlog = {key: plan[key] for key in ("hypothesis", "risk", "activation_condition", "deferral_reason")
                           if text_value(plan.get(key))}
                if len(backlog) != 4:
                    self.issue(node, "backlog_context", "Record hypothesis, risk, activation condition and reason for deferral.")
            result[ident] = dict(id=ident, milestone_id=milestone_id, state=state, owner=owner, **details,
                                 work_package_id=package_id if isinstance(package_id, str) else None,
                                 requirement_ids=requirements, contribution=contribution, priority=priority,
                                 stop_reached=stop, backlog=backlog,
                                 dependencies=[node_ref(ref) for ref in sorted(dependencies)])
        return result

    def result_link(self, raw, criterion_id, node):
        link = mapping(raw, "verification link")
        task_id = identifier(link.get("task_id"), "test task ID")
        check_id = identifier(link.get("check_id"), "test check ID")
        trace = dict(task_id=task_id, check_id=check_id, outcome=None)
        task = self.profile["tasks"].get(task_id, {})
        try:
            task = mapping(task, "test task")
            config = mapping(task.get("verification", {}), "task verification")
            checks = entries(config.get("checks", []), "verification check")
            if checks.get(check_id, {}).get("criterion_id") != criterion_id:
                raise Unavailable("the configured check does not name this criterion")
            if "report_source_id" in link:
                report, source = self.read_source(task, link["report_source_id"], "research-verification")
                require_v1(report, "verification report")
                sha = report.get("revision")
                if report.get("kind") != "research-verification" or report.get("task_id") != task_id or not matches(sha, SHA):
                    raise Unavailable("the report does not name the configured task and a pinned revision")
                self.git.git("merge-base", "--is-ancestor", sha, self.git.sha)
                observed = entries(report.get("checks", []), "reported check").get(check_id)
                if not observed or observed.get("criterion_id") != criterion_id:
                    raise Unavailable("the verification report omits the linked criterion")
                outcome = observed.get("outcome")
                if outcome not in ("PASS", "FAIL", "INCOMPLETE", "BLOCKED", "SKIPPED", "NOT_APPLICABLE"):
                    raise Unavailable("the linked check has an unknown outcome")
                trace.update(outcome=outcome, revision=sha, report=source)
        except (InvalidProfile, Unavailable):
            self.issue(node, "unresolved_check", "The configured test or its report cannot be linked.",
                       reference=("task", task_id), invalid=True)
        return trace

    def evidence_link(self, raw, criterion_id, digest, requirements, node):
        link = mapping(raw, "evidence link")
        task_id = identifier(link.get("task_id"), "evidence task ID")
        ident = identifier(link.get("id"), "evidence ID")
        role = link.get("role", "support")
        if role not in ("support", "counterexample"):
            raise InvalidProfile("evidence role must be support or counterexample")
        result = dict(task_id=task_id, evidence_id=ident, role=role, state="UNAVAILABLE")
        try:
            if task_id not in self.registries:
                sources = TaskSources(self.git.root, self.git.sha, self.profile_path, task_id)
                records, issues, _ = evidence.registry(sources)
                self.registries[task_id] = sources, records, issues
            sources, records, issues = self.registries[task_id]
            row = records.get(ident)
            if row is None or row["task_id"] != task_id:
                raise Unavailable("the declared evidence record is absent")
            check = next((item for item in row["checks"] if item["id"] == criterion_id), None)
            result.update(record=row["record"], claim_type=row["claim_type"], local_label=row["local_label"],
                          verification_state=row["verification_state"], review_state=row["review_state"],
                          validity=row["effective_validity"], outcome=check["outcome"] if check else None)
            if role == "counterexample":
                result["state"] = "COUNTEREXAMPLE"
                return result
            if not check or digest is None or check["definition_sha256"] != digest:
                self.issue(node, "criterion_changed", "Evidence lacks the current criterion definition.",
                           reference=("evidence", ident))
                result["state"] = "STALE_CRITERION"
                return result
            if (issues or check["outcome"] != "pass" or not check["artifact_ids"]
                    or set(requirements) - set(row["requirement_ids"])
                    or row["scope_sha256"] is None or not evidence.quantities_known(row)):
                result["state"] = "UNSUPPORTED"
                return result
            evidence.verify_lineage(sources, records, ident)
            result["state"] = "CURRENT"
        except (InvalidProfile, Unavailable):
            self.issue(node, "unresolved_evidence", "The linked evidence or its provenance cannot be verified.",
                       reference=("evidence", ident))
        return result

    def gate_rows(self, rows):
        result = {}
        for ident, raw in rows.items():
            node = "gate", ident
            milestone = raw.get("milestone_id")
            if not isinstance(milestone, str) or milestone not in self.milestones:
                self.issue(node, "unknown_milestone", "Map the gate to an existing milestone.", invalid=True)
                milestone = None
            criteria = []
            for criterion_id, criterion in entries(raw.get("criteria", []), "criterion").items():
                try:
                    digest = evidence.definition_digest(criterion.get("definition"))
                except (InvalidProfile, Unavailable):
                    self.issue(node, "criterion_definition", "Record a canonical acceptance criterion.", reference=("criterion", criterion_id))
                    digest = None
                requirements = self.requirement_ids(criterion, node)
                tests = []
                for value in array(criterion.get("tests", []), "criterion tests", MAX_ITEMS):
                    link = mapping(value, "verification link")
                    tests.append(dict(task_id=identifier(link.get("task_id"), "test task ID"),
                                      check_id=identifier(link.get("check_id"), "test check ID")))
                criteria.append(dict(id=criterion_id, definition_sha256=digest, requirement_ids=requirements,
                                     tests=tests, evidence=[], proof_state="NOT_INSPECTED"))
            if not criteria:
                self.issue(node, "missing_criteria", "The gate has no defined acceptance criteria.", invalid=True)
            signature = canonical_digest([
                dict(id=row["id"], definition_sha256=row["definition_sha256"], requirement_ids=row["requirement_ids"],
                     tests=[dict(task_id=task_id, check_id=check_id) for task_id, check_id in
                            sorted({(test["task_id"], test["check_id"]) for test in row["tests"]})])
                for row in criteria
            ]) if criteria and all(row["definition_sha256"] for row in criteria) else None
            decision = self.gate_decision(raw.get("decision"), signature, node)
            self.graph[node] = references(raw.get("dependencies", []))
            result[ident] = dict(id=ident, milestone_id=milestone, criteria=criteria, criteria_sha256=signature,
                                 dependencies=[node_ref(ref) for ref in sorted(self.graph[node])],
                                 decision=decision, proof_state="NOT_INSPECTED")
        return result

    def inspect_gate(self, ident, raw):
        node = "gate", ident
        gate = self.gates[ident]
        inputs = entries(raw.get("criteria", []), "criterion")
        for criterion in gate["criteria"]:
            key = criterion["id"]
            original = inputs[key]
            tests = [self.result_link(ref, key, node)
                     for ref in array(original.get("tests", []), "criterion tests", MAX_ITEMS)]
            proofs = [self.evidence_link(ref, key, criterion["definition_sha256"], criterion["requirement_ids"], node)
                      for ref in array(original.get("evidence", []), "criterion evidence", MAX_ITEMS)]
            current = any(proof["state"] == "CURRENT" for proof in proofs)
            criterion.update(tests=tests, evidence=proofs, proof_state="CURRENT" if current else "PENDING")
            if not current:
                self.issue(node, "proof_pending", "The criterion needs supporting evidence for its current definition.",
                           reference=("criterion", key))
        gate["proof_state"] = "CURRENT" if gate["criteria"] and all(
            criterion["proof_state"] == "CURRENT" for criterion in gate["criteria"]
        ) else "PENDING"

    def gate_decision(self, raw, signature, node):
        if raw is None:
            return None
        row = mapping(raw, "Stage-Gate decision")
        if row.get("state") not in DECISIONS:
            raise InvalidProfile("unsupported Stage-Gate decision")
        decision = dict(state=row["state"], **self.require_text(row, ("by", "reason"), node))
        if decision["state"] in ("GO", "CONDITIONAL_GO"):
            recorded = row.get("criteria_sha256")
            decision["criteria_sha256"] = recorded if matches(recorded, DIGEST) else None
            if signature is None or recorded != signature:
                self.issue(node, "decision_stale", "The recorded decision does not bind the current criteria.", invalid=True)
        if decision["state"] == "CONDITIONAL_GO":
            decision.update(self.require_text(row, ("conditions", "risk", "owner", "review_event"), node))
            decision["allowed_tasks"] = ids(row.get("allowed_tasks", []), "conditional task ID")
            if not decision["allowed_tasks"] or set(decision["allowed_tasks"]) - self.tasks.keys():
                self.issue(node, "conditional_scope", "Record the authorized tasks for the conditional decision.", invalid=True)
        return decision

    def satisfied(self, node, task_id):
        if node not in self.graph or node in self.invalid:
            return False
        kind, ident = node
        if kind == "task":
            return self.tasks[ident]["state"] == "closed"
        if kind == "milestone":
            return self.milestone_open(ident)
        gate = self.gates[ident]
        decision = gate["decision"]
        if decision is None:
            return False
        if decision["state"] == "CONDITIONAL_GO":
            return task_id in decision["allowed_tasks"]
        return decision["state"] == "GO" and gate["proof_state"] == "CURRENT"

    def milestone_open(self, ident):
        if ident not in self.milestones or ("milestone", ident) in self.invalid:
            return False
        milestone = self.milestones[ident]
        return not milestone["stop_reached"] and (milestone["phase"] != "M9" or milestone["physical_authorization"] is not None)

    def blockers(self, task_id):
        task = self.tasks[task_id]
        node = "task", task_id
        result = {node} if node in self.invalid or task["stop_reached"] else set()
        result.update(("roadmap", name) for name in self.goals if ("roadmap", name) in self.invalid)
        if not self.milestone_open(task["milestone_id"]):
            result.add(("milestone", task["milestone_id"]))
        for precursor in self.reachable(self.graph[node]) - {node}:
            if not self.satisfied(precursor, task_id):
                result.add(precursor)
        return sorted(result, key=lambda ref: (ref[0], ref[1] or ""))

    def task_order(self, ident):
        priority = self.tasks[ident]["priority"]
        return (priority is None, priority if priority is not None else 0, ident)

    def chain(self, task_id, blockers):
        """One ordered chain to a listed blocker, without duration estimates."""
        node = "task", task_id
        pending = [node]
        parents = {node: None}
        while pending:
            current = pending.pop()
            if current in blockers:
                chain = []
                while current is not None:
                    chain.append(node_ref(current))
                    current = parents[current]
                return chain
            for next_node in reversed(sorted(self.graph.get(current, ()))):
                if next_node not in parents:
                    parents[next_node] = current
                    pending.append(next_node)
        return [node_ref(node), node_ref(blockers[0])]

    def report(self, milestone=None):
        if milestone is not None and milestone not in self.milestones:
            raise Unavailable("the requested milestone is absent")
        traces = {ident: {"task_ids": [], "criteria": []} for ident in self.requirements}
        tasks = []
        candidates = []
        chain = []
        discriminating_test = None
        for task_id in sorted(self.tasks, key=self.task_order):
            row = self.tasks[task_id]
            for ident in row["requirement_ids"]:
                if ident in traces:
                    traces[ident]["task_ids"].append(task_id)
            if milestone is not None and row["milestone_id"] != milestone:
                continue
            blockers = self.blockers(task_id)
            state = row["state"]
            status = state.upper()
            if state == "proposed":
                status = "BACKLOG"
            elif blockers:
                status = "BLOCKED"
            elif state == "approved":
                status = "READY"
            tasks.append(dict(row, readiness=status, blockers=[node_ref(item) for item in blockers]))
            if status == "READY":
                candidates.append(task_id)
            if not chain and blockers and state in ("approved", "in_progress", "in_review"):
                chain = self.chain(task_id, blockers)
        for gate in self.gates.values():
            for criterion in gate["criteria"]:
                for ident in criterion["requirement_ids"]:
                    if ident in traces:
                        traces[ident]["criteria"].append(dict(gate_id=gate["id"], criterion_id=criterion["id"]))
                if (discriminating_test is None and criterion["proof_state"] == "PENDING" and criterion["tests"]
                        and milestone in (None, gate["milestone_id"])):
                    discriminating_test = dict(criterion["tests"][0], gate_id=gate["id"], criterion_id=criterion["id"])
        return dict(kind="research-roadmap", schema_version=VERSION, project=self.profile["project"],
                    revision=self.git.sha, source=self.source, state="INCOMPLETE" if self.issues else "COMPLETE",
                    **self.goals, requirements=list(self.requirements.values()), milestones=list(self.milestones.values()),
                    work_packages=list(self.packages.values()), gates=list(self.gates.values()), tasks=tasks,
                    trace=traces, issues=self.issues, next_candidates=candidates[:3], priority_chain=chain,
                    next_test=discriminating_test)


def dashboard_view(roadmap):
    if "dashboard" not in roadmap.adapter:
        raise Unavailable("map an approved dashboard status source in the pinned profile")
    projection = mapping(roadmap.adapter["dashboard"], "dashboard mapping")
    record, source = roadmap.read_source({}, projection.get("source_id"), "research-dashboard")
    fields = ids(projection.get("fields", []), "public dashboard key")
    if not fields or set(fields) - record.keys():
        raise Unavailable("map the dashboard's required public keys in its canonical status record")
    allow = roadmap.profile.get("model_policy", {}).get("allow_model_id", False)

    def public(value):
        if isinstance(value, dict):
            return {key: public(item) for key, item in value.items() if key != "model_id" or allow}
        if isinstance(value, list):
            return [public(item) for item in value]
        return value

    return dict(source=source, status=public({key: record[key] for key in fields}))


def build(root, sha, profile_path, milestone=None, *, dashboard=False):
    if milestone is not None:
        identifier(milestone, "milestone")
    try:
        roadmap = Roadmap(root, sha, profile_path, milestone=milestone)
        report = roadmap.report(milestone)
        if dashboard:
            report["dashboard"] = dashboard_view(roadmap)
        return report
    except Unavailable as exc:
        return dict(kind="research-roadmap", schema_version=VERSION, revision=sha, state="BLOCKED", reason=str(exc))

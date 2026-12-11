# Roadmap and Task Router

Use the installed `scripts/research_core.py` with Python 3.10+ and Git. Set `rc_cli` to that script and `sha` to the agreed full commit ID. Both commands produce read-only reports for review.

```sh
python3 -I -B "$rc_cli" roadmap --project-root . --revision "$sha"
python3 -I -B "$rc_cli" route --project-root . --revision "$sha" --task T1
```

The default profile is `research-context.json`. Use `--profile` to select a different pinned profile. `roadmap --milestone M1` limits evidence retrieval to the selected milestone and relevant prerequisites. `route` retrieves gate proofs on the requested task's dependency chain and reads active file claims for the conflict check. Use `--schema` to see the roadmap or context profile contract for the corresponding command.

## Map the local roadmap

Set `"roadmap": {"source_id": "project-plan"}` in the context profile. The ID selects an existing project source at level L0, L1 or L2. Use JSON or an anchored Markdown section with one `json research-roadmap` block. The roadmap mapping accepts `fields` selectors with JSON Pointers for `vision`, `demonstrator`, `requirements`, `milestones`, `work_packages`, `tasks` and `gates`.

Record a long-term vision and a minimum virtual demonstrator, each with scope, baseline, KPI targets with units, assumptions, limits and resources. Requirements identify their V-model level. A milestone identifies its M0–M9 phase and whether its deliverable is virtual, software or physical. Preserve its stated budget, stop rule and Definition of Done. M9 work needs a separately recorded physical authorization. Reaching a stop rule blocks candidacy.

Use the existing profile task IDs and fields `milestone`, `owner`, `state` and `dependencies`. Add `planning.work_package_id`, deliverable and Definition of Done. Link requirements or declare which decision, uncertainty or service the task addresses. A planned exploration records a hypothesis, risk, activation condition and reason for deferral. Map existing task records through `roadmap.tasks` when they already live in the roadmap. The reader combines disjoint planning fields with the profile and reports conflicting values. [Roadmap schema](../schemas/roadmap.json) · [Context profile](../schemas/context-profile.json)

Use typed prerequisites under a milestone, gate or `planning.dependencies`, for example `{"kind": "gate", "id": "G1"}`. Profile task dependencies remain lists of task IDs. Tasks inherit predecessor milestones through their milestone. Missing links and cycles block affected work. The roadmap reports up to three approved candidates ordered by declared priority and then ID, an available configured test for an unmet criterion and a chain of blockers. Priorities are ordering metadata. Record durations separately when a time-based analysis is needed.

## Trace acceptance without changing the decision

Define criteria under their milestone gate. Include the method, quantities, units, thresholds and protocol version relevant to the acceptance decision. The digest of this definition must match the one in the supporting evidence record. Link the requirement IDs and name existing Research Verify checks by `task_id` and `check_id`. An optional `report_source_id` reads an already committed verification manifest, including the recorded outcome and revision. Use the requirement trace in either direction to reach tasks, criteria, evidence and tests.

Link evidence by `task_id` and `id` to the task's Evidence Registry. Preserve negative results with `"role": "counterexample"`. Supporting evidence needs the current criterion definition, requirement coverage, a documented pass, applicable verification and review, and accessible artifacts on the pinned history. The index reports open or stale proofs and retains the original labels and review states. Curating evidence and judging scientific applicability remain project responsibilities.

Record Stage-Gate decisions in the canonical roadmap with the responsible person's `by` field and reason. Bind a positive decision to the reported `criteria_sha256` at the time of approval. A changed criterion or linked test invalidates that binding for dependent work and leaves the recorded decision visible. `GO` also needs current supporting proof. `CONDITIONAL_GO` names the permitted tasks, conditions, risks, owner and review event. `HOLD`, `PIVOT` and `NO_GO` block the dependent path. A passed check has an independent outcome from the human decision.

`COMPLETE` means the selected view has no reported omissions. `INCOMPLETE` retains the known data and blockers, including pending proof. A usable view can contain both blocked and ready branches. `BLOCKED` means a prerequisite prevents the requested view or proposal. The exit code for a complete report is 0, and unresolved states return 2. Invalid profile inputs return a diagnostic.

## Propose an assignment

Give the task a class T0–T4, the required reviewer and the recorded branch, base, HEAD, optional PR number and claimed paths. Use the existing checkpoint for available coordinates and scope. The router checks the local checkout and local branch and origin-tracking refs. Refresh these refs through the project's authorized Git workflow when recent remote changes matter. The routing report records overlaps with active claims, uncertain scopes, changed inputs and review conflicts. After the recorded HEAD, claimed paths may change only through the mapped checkpoint, the profile and producer changes listed in the checkpoint with a matching SHA-256, as in the Checkpoint Validator. An independent reviewer must be outside the producer and proposed owner roles.

Record eligible alternatives in `planning.owner_candidates`. Under `routing.agents` optional observations use `capability_tier` or the project's `model_tier`, `reasoning_effort` and `quota` with state, observation time and window. With recorded exhaustion the router can propose an eligible alternative with recorded availability. Use `route --propose-owner ID` to assess a particular option. The recorded owner and reviewer stay visible. A recommendation describes the capability and reasoning suitable for the risk class. Observations report the settings and quota actually recorded, with unknowns kept explicit. The profile's model identity policy applies to both. The responsible person approves any transfer and updates the canonical records.

## Preserve the dashboard contract

An optional `roadmap.dashboard` mapping names the approved legacy status source and a list of public top-level `fields`. Request it with `roadmap --dashboard`. The projection preserves selected keys, their values and types, and the original source locator. It applies the model identity restrictions to nested content. Review which fields can be disclosed before mapping them. The dashboard collector can continue to verify the original status bytes from the pinned Git object for synchronization. Stage-Gate and scientific source records remain in their project.

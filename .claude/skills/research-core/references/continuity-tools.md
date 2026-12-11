# Continuity tools

Use the verified installed copy of `research_core.py` with Python 3.10+ and Git. For Codex the copy is under `.agents/skills/research-core/scripts/`. For Claude Code it is under `.claude/skills/research-core/scripts/`. Use an explicit path when skill names are ambiguous. On Windows, `py -3 -I -B` is equivalent when configured.

## Select the canonical checkpoint

In the version 1 [context profile](../schemas/context-profile.json), refer to the ID of an existing L1 source. The source supplies a Git-relative path and, when needed, a Markdown heading or a JSON Pointer. Optional `owner` in the task mapping lets the validator compare assignment against the checkpoint.

```json
{
  "schema_version": "1.0",
  "project": "fixture",
  "tasks": {
    "T1": {
      "milestone": "M1",
      "owner": "producer",
      "sources": [
        {"id": "state", "level": "L1", "path": "status.json", "anchor": "/tasks/T1", "required": true}
      ],
      "checkpoint": {"source_id": "state"}
    }
  }
}
```

Read an existing JSON object directly. If its local field names differ, add `checkpoint.fields` with output field names and JSON Pointers relative to the selected object. For example, `{"owner":"/assigned_to","next_action":"/resume/first"}` maps two fields. Include selectors for all fields needed by the validator. A missing selector appears as a missing field. An unversioned record can be projected this way. An explicit incompatible major in the normalized record requires an updated mapping or reader.

For Markdown with structured data, select the existing section and put the normalized object inside one fenced block with the info string `json research-checkpoint`. Other fences can hold examples. Free-form Markdown without a structured checkpoint produces an incomplete report with its pinned locator for manual review.

The [checkpoint schema](../schemas/checkpoint-record.json) describes the normalized fields. Preserve their original values, classifications, and legacy extensions in the canonical files. The validator reads identity, milestone, requirements, owner, scope, gates and verdicts, claims and their verification state, decisions and assumptions, commands, environment, test outcomes, errors, counterexamples, approvals, blockers, review state and next action. Use explicit unknowns and empty lists where appropriate. A complete report verifies continuity and required integrity. The recorded outcomes, review state and approvals govern scientific use.

## Record the Git snapshot and required objects

- `git.head` is the producer's recorded HEAD before saving the checkpoint. Record its full commit, `git.base` and `git.branch`. Pass the later commit that contains the checkpoint as `--revision`. The validator checks ancestry, changes after the recorded HEAD, and the receiving checkout's HEAD.
- `claimed_paths` contains repository-relative files or directories. A string belongs to the task owner. An object with `path` and `owner` records another owner explicitly. The checkout must have a clear scope. Staged, unstaged or untracked changes in that scope are reported and block a complete handoff.
- `git.changes` records producer changes for transfer. Use `path`, `owner` and `states` with one or more of `staged`, `unstaged` or `untracked`, plus the SHA-256 of the agreed shared bytes. A required producer change must be present at `--revision` and match its digest. After the producer snapshot, the scoped diff can include the checkpoint and profile plus verified producer changes. Files that only exist on the producing host are unavailable for transfer.
- `artifacts` supplies `id`, `path`, `sha256` and, if needed, an ancestor `revision` and `required: false`. Check only the explicitly listed objects. Each verified artifact is a regular Git blob of up to 8 MiB. For large or separately stored required evidence, use authorized manual verification or an approved small reproducibility record that genuinely satisfies the gate. The tool uses local objects with offline Git access.
- `review_requirement` is `independent`, `standard` or `none` according to the project. Known review states are reported as recorded. For a custom label, the report uses `local` and the receiving agent reads the original state. Keep model information within the policy from the pinned profile.

## Verify the checkpoint and exchange the handoff

The following example assumes `rc_cli` is the path to the verified installed script, `project_root` is the checkout root and `shared_sha` is the agreed full SHA. Use the same task and optional `--profile` and `--milestone` for both agents.

```sh
python3 -I -B "$rc_cli" checkpoint \
  --project-root "$project_root" --revision "$shared_sha" --task T1

python3 -I -B "$rc_cli" handoff build \
  --project-root "$project_root" --revision "$shared_sha" --task T1 \
  --sender producer --recipient reviewer --format markdown
```

The manifest is written to stdout in JSON by default or Markdown with a structured block. Save it only in the authorized project store. It carries the task, requirements, gates, roles, review requirement, locators, digests and verified required changes. It points to the exact next-action field in the checkpoint. Read commands and their environment at the canonical locator with the project's permissions.

In the receiving session, use its own installed copy of the script, checkout path and agreed full SHA. Open the received JSON or Markdown manifest from the authorized location.

```sh
python3 -I -B "$rc_cli" handoff verify \
  --project-root "$project_root" --revision "$shared_sha" --task T1 \
  --recipient reviewer < "$manifest_path"
```

The receipt reports `VERIFIED_IN_THIS_CHECKOUT` only after revalidating the recorded revision, checkpoint, required artifact digests, role and clean scope. A producer manifest records `UNVERIFIED` until the receiver checks it. Role IDs refer to the canonical assignment and authorization remains with the project. Before resuming, inspect the pointed-to next action and any required reviews. Record a change of ownership through the existing project procedure.

Exit 0 reports `COMPLETE`. Exit 2 with a report means `INCOMPLETE` fields or `BLOCKED` access, integrity or ownership. Exit 1 means incompatible or invalid input. `checkpoint --schema` and `handoff build --schema` display the packaged schemas. If tools or an accessible immutable checkout are missing, use the [manual handoff](cross-agent-handoff.md) with the pinned checkpoint, explicit unknowns, and an independently confirmed next action.

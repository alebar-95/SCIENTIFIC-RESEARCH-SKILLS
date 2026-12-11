# Context Builder

Use the read-only Context Builder when a project has a reviewed context profile and Git and Python 3.10+ are available. Invoke the script from the verified copy of this skill. On Windows, use `py -3 -I -B` if appropriate.

```sh
python3 -I -B .agents/skills/research-core/scripts/research_core.py context \
  --project-root <checkout-root> --revision <full-commit-id> --task <task-id>
```

For Claude Code use the same path under `.claude/skills`. Resolve an ambiguous skill name by opening the intended repository copy explicitly. Use an absolute script path when running from another directory. `context --schema` displays the packaged [profile schema](../schemas/context-profile.json).

The default profile is `research-context.json` at the pinned revision. Specify a different repository-relative path with `--profile`. Obtain the agreed commit and task from the canonical queue or handoff. Supply `--milestone` to check the task mapping. The tool uses local Git objects and prints a JSON index to stdout. Exit 0 means the required locators, including at least one L1 source, and direct dependency references were resolved. Exit 2 with a JSON index means required inputs are incomplete or blocked. Exit 1 indicates an invalid profile or locator. A complete index grants no authorization to run a task.

## Map existing records

Select only project-approved locators. A profile stores pointers and field mappings alongside the project's records. Preserve the existing queue, checkpoints, and taxonomy. Keep task and dependency states in the canonical records. When exposing a state in a profile, use an approved projection and leave unknown states unset. The index reports direct dependencies and their declared state.

```json
{
  "schema_version": "1.0",
  "project": "fixture",
  "budget": {"limit": 6000, "unit": "tokens"},
  "sources": [{"id": "rules", "level": "L0", "path": "AGENTS.md", "required": true}],
  "tasks": {
    "T1": {
      "milestone": "M1",
      "sources": [
        {"id": "checkpoint", "level": "L1", "path": "CURRENT_STATE.md", "anchor": "T1", "required": true},
        {"id": "criterion", "level": "L2", "path": "status.json", "anchor": "/criteria/T1"},
        {"id": "data", "level": "L3", "path": "artifacts/raw.dat"}
      ]
    }
  },
  "model_policy": {"allow_model_id": false, "capability_key": "model_tier"}
}
```

Markdown anchors match one exact ATX heading outside fenced code blocks and select its section through the next peer or higher heading. JSON anchors are RFC 6901 pointers such as `/criteria/T1`. Omit the anchor for a whole text file. Markdown and JSON remain in their original files, including unrecognized legacy fields. Optional additions to a version 1 profile are tolerated. An unsupported major version or ambiguous locator requires a profile review. Keep paths relative and portable. L3 entries report locators only. A source requested at L0–L2 can be at most 256 KiB. Choose a smaller canonical index when a record exceeds the limit.

Selected rows identify the Git revision, source path, optional anchor and SHA-256 of the entire blob. `size_bytes` counts UTF-8 bytes of the selected section or compact ASCII-escaped JSON value. The total counts a repeated identical locator once. A byte budget preserves required sections and lists optional omissions. The budget reports the byte size even when required material exceeds the limit. With a token budget, `budget_status` is `INCOMPLETE` while the content index can be complete. Read any omitted evidence required for the decision through a new scoped locator.

Optional `agent.recommended` entries can supply capability tier and reasoning effort. Record session observations in the session checkpoint under the local policy. Legacy `agent.observed` entries describe saved observations. The default policy rejects `model_id` in the versioned profile. Set `allow_model_id: true` only with project authorization. Set `capability_key` to `model_tier` when the project uses that field. Keep sensitive details out of locator names. Use an explicit `bytes` budget for an enforceable size comparison.

## Continue without the runtime

When Git, Python, the pinned profile, or required evidence is unavailable, follow the [continuity reference](project-continuity.md). Read the relevant sections of the canonical Markdown or JSON records, record unavailable inputs and their next action, and preserve the original claim types and review gates.

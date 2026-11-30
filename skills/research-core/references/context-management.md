# Context management

Check the host's context indicator only when it is available. Use the following internal working bands, independent of any host's compaction threshold. At a boundary use the higher band.

| Reported occupancy | Action |
| --- | --- |
| 0% to under 50% | Continue normally and retrieve evidence selectively. |
| 50% to under 70% | Check progress and finish the current bounded step where practical. |
| 70% to under 80% | Update and read back the relevant project checkpoint. |
| 80% to under 90% | Prepare a handoff if needed. Decide whether to compact or reopen after preserving state. |
| 90% to 100% | Prioritize recording evidence, changes and the next reproducible action. Defer new work until continuity is secured. |

If the indicator is absent, label usage unavailable. Checkpoint after major milestones, before large reads or runs when context is already fragmented, on host warnings, before handoff, and at the user's request.

## Preserve state, then compact or close

1. Use the existing project state and task records. Follow [project continuity](project-continuity.md) and link the immutable evidence for objectives, decisions and rationale; equations, parameters, units and boundary conditions; source locators and DOIs; numerical and experimental evidence and verification status; hypotheses, assumptions and uncertainty; failed attempts and model limits; fingerprints and artifact paths; ownership, pending gates and the next smallest reproducible action.
2. Capture the actual Git state with branch, commit, PR if available, and staged, unstaged and relevant untracked paths. Review the diff for concurrent edits. Use an authorized durable place for pending changes only when needed; keep secrets and prohibited data out. Treat cross-session access as unconfirmed until checked. Preserve validated artifacts and other owners' files. Follow project authorization before making commits or transmitting any changes.
3. Read back the checkpoint and record where the next session can find it. For planned compaction, use an exposed host control or start a fresh session with the checkpoint path when more suitable. If automatic compaction happens first, recover from durable records and observed Git state, marking missing evidence explicitly. Apply the same checks on resume after either kind of compaction.
4. For a transfer across hosts, use [cross-agent handoff](cross-agent-handoff.md). Follow the project's language for artifacts and its policy for persistent capability and reasoning fields.

## Resume from evidence

Identify the project, workspace, branch and revision. Read the relevant checkpoint section. Check Git status, concurrent changes and artifact hashes or recorded fingerprints before acting. Separate verified results, assumptions, hypotheses and open gates; retrieve only the files needed for the next authorized, reproducible step. Reuse eligible results under the project's acceptance and revalidation rules. Record newly blocked or partial work without treating it as completed.

## Host controls

- **Claude Code.** In interactive surfaces that expose them, consult `/context`, use `/compact` after a saved checkpoint, and use `/clear` only when a fresh context is intended and the required state is accessible. Check the installed surface for `PreCompact` and `PostCompact` support. A hook can signal or check checkpoint presence where supported. Scientific completeness requires explicit evidence review. This skill supplies no hooks.
- **Codex.** Use an exposed context indicator and `/compact` where supported by the interactive surface. In Web or any surface without those controls, checkpoint at milestones and reopen or start a fresh task with the checkpoint locator. Read back state and verify it on resume. Use current host controls and current session permissions.

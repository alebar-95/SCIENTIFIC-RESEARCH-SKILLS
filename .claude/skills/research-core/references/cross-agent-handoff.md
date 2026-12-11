# Cross-agent handoff

Write a short handoff in the authorized project store and link it from the checkpoint. Use Markdown and project-relative paths so Codex and Claude Code can resume from the same revision. Include:

- Project, task ID, authoring host, date, branch or revision, and goal.
- Scope, authorization boundaries, acceptance criteria and current verdict.
- Capability tier, reasoning effort and selected skills as observed, with model identifiers only if project policy allows; receiver checks its own availability.
- Evidence paths and digests, claim types, documented verification or validation and criterion outcomes, exact commands with redacted parameters, environment and required approvals.
- Decisions, failed attempts, stale artifacts, pending uncertainty, and the next smallest reproducible action.
- Ownership and file boundaries if work is concurrent.

The receiver checks revision, artifact integrity and applicability, then resumes from the next action. Escalate conflicting decisions with evidence and preserve both histories until reconciled. Keep credentials, confidential source excerpts, private session state and unsupported absolute paths out of portable handoffs.

When both hosts can run the packaged [Handoff Builder](continuity-tools.md), share its manifest in the already authorized project store. Have the receiving agent verify it in its own checkout at the agreed revision. Use the resulting receipt as evidence of access from that checkout and confirm any change of responsibility through the project's approval process.

For handoffs caused by context saturation or session closure, follow [context management](context-management.md). Confirm which pending changes the receiving host can actually access before assigning the next action.

# Project continuity

Use the existing project checkpoint convention. When none exists and the project can store notes, create a durable Markdown checkpoint at a user-approved project location or within the current repository, such as `research/<project-id>/checkpoint.md`. If writing is unavailable, return a portable checkpoint in the response. Find the relevant section by project, decision or run ID and read only related evidence.

## Checkpoint fields

| Field | Record |
| --- | --- |
| Identity | Project, task and run IDs, date, revision, superseded record |
| Intent | Objective, scope, constraints, acceptance gates with units |
| Decisions | Model, reasoning level, skills, assumptions and rationale |
| Reproduction | Relative artifact paths, SHA-256, command, code/input revisions, solver settings and environment |
| Evidence | Claim type, value and uncertainty, source or artifact, observed vs. inferred, reuse status |
| State | Pass, fail, pending or blocked for each gate, stale evidence, owner and next action |

A reuse fingerprint covers the relevant code and data, physics setup, solver options, seed where applicable, and environment that affects the result. Compare it against the new scope and criteria. A relevant change triggers focused revalidation. Append or supersede with traceable dating rather than overwriting history, and keep large artifacts outside the checkpoint. Record metrics only if observable. Link the handoff when needed.

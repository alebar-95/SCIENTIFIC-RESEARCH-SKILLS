# Project continuity

Use the existing project checkpoint and task conventions, including ownership and claimed paths. Keep the record in the project's established source of truth. When none exists and the project can store notes, create a durable Markdown checkpoint at a user-approved project location or within the current repository, such as `research/<project-id>/checkpoint.md`. If writing is unavailable, return a portable checkpoint in the response. Find the relevant section by project, decision or run ID and read only related evidence.

For a mapped record and a pinned Git checkout, use the [Checkpoint Validator](continuity-tools.md) to check fields, required artifact digests, and scoped changes. Read unresolved fields in the canonical checkpoint and follow local review policy.

## Checkpoint fields

| Field | Record |
| --- | --- |
| Identity | Project, task and run IDs, date, revision, superseded record |
| Intent | Objective, scope, constraints, acceptance gates with units |
| Decisions | Capability tier, reasoning effort, skills, assumptions and rationale. Follow project policy on model identifiers. |
| Reproduction | Relative artifact paths, SHA-256, command, code/input revisions, solver settings and environment |
| Evidence | Claim type, documented verification or validation, criterion outcome, local label, value and uncertainty, source or artifact, observed or inferred, origin if reused |
| State | Pass, fail, pending or blocked for each gate, stale evidence, failed attempts, owner and next action |
| Working tree | Branch, base commit, PR, staged, unstaged and relevant untracked paths, owners and approved durable location |

A reuse fingerprint covers the relevant code and data, physics setup, solver options, seed where applicable, and environment that affects the result. Compare it against the new scope and criteria. A relevant change triggers focused revalidation. Run each fresh check or independent reproduction required by the current gate even if the fingerprint matches. Preserve dated history through append or supersession and keep large artifacts outside the checkpoint. Record metrics only if observable. Link the handoff when needed.

Use the read-only CLI when the task has mapped evidence and execution inputs. [Evidence and reuse](evidence-and-reuse.md)

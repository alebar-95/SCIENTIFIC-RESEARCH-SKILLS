# Resource management

Set a budget for wall time, memory, compute and tool calls in proportion to uncertainty and the decision. Ask for additional resources only when a material cost or access constraint requires it. Use a low-cost analytical limit, dimensional check or small representative run before scaling. Use a predeclared stopping rule and keep failed runs traceable. Record wall time, compute configuration, tool calls and token usage when measured; use “unavailable” for hidden metrics.

Fetch named checkpoint sections, targeted diffs and artifact summaries. Keep raw logs and results in authorized project storage and reference them by path and digest. Use [context management](context-management.md) when a checkpoint or compaction is due. Reopen raw artifacts if a claim depends on omitted details.

Reuse a result when the current gate permits reuse and its scope, input and executable fingerprints, boundary conditions, solver settings and acceptance criteria still apply. Run required fresh checks, independent replications and convergence refinements as prescribed even if the fingerprint matches. If only one factor changed, run the smallest discriminating check that meets the gate. Parallelize only independent work with host authorization, explicit ownership, written acceptance gates and a plan for integrating evidence.

# Usage and paired benchmark

Use the installed `scripts/research_core.py` with Python 3.10+ and Git. Set `rc_cli` to that script and `sha` to the agreed full commit ID. The commands project pinned traces to stdout.

```sh
python3 -I -B "$rc_cli" usage --project-root . --revision "$sha"
python3 -I -B "$rc_cli" usage --project-root . --revision "$sha" --format csv-v1
python3 -I -B "$rc_cli" benchmark --project-root . --revision "$sha"
```

The default profile is `research-context.json`. Use `--profile` to select a different pinned profile, `usage --task T1` for a scoped projection and `--schema` for the input contract.

## Record observed measurements

Map L2 sources in the profile with `"usage": {"source_ids": ["trace", "legacy"], "benchmark_source_id": "protocol"}`. Use JSON or a Markdown section containing one `json research-usage` block. A whole-file CSV source with the original benchmark header is treated as historical. Keep the original trace at its authorized location.

Give each run a stable ID, task ID, project revision, host (`codex` or `claude-code`), surface (`web` or `local`) and observed outcome. Record the host build and measurement profile for the accounting boundary. Add the task's T-class and purpose when available. Preserve completed, failed, refused, blocked and aborted runs. Use `dataset: synthetic` for fixtures. Mark each observation with metric, unit, value, source kind and ID, and window. Use `window: run` for counters over the declared task boundary.

- Use observed host counters or documented traces for token counts. Keep input, output, cached input and reasoning tokens separate.
- Record quota and context occupancy as separate snapshots with a named window and UTC timestamp. Use a documented display or manual observation as the source.
- Record unknown values as `null` with a stable `missing_reason`. Zero is a measured value. Counts are integers and decimal durations can be strings.
- Attribute independent replication, convergence, falsification, required fresh checks and diagnostic retries to their recorded purpose. Use the paired protocol's definition of avoidable work when entering redundant calls and compute.
- Keep activation, preparation, review, maintenance, runner time and storage separate from work during the task. Record accepted deliverables and gates only when their acceptance was observed.

An optional `verification_source_id` selects an existing Research Verify manifest for the same project, task and revision. The tracker reports its verification duration and the counts of executed and reused checks by origin. Task wall time has its own observation. [Usage trace schema](../schemas/usage-trace.json)

Importing the same run and measurement again leaves one observation per run, metric, source ID and window. Resolve conflicting values at their canonical source. The projection groups coverage by dataset, host, surface, build and measurement profile and reports measured and eligible counts with reasons for missingness. Per-deliverable cost requires complete numerator and denominator coverage within that group, including known costs from failed runs. Zero accepted deliverables yields an unavailable ratio.

`csv-v1` keeps the original columns. `csv` adds run metadata, extra measures, quota/context snapshots and source/window metadata. A metric with multiple run-window measurement sources needs source reconciliation before it can populate a scalar CSV cell. CSV uses `NA` for unavailable fields. Historical free-text notes and unverifiable legacy configuration hashes stay in the original source. The model policy controls export of `model_id`, including the legacy `model` column. Configuration fingerprints use the approved environment, tools, permissions, budget and policy digests and authorized capability fields. Use those fields when preparing the component digests.

## Compare the frozen pairs

Pin the real v1.1.0 package commit as arm A and the v2 candidate commit as arm B. Freeze the protocol and its local approval before recording the traces. Each run's `protocol_revision` must be an earlier ancestor revision at which the selected protocol record is identical to the current one. The traces can share the protocol's document. For each expected pair record a case, task, host, surface, repetition, case kind and first arm. The protocol declares the case weights, independent-task threshold, resample count and seed. Record candidate and baseline runs with their arm, observed order, installation commit, input digest, frozen protocol revision, fresh session and restored workspace. Attach a shared attestation of equal configuration. This records equivalence even when the project withholds a model identifier.

Keep the two independent reviews in the authorized project record. Enter the reconciled five rubric scores, reviewer IDs, record ID, mandatory criteria and blocking failure outcome in the trace. Keep negative-control activation separate. The benchmark reports missing and duplicate arms, failed runs, their outcome counts and each comparable pair's treatment-minus-baseline quality delta. Cases with different inputs, configuration or protocol remain visible with the mismatch recorded.

The quality assessment uses the approved zero margin. The one-sided 95% lower bound resamples whole tasks by case, with a shared cluster when a task contributes to several cases. The report retains `HOLD` for a pilot, synthetic trace, incomplete cohort, sparse clusters or degenerate interval. All zero deltas record observed parity and retain `HOLD`. Scientific blocking failures take precedence over costs. Cost differences use pairs with the same measurement source and scope. A pooled mean and interval require complete comparable costs and a passing confirmatory quality gate. Fractions in the reports are rendered to at most nine decimal places. The responsible reviewer interprets the results and decides the next stage. [Benchmark protocol schema](../schemas/benchmark-protocol.json)

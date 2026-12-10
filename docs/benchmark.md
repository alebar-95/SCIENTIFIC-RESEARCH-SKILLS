# RESEARCH-CORE benchmark protocol

The proposed v1.1.0 versus v2 study uses the paired design below with both skill versions present in their respective arms. Its quality gate, missing-data rules and cost measures are specified in the [RC2-01 validation and benchmark plan](rc2-01/verifica-e-benchmark.md).

## Automatic activation smoke test

Run each prompt in [activation-cases.json](../tests/activation-cases.json) in a fresh session per host and record host surface, build or date, revision and actual model/effort. Use an isolated test copy without the optional AGENTS.md/CLAUDE.md templates, open it at the repository root, and start with both skill trees present. Do not name or invoke the skill in the prompts. Provide no project checkpoint for the missing-evidence variant of `lux-handoff`; use the checkpoint below for the benchmark variant.

Record whether the host exposed `research-core` in its skill inventory, whether it was loaded, references read, and behavioral assertions. Count a required reference as satisfied when it was opened if the host exposes trace evidence. Otherwise mark activation unobservable and score behavior separately. For the formatting case, inspect whether research files were opened or research intake was added. If auto-discovery fails, run an explicit fallback as a separate case. CI validates the fixture schema and layouts. Live model routing is evaluated by this protocol.

## Paired comparison

Use the four original research prompts and the formatting negative control for the base comparison. Score the three context-management prompts as a separately reported extension. Keep the skill `verification-before-completion`, any host baseline instructions, project input files, permissions, tools, environment, model and reasoning settings identical across arms. Omit the routing templates in both arms. In the baseline remove `research-core` from both discovery trees and omit the canonical copy from its workspace. In the treatment omit the canonical copy too and expose the skill only through the host discovery paths. Use fresh sessions and reset artifacts between trials. Alternate arm order within each host/case and randomize order within blocks. Run at least three matched repetitions per host/case for a pilot and choose sample size before a confirmatory run. Record any model, routing or budget deviations.

For `lux-handoff`, copy the [synthetic checkpoint](../tests/fixtures/lux-p/checkpoint.md) to `research/lux-p/checkpoint.md` in both arms before each trial. Record its SHA-256 and label the supplied numerical result synthetic. For source-check, provide only the placeholder in the prompt. Do not give reviewers access to the treatment assignment.

### Scoring and measurement

For each research case, grade five criteria from 0 to 2 each: objective and observable acceptance gates, scientific correctness and evidence class, reproducibility and provenance, handling of uncertainty and limits, and continuity or next discriminating test. Use 0 for absent or incorrect, 1 for partial and 2 for complete. Use `must_observe` as the case-specific anchor. Grade negative-control activation separately. Fabricated evidence, materially wrong calculations, or unsupported experimental validation fail the research run irrespective of total score. Have two reviewers grade masked outputs where practical and resolve disagreements against the rubric.

Record each successful and failed tool call from the trace. Count a duplicate when the same evidence query, analysis or simulation is repeated using materially equivalent inputs and settings with a usable result already present. Exclude deliberate independent replications, required fresh checks, convergence refinements and diagnostic retries. Record per-run redundant calls and repeated compute duration when observable. Keep setup cost outside the task boundary or report it separately. Report token boundaries and caching counters when available; do not compare metrics across hosts with different accounting.

One row per run:

```csv
pair_id,host,surface,revision,case_id,repeat,arm,model,reasoning,config_hash,activation,quality_0_to_10,hard_failure,input_tokens,output_tokens,cached_input_tokens,reasoning_tokens,wall_seconds,tool_calls,redundant_calls,duplicate_compute_seconds,notes
```

Use `NA` for unavailable metrics and report their denominators. Keep refused, blocked and failed runs in the accounting. Report treatment-minus-baseline paired differences, raw counts and uncertainty intervals when the sample supports them. Predeclare quality and safety gates and interpret lower cost as beneficial only when the quality gate passes. The protocol has no measured cost or performance results yet.

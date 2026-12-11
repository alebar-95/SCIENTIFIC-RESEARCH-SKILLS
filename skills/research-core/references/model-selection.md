# Model selection

At intake state **Recommended model** and **Recommended reasoning level** separately in the conversation, subject to project policy. Use the capability tier when model disclosure is restricted. Identify current session settings, a model selector, runner metadata or other actual evidence of availability. State the observed choice separately if it differs. If availability is unknown, retain the current configuration and say what you can observe.

In saved records use `capability_tier` and `reasoning_effort` when available, distinguishing recommendations from observed settings. Follow the project's own field names, such as `model_tier` in MATERIA. Persist `model_id` only when project policy expressly allows it. Apply that policy to checkpoint files, handoffs, templates, views, logs, CSV exports and exported configuration fingerprints. Use `NA` for an unidentified or prohibited value in a required legacy CSV column. Benchmark pairing requires an authorized attestation of the same configuration. A shared capability tier alone cannot establish equivalence.

Choose based on the scientific decision and cost of error. Routine extraction, known-format transformations, and deterministic checks may need little reasoning. Model-form selection, ambiguous evidence, competing hypotheses, coupled nonlinear physics, verification failures, and high-impact decisions justify greater effort or an independent check where permitted. Use an analytically simpler problem or stronger deterministic test to reduce work before reducing reasoning effort. Never lower reasoning solely to save tokens. Revisit the recommendation if uncertainty or complexity increases. Keep the benchmark's actual configuration fixed within paired trials.

## Restricted project record example

This synthetic project uses `model_tier` for its capability field and restricts identifiers. Its saved observed settings use the following fields even if the host exposes an identifier.

```json
{
  "model_tier": "advanced",
  "reasoning_effort": "high"
}
```

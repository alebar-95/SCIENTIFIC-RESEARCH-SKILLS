# Scientific audit

Build a claim-to-evidence table. For each claim record scope, source or artifact, uncertainty and three separate fields. `claim_type` describes the claim. `verification_state` records the checks and validations supported by evidence. The criterion outcome records whether the evidence met its prescribed gate. Keep the project's original label and map it only to the extent the source supports. Mark an unverified legacy state unknown. Trace calculations to units and assumptions, and trace numerical outputs to inputs, revision, solver, convergence and check logs.

For a formal review, confirm authorization to review the source and preserve confidentiality. Check controls, bias, confounders, robustness, uncertainty, selective reporting, source coverage and whether the claim generalizes. Spot-check calculations or review them independently where stakes justify it. Prioritize findings by impact and cite the affected evidence. Offer a specific corrective test or document what remains unresolved.

Close with evidence for passed, failed, blocked or pending gates. For evidence eligible for reuse, record its original run, revision, scope and artifact locator. Update the checkpoint and reserve claims of measured improvement for comparable observations.

## Claim-to-evidence examples

These illustrative records keep the type, documented verification and criterion outcome independent.

| Case | Claim type | Verification state | Criterion outcome |
| --- | --- | --- | --- |
| Negative result refutes a mechanism | Hypothesis | Counterexample independently checked | Failed |
| Input chosen for a sensitivity analysis | Assumption | Check not performed | Pending |
| Approximate value without an executed calculation | Estimate | Check not performed | Pending |
| A published value with its table locator | Fact attributed to a source | Source and locator checked | Not applicable |
| Analytic limiting case | Theoretical result | Derivation checked | Passed |
| Solver output with a passing convergence check | Numerical result | Convergence checked | Experimental validation pending |
| New measurement from a calibrated instrument | Measurement | Instrument calibration checked | Comparison pending |
| Legacy numerical result with no supporting check | Numerical result | Unknown | Pending |

## Freshness and reuse examples

Each case has a matching fingerprint and an intact prior artifact. The current gate determines whether a new execution is required.

| Case | Matching fingerprint | Action |
| --- | --- | --- |
| Software completion requires a fresh check | Yes | Execute the required check on the current revision |
| Scientific gate requires independent reproduction | Yes | Run an independent reproduction |
| Scientific gate permits reuse and prior evidence remains applicable | Yes | Cite the prior run and record reused evidence |

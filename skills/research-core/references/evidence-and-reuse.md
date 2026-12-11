# Evidence and run reuse

Use the installed `scripts/research_core.py` with Python 3.10+ and Git. Set `rc_cli` to the script under the Claude Code or Codex skill directory and `full_sha` to the agreed commit. All three commands read pinned Git objects and write their report to stdout.

```sh
python3 -I -B "$rc_cli" evidence --project-root . --revision "$full_sha" --task T1 --claim C1
python3 -I -B "$rc_cli" fingerprint --project-root . --revision "$full_sha" --task T1
python3 -I -B "$rc_cli" reuse --project-root . --revision "$full_sha" --task T1 --evidence-id E1
```

The commands use the project's `research-context.json` or an explicit `--profile`. Use `--milestone` to assert the task's milestone. `evidence --schema` and `fingerprint --schema` print the input schemas shipped with the skill. Exit code 0 means the projection or assessment completed. Exit code 2 reports `INCOMPLETE` or `BLOCKED` in JSON. Invalid inputs are rejected with a diagnostic.

## Map the project records

Reuse L2 locators in the task's profile. A registry-only mapping needs `source_id`. A fingerprint-only mapping needs `request_source_id`. Reuse needs both.

```json
{
  "schema_version": "1.0",
  "project": "fixture",
  "tasks": {
    "T1": {
      "sources": [
        {"id": "registry", "level": "L2", "path": "AUDIT.md", "anchor": "T1 evidence"},
        {"id": "run", "level": "L2", "path": "run-request.json"}
      ],
      "evidence": {"source_id": "registry", "request_source_id": "run"}
    }
  }
}
```

Use JSON with an optional JSON Pointer anchor or a Markdown section containing one `json research-evidence` or `json research-run` fenced block, respectively. Version 1 accepts additional optional fields. `records_pointer` selects a local array and `fields` maps canonical fields to pointers relative to each row. For example, `"records_pointer": "/audit/entries", "fields": {"id": "/local_id"}` maps an existing ID without a rewrite. Resolve unstructured notes and local terminology with the project owner. [Context profile](../schemas/context-profile.json)

## Index evidence

Use stable IDs for records, claims, tasks, requirements and checks. Keep `local_label`, `claim_type`, `verification_state`, `review_state`, `validity` and each check's `outcome` independent. A failed check or falsified hypothesis stays in the index. Use `unknown` for undocumented states and `null` for unknown quantities of uncertainty. For known uncertainty record a decimal magnitude with the same unit, or `{"not_applicable": "project justification"}`. Record a vector or tensor as one quantity whose `value` is a rectangular nested list of decimal strings with a single unit, such as `{"value": [["168.4", "121.4"], ["121.4", "168.4"]], "unit": "GPa"}`. Its uncertainty is a scalar or has the same shape. Keep withdrawn records and use `supersedes` to name records replaced by a correction. Identify prerequisites through `dependencies`.

The report links each row to a revision, path, source digest, anchor and pointer. Read that record for the domain, conditions, criterion definitions and any original fields. `--claim` selects rows by claim ID. Repository sources have a pinned path and optional anchor. Project source IDs and DOI references such as `doi:10.1103/PhysRevB.59.1758` are recorded for the project's source verification. The DOI suffix is kept verbatim, including characters such as `<` and `>`. Artifacts have an ID, a Git locator and a SHA-256 digest. The index lists declared artifacts and lineage issues. The reuse assessment checks accessibility and integrity. [Evidence schema](../schemas/evidence-records.json)

## Fingerprint the execution

Set `target` to the execution node that answers the current task. For each reachable node, declare the actual code, inputs, equations, configuration, units, materials, geometry, mesh, boundary and initial conditions, solver name/version/options, tolerances, seed, precision and environment. Document each inapplicable field in `not_applicable`. Unknown execution fields block the fingerprint. Put run metadata and acceptance policy outside `execution` so changes to those records leave the input identity stable.

List code and input files by stable ID, repository-relative path and SHA-256 of Git blob bytes. An optional full `revision` refers to a specific historical blob and is included in the hash. With no explicit revision the digest is checked at the requested commit, so a change elsewhere in the checkout leaves the fingerprint stable. List upstream nodes under `dependencies` and bind each edge to the output artifacts actually consumed, as in `{"id": "thermal", "input_ids": ["thermal-output"]}`. The project mapping supplies that relationship. The hash includes the bound input files and upstream execution fingerprints. Changes propagate through the reachable graph. Output digests for the target remain with the evidence record.

The `fingerprint/1` encoding uses SHA-256 over UTF-8 JSON with sorted NFC keys and no whitespace outside strings. Decimals use `{"value": "0.01", "unit": "K"}` and are normalized without unit conversion. Vectors and tensors use rectangular nested lists of decimal strings in `value`, normalized element by element. Integers and booleans retain their JSON types. Keep sequence order and sort the file sets and dependency edges by stable ID. A change to an exclusion reason leaves the fingerprint stable. A change to which fields are excluded changes it. [Run request schema](../schemas/run-request.json)

## Assess applicability before skipping a run

Record a completed run's ID, revision, target and execution digest in the evidence record. Pin the current reuse policy in the run request. A candidate is eligible when all the following hold.

- The protocol explicitly permits reuse and permits evidence from a previous execution.
- The target and execution fingerprints match. The domain and conditions match the current scope, and the evidence covers every requested requirement ID.
- Each requested criterion has the same definition and a recorded pass supported by artifacts. Record the test method and threshold and include protocol versions when relevant. The project reviewer assesses the adequacy of the checks and whether their assumptions still hold.
- The evidence and its prerequisite chain are active, accepted and verified or validated as documented. Numerical results and measurements include quantities. Recorded quantities have known uncertainty or a justified exclusion. Historical coordinates and required artifacts are available with matching digests. The current checkout is at the agreed revision and the scoped inputs and records are clean.

Use `--no-cache` or `--purpose independent` for an independent reproduction. The required purposes also include `convergence`, `falsification`, `regression`, `diagnostic` and `fresh_check`. Pinned purposes and `fresh_required` flags at the protocol or criterion level can require a new execution. `BYPASS` instructs the caller to run a fresh check through the approved method. `NO_REUSE` means a reuse prerequisite needs new evidence or resolution. Both produce exit code 2. A `REUSE` report carries `evidence_origin: reused` and names the original run. Preserve that provenance in the checkpoint.

Structured locators use the Context Builder's 256 KiB source limit and artifacts use the Checkpoint Validator's 8 MiB Git blob limit. For large or external artifacts, follow the project's procedure to verify integrity and applicability manually. A missing proof leaves automated reuse blocked. [Scientific audit](scientific-audit.md)

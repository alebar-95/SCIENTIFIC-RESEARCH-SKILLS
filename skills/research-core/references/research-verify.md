# Research Verify

Use `verify` to execute an agreed task's software or scientific checks with Python 3.10+ and Git. Review the project-owned profile at the agreed commit and run it in a clean checkout at that exact revision. Set `rc_cli` to `scripts/research_core.py` inside the installed skill, `sha` to the full commit ID and `report_dir` to a new directory under an existing parent. Use an authorized output location outside the checkout for repeat runs.

```sh
python3 -I -B "$rc_cli" verify --project-root . --revision "$sha" --task T1 \
  --report-dir "$report_dir"
```

The default profile is `research-context.json`. Use `--profile` for a project-specific Git-relative path and `--milestone` to assert the task's milestone. `verify --schema` prints the packaged context profile schema.

## Authorize commands and criteria in the profile

Define each approved command once by ID. Give its exact `argv`, per-command timeout, working directory and relevant versioned input paths. The working directory defaults to `.` at the project root. `python` selects the interpreter running RESEARCH-CORE. Other executable names resolve through executable search paths supplied by the host. Record their version under `version` when known. Pin the relevant toolchain and put any version checks needed for acceptance in the approved command.

The task lists its checks in execution order. Each check selects a command by ID. Applicability is an explicit boolean or `null` when unknown. Use `applicability_reason` to explain the scope and `skip_reason` to record a planned deferral. `required` and `fresh_required` default to `true`.

```json
{
  "schema_version": "1.0",
  "project": "fixture",
  "commands": {
    "convergence": {
      "argv": ["python", "-B", "checks/convergence.py"],
      "inputs": ["checks/convergence.py", "config/criterion.json"],
      "timeout_seconds": 30
    }
  },
  "tasks": {
    "T1": {
      "verification": {
        "budget_seconds": 45,
        "checks": [
          {"id": "C1", "command_id": "convergence", "applicable": true, "requirement_id": "R1", "criterion_id": "G1"}
        ]
      }
    }
  }
}
```

Commands run as argument vectors with closed stdin and a limited host environment. Their code runs with the operator's permissions, so use approved project commands and inputs. Use portable paths and keep credentials and restricted identifiers out of command arguments and reportable logs. Check commands should preserve the agreed checkout. The runner checks Git state before each execution and again afterward. On POSIX systems it also stops processes that a check leaves running in its session when the check ends. On Windows, a check must stop its own background processes.

Total execution time is limited by the profile's `budget_seconds`, and a call can tighten it with `--budget-seconds`. Mark expensive commands with `"heavy": true`. Running one requires `--allow-heavy` with an explicit `--budget-seconds` within the resources authorized by the owner. Plan skipping or a depleted budget remains visible in the report.

## Read the outcome and provenance

Use `--no-cache` to execute a fresh check for an independent reproduction, convergence, falsification, regression or another freshness requirement. For evidence eligible for reuse, set `fresh_required` to `false` and give `evidence_id`, `criterion_id` and `requirement_id`. The pinned evidence request must cover both IDs and permit reuse. The existing applicability, integrity and freshness checks still apply. If the evidence is ineligible, the runner attempts the approved fresh command. An accepted reuse carries the original run ID, fingerprint and revision.

| Outcome | Meaning |
|---|---|
| `PASS` | An approved command exited successfully on the pinned checkout or applicable evidence satisfies the check. |
| `FAIL` | The executed command returned a nonzero exit code. |
| `INCOMPLETE` | Applicability is unknown or execution was interrupted, for example by timeout. |
| `BLOCKED` | A prerequisite is unavailable, including the correct checkout, input or allowed executable. |
| `SKIPPED` | The check was deferred or lacked time or authorization for execution. |
| `NOT_APPLICABLE` | The pinned check falls outside the stated scope. |

Suite exit 0 requires every applicable required check to pass and at least one successful fresh execution. An observed check failure gives exit 3. Blocked, incomplete, skipped, empty and inapplicable suites return exit 2 with a JSON summary. Invalid profile or runtime arguments give exit 1. The argument parser reports command-line syntax errors on stderr. Preserve every check outcome as well as the suite state. Scientific classification and Stage-Gate approval come from the project protocol and responsible reviewer.

The summary goes to stdout. `--report-dir` writes a separate `manifest.json` with the pinned profile, command and input locators, exit code, observed duration, tool version when available and provenance for each check. Command output is discarded after hashing the bounded log prefix unless `--save-logs` is supplied with the report directory. Each saved log contains up to 64 KiB of combined stdout and stderr. The digest covers the saved prefix and `truncated` records omitted bytes. Excessive output can interrupt the check. Store reports and authorized logs with the project evidence and the retention required by its protocol. [Manifest schema](../schemas/verification-manifest.json)

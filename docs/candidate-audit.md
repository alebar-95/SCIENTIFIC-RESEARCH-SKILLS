# Third-party candidate audit

Static review on 2026-11-26. Names and paths come from Git trees at the commits below. “Reference” means selected as a capability match for possible future review, with no approval to install or execute it. Only the approved entry is vendored. The review inspected manifests, file inventories, instructions, and dependency and security indicators. It did not establish end-to-end compatibility, package availability or the security of deferred scripts. No candidate script was run.

- **CE:** Agent-Skills-for-Context-Engineering, root MIT, collection version 2.6.0. [Pinned repository and license](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/tree/d9202c76d6dc8351e648badb576a6e9b5aae1e7f)
- **KD:** scientific-agent-skills, root MIT, collection version 2.72.0. Some skill headers cite the target library license or declare a different license, as indicated below. [Pinned repository and license](https://github.com/K-Dense-AI/scientific-agent-skills/tree/c21d13b3cc2894680229ba9959a53281acb9200e)
- **SP:** superpowers, root MIT, release 7.0.2. [Pinned repository and license](https://github.com/obra/superpowers/tree/22f0b463e7a5e579904dd6211a520321035526f7)

All paths below are `skills/<name>/SKILL.md` in the indicated source.

| Capability | Verified candidate | Static compatibility and security notes | Decision |
| --- | --- | --- | --- |
| Context compression | CE `context-compression` | Portable instructions, optional Python evaluator and tests with standard-library imports. | Reference. Core checkpoint and resource instructions cover the active workflow. |
| Context optimization | CE `context-optimization` | Portable guidance, optional Python compaction helper. Host context/cache controls vary. | Reference. Overlaps resource management. |
| Filesystem context | CE `filesystem-context` | Python example uses local filesystem and cleanup facilities. Requires path, retention and privacy review. | Reference. Core uses project-scoped records. |
| Multi-agent patterns | CE `multi-agent-patterns` | Python coordination example plus framework-specific or host-specific execution. Delegation depends on authorized tools. | Reference. Core handoff and explicit ownership cover immediate needs. |
| Long-horizon prompting | CE `long-horizon-prompting` | Markdown only in the skill tree. Routes to sibling skills and assumes host-specific long-run controls in some examples. | Reference. Core keeps bounded acceptance and handoffs without the collection. |
| Paper lookup | KD `paper-lookup` 2.4 | curl, network, optional API keys, Python ≥3.11 standard-library helpers. Tool allowlist and credential guidance need host-specific review. | Reference. Prefer authorized lookups and built-in source validation. |
| Literature review | KD `literature-review` 1.11 | Python ≥3.10 and requests, outbound scholarly APIs, optional Pandoc/XeLaTeX or credentialed AI services. Non-scalar host-specific metadata. | Reference. Review data egress and template behavior before inclusion. |
| Scientific critical thinking | KD `scientific-critical-thinking` 1.5 | Offline prose workflow, optional sibling script and OpenRouter key for schematics. | Reference. Overlaps scientific method and audit. |
| Hypothesis generation | KD `hypothesis-generation` 2.4 | Local Python ≥3.11 scripts and JSON assets. Inspect schemas, file handling and execution separately before integrating. | Reference. Core covers discriminating predictions and falsification. |
| Citation management | KD `citation-management` 2.3 | Python ≥3.9, requests, optional scholarly, named endpoints and credentials. Host-specific tool and metadata declarations. | Reference. Overlaps source validation; no keys configured. |
| Peer review | KD `peer-review` 2.4 | Local Python ≥3.11 scripts/JSON. Unpublished text and derived records require confidentiality and file-handling review. | Reference. Core provides portable claim-to-evidence review. |
| Experimental design | KD `experimental-design` 1.5 | Python ≥3.12, NumPy, pandas and pydoe for matrices. Package pins and target wheels require verification. | Reference. Core method covers design without packages. |
| Uncertainty and units | KD `uncertainty-and-units` 1.3 | Python ≥3.12, pint, uncertainties, NumPy and SciPy; static auditor uses standard library. | Reference. Use case-specific units and uncertainty checks pending package audit. |
| Systematic debugging | SP `systematic-debugging` | Portable prose plus Bash/npm helper and TypeScript example. Helper can run project tests repeatedly and inspect filesystem state. | Reference. Use authorized project tooling for root-cause work. |
| Verification before completion | SP `verification-before-completion` | One Markdown file. Read all instructions; no bundled executable, install, network, credentials, privileged tool declaration or sibling reference. Broad trigger and fresh-run guidance overlap core audit in part. | **Approved.** Keep upstream text and root MIT notice. Apply to software completion checks, following host permissions and the research reuse criteria for scientific artifacts. |
| Test-driven development | SP `test-driven-development` | Prose and test-writing reference, project-specific runner examples and sibling workflow references. | Reference. Avoid imposing another automatic development workflow. |
| Writing plans | SP `writing-plans` | Invokes sibling SP skills and delegation flows. Those assumptions vary by host. | Reference. Core includes research acceptance planning. |
| SymPy | KD `sympy` 1.5 | Python ≥3.9, SymPy 1.14.0, optional parser/compilers and packages. Header links SymPy's library license. Review redistribution scope and avoid untrusted expression parsing or code generation. | Reference. Route exact mathematics to an authorized, pinned SymPy runtime as needed. |
| PyMOO | KD `pymoo` 1.6 | Python ≥3.10, pymoo 0.6.2 plus numerical stack and examples. Header says Apache-2.0 while collection root says MIT. Review license scope and avoid untrusted serialized checkpoints. | Reference. Opt in per optimization project after audit. |
| pymatgen | KD `pymatgen` 1.5 | Python ≥3.11, uv, pinned pymatgen/pymatgen-core/mp-api for full workflow. Optional Materials Project access uses `MP_API_KEY`. Audit structure input formats, scientific packages and outbound queries. | Reference. Leave optional per materials project. |

Before approving a deferred skill, review its exact pinned file tree, redistribution terms, executable code, input and output boundaries, dependency resolution, permission assumptions and destination-specific smoke tests. Add only that skill and its authorized files and record the approved package version (or collection version if no skill version exists) in the lockfile.

# Changelog

## 2.0.0

- Packaged the Python standard-library runtime and its versioned JSON schemas in both host copies.
- Added Context Builder, Checkpoint Validator and Handoff Builder for selective context, pinned revisions and verified transfer between agents.
- Added Evidence Registry and Run Fingerprint for provenance, scoped reuse and evidence invalidation.
- Added Research Verify to run approved checks and record when fresh verification is required.
- Added Research Roadmap Manager and Task Router for work breakdown, dependencies, gate criteria and independent review.
- Added Usage Tracker and paired benchmark reports with observed provenance, explicit missing data and quality checks before cost comparisons.

## 1.1.0

- Added portable context management with occupancy bands, durable pre-compaction checkpoints, and cross-host resumption.
- Added host-specific template guidance and context activation fixtures. The upstream MIT skill is unchanged.
- Added GitHub Actions delivery from published stable releases, with opt-in targets, dry-run, provenance verification, and one reviewable update per project.
- Recorded upstream source-path and package-version metadata in lockfile schema 2, preserving the 1.0.0 update baseline.

## 1.0.0

- Added the proprietary RESEARCH-CORE Agent Skill and ten task-scoped references for scientific and engineering research.
- Added shared checkpoint and handoff conventions for Codex and Claude Code.
- Reviewed three public collections and approved only the MIT-licensed verification-before-completion skill.
- Added a pinned approval manifest, identical versioned host copies, offline distribution scripts, and conflict-safe upgrades.
- Added project instruction templates, compatibility CI, activation cases, and a paired benchmark protocol.

# Phase 0 — architecture and cloud setup

**Status** Deliverables complete, owner review pending. Initial main at d086548 contained a README only. Phase 1 has not started.

**Implemented** The private GitHub branch docs/phase-0-cloud contains setup and tests (6317dc9), architecture and roadmap (8f1a9e3) and this handover. [Draft PR #1](https://github.com/Voltrezzz/FloorCast/pull/1) tracks the current head. Use git log -1 for the exact checkpoint.

**Decisions** See DECISIONS.md. A shared schema limits what a scheduler can see. Separate clocks and one authoritative engine allow browser-independent replay. The proposed single writer simplifies ordering at the cost of per-run parallelism.

**Validation** Repeated bash scripts/setup.sh and bash scripts/check.sh on Linux with Python 3.12 and Node 24. Locked install, Ruff lint and format, TypeScript and 11 pytest plus 11 Vitest checks passed, zero skipped or failed. Both suites exercise the same cases. [GitHub Actions](https://github.com/Voltrezzz/FloorCast/actions/runs/52135164040) passed on 8f1a9e3. Devcontainer JSON parsed. Codespaces creation, published snapshot restoration, live services and benchmarks remain untested. Branch protection is unverified. No runtime build exists yet.

**Cloud** Codex install and startup instructions saved as a draft. Review and save in environment settings, then publish to reuse. Select the PR branch before merge. No deployment or paid provisioning.

**Next** Review the proposed assumptions and acceptance trace. After approval use Sol High, one primary agent, for Phase 1. Seek Astra review only if a concrete ordering or safety issue remains.

## Learning checkpoint

Trace the allowed fields in contracts/hall-call.schema.json through contracts/cases.json, tests/test_contracts.py and tests/contracts.test.ts. Follow scripts/check.sh into .github/workflows/ci.yml. Compare the first trip in IMPLEMENTATION_PLAN.md with the state transitions in ARCHITECTURE.md.

1. Why can exposing a destination before boarding distort a baseline comparison?
2. Why can a valid JSON event still be impossible in a given building?
3. How does a virtual clock make replay independent of frame rate?
4. What failure can a dependency lock prevent, and what still depends on the host?

Exercise — add a case with a missing or empty request ID, predict both validators' results, then run the check script. Explain why uniqueness still needs a run-level check.

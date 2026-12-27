# Resume FloorCast

**Phase 0 review** — private Voltrezzz/FloorCast, branch docs/phase-0-cloud, [draft PR #1](https://github.com/Voltrezzz/FloorCast/pull/1). Latest implementation 6317dc9, architecture 8f1a9e3. This checkpoint is the subsequent documentation commit. Resolve its exact hash with `git log -1 --format=%H -- docs/HANDOVER.md`. Check git status, git log -1 and PR checks before editing. Main began at d086548.

**Ready** — Python 3.12 and Node 24 setup, locked tooling, CI and conventional hall-call schema. Run bash scripts/setup.sh then bash scripts/check.sh. Python jsonschema and TypeScript Ajv consume the same fixtures. Ruff, typecheck, 11 pytest and 11 Vitest tests passed. Hosted CI passed on 8f1a9e3. See PROGRESS.md for validation scope.

**Open** — home caches failed with read-only filesystem errors. Both scripts use ignored .tools caches successfully. No known failing local checks. Codespaces lifecycle and future snapshot restore unverified. No simulator, UI, database, live API, trained model or benchmark exists. Deployment, authenticated controls and durable recovery are gated in CLOUD.md and DATA_SCHEMA.md.

**Next action** — obtain owner review of DECISIONS.md and the Phase 1 fixture in IMPLEMENTATION_PLAN.md. Stop until approved. Then give Sol High the following task on a fresh branch from the approved revision.

> Implement Phase 1 only. Read AGENTS.md, ARCHITECTURE.md, DATA_SCHEMA.md and the acceptance trace. Start with a failing deterministic test of the ten-second trip. Add SimPy to pyproject.toml and refresh uv.lock. Implement the clock, residential fixture, single-car transitions, manual input and FCFS. Keep private demand out of dispatch, validate visible calls against the contract and test ties, pause, capacity and replay. Run both scripts, review, update progress and handover and commit. Defer visualization to Phase 2.

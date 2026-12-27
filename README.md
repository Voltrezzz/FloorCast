# FloorCast

A research project for simulating elevator traffic and evaluating building-specific dispatch policies. Phase 0 delivers the engineering environment and a testable data contract. The simulator starts in Phase 1 after review.

## Resume on any device

Open the private Voltrezzz/FloorCast repository in GitHub Codespaces or select it in Codex Cloud. Until review is complete, select **docs/phase-0-cloud**. Read [the handover](docs/HANDOVER.md) and check the PR for newer work. Push authorized checkpoints before switching devices. A stopped workspace can lose unpushed changes if deleted.

Codespaces runs setup on creation. In Codex Cloud or a Linux shell with Python 3.12 including venv, Node 24 and npm, run from the checkout root

```sh
bash scripts/setup.sh
bash scripts/check.sh
```

Setup installs pinned uv inside .tools and syncs .venv and node_modules from lockfiles. No services or secrets are required. For intentional dependency updates use `.tools/bin/uv lock --cache-dir .tools/uv-cache` after editing pyproject.toml or `npm install --package-lock-only --cache .tools/npm-cache` after editing package.json. Re-run both scripts and commit matching locks.

## Project guide

- [Implementation and acceptance](docs/IMPLEMENTATION_PLAN.md) · [Roadmap](docs/ROADMAP.md) · [Product requirements](docs/FEATURES.md)
- [Architecture](docs/ARCHITECTURE.md) · [Event contracts](docs/DATA_SCHEMA.md) · [Theory](docs/THEORY.md)
- [Experiment protocol](docs/EXPERIMENTS.md) · [Cloud operations and cost](docs/CLOUD.md)
- [Decisions](docs/DECISIONS.md) · [Progress and learning](docs/PROGRESS.md) · [Agent instructions](AGENTS.md)

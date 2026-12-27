# FloorCast

A research project for simulating elevator traffic and evaluating building-specific dispatch policies. Phase 1 runs a headless, deterministic residential elevator with manual demand and first-come, first-served dispatch.

## Resume on any device

Open the private Voltrezzz/FloorCast repository in GitHub Codespaces or select it in Codex Cloud. Until review is complete, select **feat/phase-1-simulator**. Read [the handover](docs/HANDOVER.md) and check the PR for newer work. Push authorized checkpoints before switching devices. A stopped workspace can lose unpushed changes if deleted.

Codespaces runs setup on creation. In Codex Cloud or a Linux shell with Python 3.12 including venv, Node 24 and npm, run from the checkout root

```sh
bash scripts/setup.sh
bash scripts/check.sh
```

Setup installs pinned uv inside .tools and syncs .venv and node_modules from lockfiles. No services or secrets are required. For intentional dependency updates use `.tools/bin/uv lock --cache-dir .tools/uv-cache` after editing pyproject.toml or `npm install --package-lock-only --cache .tools/npm-cache` after editing package.json. Re-run both scripts and commit matching locks.

## Run the residential fixture

From the checkout root after setup, run

```sh
.venv/bin/python - <<'PYTHON'
from floorcast.simulation import Simulation

sim = Simulation()
sim.request("r1", 0, 2)
for event in sim.advance(10_000):
    print(event.time_ms, event.kind, event.car.floor, event.car.occupancy)
PYTHON
```

Expect boarding at 1000 ms, exit at 8000 ms and idle at floor 2 at 10000 ms. Floors are 0–2 and the car carries one passenger. While moving, floor is the last landing and target is the next one. See [the simulator interface](docs/ARCHITECTURE.md#phase-1-interface) and [executable scenarios](tests/test_simulation.py).

## Project guide

- [Implementation and acceptance](docs/IMPLEMENTATION_PLAN.md) · [Roadmap](docs/ROADMAP.md) · [Product requirements](docs/FEATURES.md)
- [Architecture](docs/ARCHITECTURE.md) · [Event contracts](docs/DATA_SCHEMA.md) · [Theory](docs/THEORY.md)
- [Experiment protocol](docs/EXPERIMENTS.md) · [Cloud operations and cost](docs/CLOUD.md)
- [Decisions](docs/DECISIONS.md) · [Progress and learning](docs/PROGRESS.md) · [Agent instructions](AGENTS.md)

"""Render the README table from the committed matched study."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABEL = {
    "last": "Stay at last floor",
    "lobby": "Return to lobby",
    "weekly": "Weekly average",
    "boosted": "Poisson boosting",
    "oracle": "Next-call oracle",
}


def table() -> str:
    lines = [
        "| Simulated policy | Schedule | Mean wait | p95 wait | Over 30 s | Empty floors/day |",
        "|---|---|---:|---:|---:|---:|",
    ]
    with (ROOT / "docs/studies/rush/means.csv").open() as stream:
        for r in csv.DictReader(stream):
            if r["window"] != "day":
                continue
            schedule = {"11": "Normal", "12": "Shifted"}[r["week"]]
            lines.append(
                f"| {LABEL[r['policy']]} | {schedule} | {float(r['mean_s']):.2f} s "
                f"| {float(r['p95_s']):.1f} s | {float(r['over30_pct']):.2f}% "
                f"| {float(r['empty_floors']):.1f} |"
            )
    return "\n".join(lines)


if __name__ == "__main__":
    print(table())

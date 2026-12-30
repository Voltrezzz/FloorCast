import json
from itertools import pairwise
from math import isclose

from scripts.pages_comparison import HORIZON, comparison


def test_office_recording_is_compact_and_replays_matching_cohorts():
    data = comparison()
    assert data["duration"] == data["end"] == HORIZON
    assert len(json.dumps(data, separators=(",", ":"))) < 150_000
    assert len(data["calls"]) == 51
    people = sum(row[3] for row in data["calls"])
    assert people == 70
    assert [row[0] for row in data["forecasts"]] == list(range(0, HORIZON, 300000))
    for _, rate, shares in data["forecasts"]:
        assert rate > 0 and len(shares) == 10 and isclose(sum(shares), 1)
    assert not data["baseline"]["moves"]
    assert len(data["boosted"]["moves"]) == 22
    for side in ("baseline", "boosted"):
        track = data[side]
        _, waiting, served, mean_wait, empty = track["stats"][-1]
        assert waiting == 0 and served == people and mean_wait > 0 and empty > 0
        for t, car, reason in track["moves"]:
            assert "Fleet median" in reason
            assert any(r[0] == t and r[3] == "parking" for r in track["cars"][car])
        for rows in track["cars"].values():
            assert rows[-1][3] == "idle"
            for (t, floor, load, state, target), after in pairwise(rows):
                assert t <= after[0] and 0 <= load <= 8
                if target is not None:
                    assert state in ("moving", "parking")
                    assert after[1] == target
                    assert after[0] - t == 2000 * abs(target - floor)


def test_readme_matches_the_simulated_study():
    from scripts.rush_table import ROOT, table

    assert table() in (ROOT / "README.md").read_text()

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from doctorbench import adapters, seeded  # noqa: E402
from doctorbench.scenarios import load  # noqa: E402

have_tools = all(os.path.isdir(p) for p in adapters.DEFAULT_PATHS.values())
EXTRA = os.path.join(ROOT, "scenarios_armchaos_extra.yaml")
BASE = os.path.join(ROOT, "scenarios.yaml")


def test_extra_scenarios_cover_remaining_models():
    s = load(EXTRA)
    assert {x["fault"]["name"] for x in s} == {"slow", "stutter", "spike", "squeeze"}
    assert {x["id"]: x["expect"] for x in s} == {"arm-slow": "JOINT_STATES_STALE", "arm-stutter": "JOINT_STATES_STALE",
                                                 "arm-spike": "LIMIT_VEL", "arm-squeeze": "EFFORT_SAT"}


def test_seeded_plan_is_deterministic_and_in_range():
    s = next(x for x in load(BASE) if x["id"] == "arm-nan")
    a, b = seeded.seeded_scenario(s, 3), seeded.seeded_scenario(s, 3)
    assert a == b and s["at"] <= a["at"] <= s["at"] + seeded.AT_JITTER_S
    assert seeded.seeded_scenario(s, 4)["at"] != a["at"]
    h = next(x for x in load(BASE) if x["id"] == "arm-healthy-sine")
    assert seeded.seeded_scenario(h, 0)["duration"] >= 60


def test_wilson_bounds():
    lo, hi = seeded.wilson(0, 20)
    assert lo == 0.0 and 0.1 < hi < 0.2
    assert seeded.wilson(0, 0) == (None, None)


@pytest.mark.skipif(not have_tools, reason="tool repos not found")
def test_seeded_runs_reproducible():
    s = seeded.seeded_scenario(next(x for x in load(BASE) if x["id"] == "arm-nan"), 1)
    assert seeded.run_seeded(s) == seeded.run_seeded(s)

"""The /diagnostics threshold baseline. Synthetic streams; the nav2 cases need no sibling tool repo."""
import os

import pytest

from doctorbench import adapters, baseline
from doctorbench.scenarios import validate

NAV = {"tool": "nav2_doctor", "duration": 45}


def fault(**f):
    return validate(dict(NAV, id="t", kind="fault", at=20, fault=f, expect="ANY", **{"for": 10}))


def codes(trace, lo, hi):
    return {c for r in trace if lo <= r["t"] <= hi for _, c in r["findings"]}


def test_healthy_stream_is_quiet_without_jitter_or_drops():
    d = baseline.NavBaseline()
    for i in range(901):
        t = round(i * 0.05, 6)
        for name, hz in adapters.NAV_STREAM_HZ.items():
            if i % int(round(1 / (hz * 0.05))) == 0:
                d.rates[name].seen(t)
        if t >= 2.0:
            assert d.diagnose(t) == [], t


def test_silent_and_slowed_streams_alert():
    dead = baseline.run_baseline(dict(fault(streams=["scan"]), seed=0))
    assert "FREQ_LOW_scan" in codes(dead, 20, 32) and "NO_DATA_scan" in codes(dead, 25, 30)
    assert "NO_DATA_scan" not in codes(dead, 2, 19.5)
    slow = baseline.run_baseline(dict(fault(rates={"scan": 3}), seed=0))
    assert "FREQ_LOW_scan" in codes(slow, 20, 32) and "NO_DATA_scan" not in codes(slow, 20, 32)


def test_joint_limits_alert_but_nan_does_not():
    st = baseline.ARM_CORE.State()
    st.limits = dict(adapters.ARM_LIMITS)
    baseline.ARM_CORE.feed_joints(st, 0.1, ["j0", "j1"], [7.0, float("nan")], [0.0, 10.0], [100.0, 0.0])
    got = {a.code for a in baseline.ARM_CORE.evaluate(st, 0.5, None)}
    assert got == {"POSITION_LIMIT", "VELOCITY_LIMIT", "EFFORT_LIMIT"}
    baseline.ARM_CORE.feed_joints(st, 0.6, ["j0"], [float("nan")], [0.0], [0.0])
    assert baseline.ARM_CORE.evaluate(st, 0.9, None) == []


@pytest.mark.skipif(not all(os.path.isdir(p) for p in adapters.DEFAULT_PATHS.values()), reason="tool repos not found")
def test_compare_runs_doctor_and_baseline_on_both_tools():
    rows = baseline.compare([dict(fault(streams=["scan"]), id="nav"),
                             validate({"id": "arm", "tool": "armdoc", "kind": "fault", "at": 10, "for": 8, "duration": 30,
                                       "fault": {"name": "freeze"}, "expect": "ANY"})], n_seeds=2)
    assert [(r["doctor"], r["baseline"]) for r in rows] == [(2, 2), (2, 2)]
    text = baseline.markdown(rows)
    assert "synthetic" in text and "| Fault runs detected | 4/4" in text

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from doctorbench.score import score_scenario, summarize, markdown  # noqa: E402

FAULT = {"id": "f", "tool": "t", "kind": "fault", "at": 10, "for": 5, "expect": "X"}
HEALTHY = {"id": "h", "tool": "t", "kind": "healthy", "expect": "none"}


def tr(*items):
    """items: (t, [(level, code), ...])"""
    return [{"t": t, "findings": [list(f) for f in fs]} for t, fs in items]


def test_hit_and_ttd():
    r = score_scenario(FAULT, tr((9.5, []), (11.5, [("ERROR", "X")]), (12.0, [("ERROR", "X")])))
    assert r["hit"] and r["ttd"] == 1.5


def test_hit_counts_any_level():
    assert score_scenario(FAULT, tr((12, [("OK", "X")])))["hit"]


def test_miss_before_window_does_not_count():
    r = score_scenario(FAULT, tr((5.0, [("ERROR", "X")]), (12.0, [])))
    assert not r["hit"] and r["ttd"] is None
    assert r["prefault_alarms"] == ["X"]


def test_linger_boundary_inclusive_and_after_is_miss():
    assert score_scenario(FAULT, tr((17.0, [("WARN", "X")])))["hit"]      # at + for + 2.0
    assert not score_scenario(FAULT, tr((17.5, [("WARN", "X")])))["hit"]


def test_extra_codes_do_not_change_result():
    r = score_scenario(FAULT, tr((11, [("ERROR", "Y")])))
    assert not r["hit"] and r["extra_codes"] == ["Y"]


def test_prefault_ignores_first_two_seconds_and_non_alarms():
    r = score_scenario(FAULT, tr((1.0, [("ERROR", "A")]), (3.0, [("OK", "HEALTHY")]), (4.0, [("WARN", "B")])))
    assert r["prefault_alarms"] == ["B"]


def test_healthy_false_positive_rules():
    assert not score_scenario(HEALTHY, tr((1.0, [("ERROR", "A")]), (5.0, [("OK", "HEALTHY")])))["false_positive"]
    r = score_scenario(HEALTHY, tr((5.0, [("WARN", "A")])))
    assert r["false_positive"] and r["alarm_codes"] == {"A": 5.0}


def test_summary_and_markdown():
    res = [score_scenario(FAULT, tr((11, [("ERROR", "X")]))),
           score_scenario(dict(FAULT, id="f2"), tr((11, []))),
           score_scenario(HEALTHY, tr((5, []))),
           score_scenario(dict(HEALTHY, id="h2"), tr((5, [("ERROR", "Z")])))]
    s = summarize(res)["t"]
    assert s["hits"] == 1 and s["fault_scenarios"] == 2 and s["detection_rate"] == 0.5
    assert s["ttd_median_s"] == 1.0
    assert s["healthy_false_positives"] == 1 and s["false_positive_rate"] == 0.5
    md = markdown(res, summarize(res))
    assert "MISS" in md and "FALSE POSITIVE" in md and "50%" in md


def test_no_faults_gives_none_not_crash():
    s = summarize([score_scenario(HEALTHY, tr((5, [])))])["t"]
    assert s["detection_rate"] is None and s["ttd_median_s"] is None

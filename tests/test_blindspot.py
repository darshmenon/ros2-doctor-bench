import glob
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from doctorbench import adapters, blindspot  # noqa: E402
from doctorbench.scenarios import load  # noqa: E402

have_tools = all(os.path.isdir(p) for p in adapters.DEFAULT_PATHS.values())
FILES = sorted(glob.glob(os.path.join(ROOT, "scenarios*.yaml")))


def test_every_fault_has_unique_fault_id():
    faults = [s for f in FILES for s in load(f) if s["kind"] == "fault"]
    ids = [s["fault_id"] for s in faults]
    assert len(ids) == len(set(ids)) and all("." in i for i in ids)


def test_cross_flag_ignores_pre_existing_alarms():
    s2 = {"at": 10.0, "for": 5.0}
    tr = [{"t": 5.0, "findings": [["WARN", "A"]]}, {"t": 11.0, "findings": [["WARN", "A"], ["ERROR", "B"]]},
          {"t": 12.0, "findings": [["OK", "C"]]}]
    r = blindspot._cross_flag(s2, tr)
    assert r == {"hit": True, "ttd": 1.0, "codes": ["B"]}
    assert not blindspot._cross_flag(s2, tr[:1])["hit"]


def _res(blind):
    cell = {"doctor": "armdoc", "own_domain": False, "runs": 2, "hits": 0 if blind else 2, "rate": 0.0,
            "ci": [0, 1], "ttd_median_s": None, "detected": not blind, "codes": []}
    row = {"fault_id": "x.y", "scenario": "s", "domain": "nav2_doctor", "expect": "E", "cells": {"armdoc": cell}, "blind": blind}
    return {"label": blindspot.LABEL, "seeds": 2, "doctors": ["armdoc"], "rows": [row],
            "blind_spots": ["x.y"] if blind else [], "per_doctor": {"armdoc": {
                "faults": 1, "faults_detected": 0, "fault_rate": 0.0, "fault_ci": [0, 0.8], "runs": 2, "run_hits": 0,
                "run_rate": 0.0, "run_ci": [0, 0.8], "own_domain_faults": 0, "own_domain_detected": 0,
                "cross_domain_faults": 1, "cross_domain_detected": 0}}}


def test_envelope_and_markdown_carry_label_and_blind_spot():
    env = blindspot.envelope(_res(True))
    assert env["schema_version"] == 1 and env["status"] == "warn" and env["exit_code"] == 0
    assert env["findings"][0]["code"] == "BLIND_SPOT" and blindspot.LABEL in env["findings"][0]["message"]
    md = blindspot.markdown(_res(True))
    assert "**NOBODY**" in md and md.count(blindspot.LABEL) >= 2
    assert blindspot.envelope(_res(False))["status"] == "ok"


@pytest.mark.skipif(not have_tools, reason="tool repos not found")
def test_one_fault_two_seeds_runs():
    s = next(x for x in load(os.path.join(ROOT, "scenarios.yaml")) if x["id"] == "arm-nan")
    res = blindspot.build([s], 2)
    c = res["rows"][0]["cells"]
    assert c["armdoc"]["hits"] == 2 and c["nav2_doctor"]["runs"] == 2 and not c["nav2_doctor"]["own_domain"]

import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from doctorbench import adapters  # noqa: E402
from doctorbench.scenarios import load, validate  # noqa: E402
from doctorbench.cli import main  # noqa: E402

SC = os.path.join(ROOT, "scenarios.yaml")
have_tools = all(os.path.isdir(p) for p in adapters.DEFAULT_PATHS.values())


def test_shipped_scenarios_shape():
    sc = load(SC)
    for tool in ("nav2_doctor", "armdoc"):
        mine = [s for s in sc if s["tool"] == tool]
        assert 3 <= len([s for s in mine if s["kind"] == "fault"]) <= 5
        assert len([s for s in mine if s["kind"] == "healthy"]) >= 1


@pytest.mark.parametrize("bad", [
    {"id": "a", "kind": "fault", "duration": 10, "expect": "none", "at": 1, "for": 2, "fault": {}},
    {"id": "a", "kind": "fault", "duration": 10, "expect": "X", "at": 8, "for": 5, "fault": {}},
    {"id": "a", "kind": "healthy", "duration": 10, "expect": "X"},
    {"id": "a", "kind": "weird", "duration": 10, "expect": "X"},
    {"id": "a", "kind": "fault", "duration": 10, "expect": "X"},
])
def test_validation_rejects(bad):
    with pytest.raises(ValueError):
        validate(dict(bad, tool="armdoc"))


def test_duplicate_ids_rejected(tmp_path):
    p = tmp_path / "s.yaml"
    p.write_text("armdoc:\n  - {id: a, kind: healthy, duration: 5, expect: none}\n"
                 "  - {id: a, kind: healthy, duration: 5, expect: none}\n")
    with pytest.raises(ValueError):
        load(str(p))


def test_unknown_tool_rejected(tmp_path):
    p = tmp_path / "s.yaml"
    p.write_text("foo:\n  - {id: a, kind: healthy, duration: 5, expect: none}\n")
    with pytest.raises(ValueError):
        load(str(p))


@pytest.mark.skipif(not have_tools, reason="tool repos not found")
def test_healthy_runs_are_quiet_and_fault_runs_report():
    sc = {s["id"]: s for s in load(SC)}
    for sid in ("nav2-healthy-driving", "arm-healthy-sine"):
        tr = adapters.run_scenario(sc[sid])
        late = [f for rep in tr if rep["t"] >= 2.0 for f in rep["findings"] if f[0] in ("WARN", "ERROR")]
        assert late == [], (sid, late[:3])
    tr = adapters.run_scenario(sc["nav2-scan-dead"])
    assert any(c == "SCAN_STALE" for rep in tr for _, c in rep["findings"])
    assert tr[-1]["t"] == sc["nav2-scan-dead"]["duration"]


@pytest.mark.skipif(not have_tools, reason="tool repos not found")
def test_negative_control_no_fault_no_detection():
    """Same stream and expected code, but the fault never happens: must not be a hit."""
    from doctorbench.score import score_scenario
    s = dict(next(x for x in load(SC) if x["id"] == "nav2-scan-dead"))
    s["fault"] = {"streams": []}          # silence nothing
    r = score_scenario(s, adapters.run_scenario(s))
    assert not r["hit"]


@pytest.mark.skipif(not have_tools, reason="tool repos not found")
def test_cli_run_is_deterministic(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    main(["run", "--out", str(a)])
    main(["run", "--out", str(b)])
    ja, jb = json.load(open(a)), json.load(open(b))
    assert ja["results"] == jb["results"] and ja["traces"] == jb["traces"]
    assert set(ja["summary"]) == {"armdoc", "nav2_doctor", "overall"}


def test_missing_tool_folder_gives_a_clear_message(tmp_path):
    import pytest
    with pytest.raises(SystemExit) as e:
        adapters._import_from(str(tmp_path / "nope"))
    assert "tool folder not found" in str(e.value)


def test_validate_rejects_nonpositive_or_non_numeric_times():
    import pytest
    from doctorbench.scenarios import validate
    base = {"id": "x", "kind": "fault", "duration": 30, "expect": "CODE", "at": 5, "for": 5, "fault": {}}
    validate(dict(base))
    for bad in ({"for": 0}, {"for": -1}, {"at": -2}, {"at": "5"}, {"duration": 0}, {"duration": -3}, {"duration": None}):
        with pytest.raises(ValueError):
            validate(dict(base, **bad))


def test_load_rejects_empty_or_malformed_yaml(tmp_path):
    import pytest
    from doctorbench.scenarios import load
    for text in ("", "- a\n- b\n", "armdoc: 5\n", "armdoc:\n  - 3\n"):
        p = tmp_path / "s.yaml"
        p.write_text(text)
        with pytest.raises(ValueError):
            load(str(p))


def test_all_shipped_scenario_files_load_with_unique_ids():
    import glob
    from doctorbench.scenarios import load
    ids = []
    for f in sorted(glob.glob(os.path.join(ROOT, "scenarios*.yaml"))):
        ids += [s["id"] for s in load(f)]
    assert ids and len(set(ids)) == len(ids)


def test_pass_rules_are_deterministic_and_cover_every_scenario():
    from doctorbench.cli import pass_rules_text
    sc = load(SC)
    t1, t2 = pass_rules_text(sc), pass_rules_text(list(reversed(sc)))
    assert t1 == t2
    assert all(s["id"] in t1 for s in sc)
    assert "expect none" in t1 and "TF_FREEZE" in t1


def test_lock_then_edit_then_verify_fails(tmp_path, capsys):
    from doctorbench import cli
    try:
        cli._ledger()
    except SystemExit:
        pytest.skip("run_hygiene not available")
    rules = str(tmp_path / "rules.md")
    main(["lock", "--scenarios", SC, "--rules", rules])
    with pytest.raises(SystemExit) as ok:
        main(["verify", "--rules", rules])
    assert ok.value.code == 0
    with open(rules, "a") as f:
        f.write("- loosened\n")
    with pytest.raises(SystemExit) as bad:
        main(["verify", "--rules", rules])
    assert bad.value.code == 1


@pytest.mark.skipif(not have_tools, reason="tool repos not checked out next to this one")
def test_degraded_rate_fault_slows_a_stream_without_silencing_it():
    s = validate({"id": "t", "kind": "fault", "tool": "nav2_doctor", "at": 20, "for": 10, "duration": 40,
                  "fault": {"rates": {"scan": 3}}, "expect": "MIN_RATE"})
    trace = adapters.run_nav2(s)
    window = [r for r in trace if 25 <= r["t"] <= 29]
    codes = {c for r in window for _, c in r["findings"]}
    assert "SCAN_STALE" not in codes          # 3 Hz is slow but never silent for 2 s

import argparse
import json
import os
import subprocess
import sys

from . import __version__
from .adapters import DEFAULT_PATHS, run_scenario
from .scenarios import load
from .score import markdown, score_scenario, summarize
from . import baseline, blindspot, seeded

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _git(path, *args):
    try:
        return subprocess.run(["git", "-C", path, *args], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


def tool_meta(paths):
    meta = {}
    for name, p in paths.items():
        meta[name] = {"path": p, "commit": _git(p, "rev-parse", "--short", "HEAD") or None,
                      "uncommitted_files": len(_git(p, "status", "--porcelain").splitlines())}
    return meta


def cmd_run(a):
    paths = {"nav2_doctor": a.nav2_doctor, "armdoc": a.armdoc, "armchaos": a.armchaos}
    scenarios = load(a.scenarios)
    results, traces = [], {}
    for s in scenarios:
        trace = run_scenario(s, paths)
        traces[s["id"]] = trace
        results.append(score_scenario(s, trace))
    doc = {"bench_version": __version__, "tools": tool_meta(paths), "results": results,
           "summary": summarize(results), "traces": traces}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(doc, f, indent=1)
    print(markdown(results, doc["summary"]))
    if a.md:
        with open(a.md, "w") as f:
            f.write(markdown(results, doc["summary"]))


def cmd_report(a):
    with open(a.json) as f:
        doc = json.load(f)
    text = markdown(doc["results"], doc["summary"])
    print(text)
    if a.md:
        with open(a.md, "w") as f:
            f.write(text)


def cmd_seeded(a):
    paths = {"nav2_doctor": a.nav2_doctor, "armdoc": a.armdoc, "armchaos": a.armchaos}
    scenarios = [s for f in a.scenarios for s in load(f)]
    if len({s["id"] for s in scenarios}) != len(scenarios):
        raise ValueError("duplicate scenario ids across files")
    runs = seeded.run_all(scenarios, a.seeds, paths)
    rows, pooled = seeded.aggregate(runs)
    doc = {"bench_version": __version__, "mode": "seeded", "seeds": a.seeds, "scenario_files": a.scenarios,
           "tools": tool_meta(paths), "pooled": pooled, "scenarios": rows, "runs": runs}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(doc, f, indent=1)
    text = seeded.markdown(rows, pooled, a.seeds)
    print(text)
    if a.md:
        with open(a.md, "w") as f:
            f.write(text)


def cmd_blindspot(a):
    paths = {"nav2_doctor": a.nav2_doctor, "armdoc": a.armdoc, "armchaos": a.armchaos}
    scenarios = [s for f in a.scenarios for s in load(f)]
    if len({s["id"] for s in scenarios}) != len(scenarios):
        raise ValueError("duplicate scenario ids across files")
    res = blindspot.build(scenarios, a.seeds, paths)
    text = blindspot.markdown(res)
    print(text)
    if a.md:
        with open(a.md, "w") as f:
            f.write(text)
    if a.json:
        blindspot.write(a.json, blindspot.envelope(res, tool_meta(paths)))


def cmd_baseline(a):
    paths = {"nav2_doctor": a.nav2_doctor, "armdoc": a.armdoc, "armchaos": a.armchaos}
    scenarios = [s for f in a.scenarios for s in load(f)]
    if len({s["id"] for s in scenarios}) != len(scenarios):
        raise ValueError("duplicate scenario ids across files")
    text = baseline.markdown(baseline.compare(scenarios, a.seeds, paths))
    print(text)
    if a.md:
        with open(a.md, "w") as f:
            f.write(text)


def pass_rules_text(scenarios, seeds=20):
    """The pass criteria as text, written before a run: one line per scenario, sorted by id, so the same
    scenario files always give the same bytes (and the same hash)."""
    lines = ["# Pass rules (written before the run)", "",
             f"Seeded run: {seeds} seeds per scenario. A fault scenario passes a seed when the expected code is reported "
             "while the fault is active; a healthy control passes a seed when no ERROR is reported.", ""]
    for s in sorted(scenarios, key=lambda x: x["id"]):
        if s["kind"] == "fault":
            lines.append(f"- {s['id']} ({s['tool']}): expect {s['expect']} within the fault window "
                         f"[{s['at']}, {s['at'] + s['for']}) s of {s['duration']} s")
        else:
            lines.append(f"- {s['id']} ({s['tool']}): healthy control, expect none over {s['duration']} s")
    return "\n".join(lines) + "\n"


def _ledger():
    try:
        from run_hygiene import ledger
    except ImportError:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "run_hygiene"))
        try:
            from run_hygiene import ledger
        except ImportError:
            raise SystemExit("run_hygiene is needed for lock/verify: pip install run-hygiene or put it next to this repo")
    return ledger


def cmd_lock(a):
    scenarios = [s for f in a.scenarios for s in load(f)]
    with open(a.rules, "w") as f:
        f.write(pass_rules_text(scenarios, a.seeds))
    e = _ledger().lock(a.rules)
    print(f"locked {a.rules} sha256 {e['sha256'][:12]}; run `doctorbench verify` after the run")


def cmd_verify(a):
    ok, msgs = _ledger().verify(a.rules, result_files=a.results)
    for m in msgs:
        print(m)
    print("OK: pass rules unchanged since the lock" if ok else "FAILED")
    raise SystemExit(0 if ok else 1)


def main(argv=None):
    p = argparse.ArgumentParser(prog="doctorbench")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--scenarios", default=os.path.join(HERE, "scenarios.yaml"))
    r.add_argument("--out", default=os.path.join(HERE, "results", "bench.json"))
    r.add_argument("--md")
    r.add_argument("--nav2-doctor", default=DEFAULT_PATHS["nav2_doctor"])
    r.add_argument("--armdoc", default=DEFAULT_PATHS["armdoc"])
    r.add_argument("--armchaos", default=DEFAULT_PATHS["armchaos"])
    r.set_defaults(fn=cmd_run)
    z = sub.add_parser("seeded", help="N seeds per scenario with random start, jitter, drops, sensor noise")
    z.add_argument("--scenarios", nargs="+", default=[os.path.join(HERE, "scenarios.yaml"),
                                                       os.path.join(HERE, "scenarios_armchaos_extra.yaml")])
    z.add_argument("--seeds", type=int, default=20)
    z.add_argument("--out", default=os.path.join(HERE, "results", "seeded.json"))
    z.add_argument("--md")
    z.add_argument("--nav2-doctor", default=DEFAULT_PATHS["nav2_doctor"])
    z.add_argument("--armdoc", default=DEFAULT_PATHS["armdoc"])
    z.add_argument("--armchaos", default=DEFAULT_PATHS["armchaos"])
    z.set_defaults(fn=cmd_seeded)
    b = sub.add_parser("blindspot", help="every doctor on every fault scenario: detection matrix and blind spots")
    b.add_argument("--scenarios", nargs="+", default=[os.path.join(HERE, "scenarios.yaml"),
                                                       os.path.join(HERE, "scenarios_armchaos_extra.yaml")])
    b.add_argument("--seeds", type=int, default=20)
    b.add_argument("--md", help="write the markdown matrix here")
    b.add_argument("--json", help="write the shared JSON envelope here")
    b.add_argument("--nav2-doctor", default=DEFAULT_PATHS["nav2_doctor"])
    b.add_argument("--armdoc", default=DEFAULT_PATHS["armdoc"])
    b.add_argument("--armchaos", default=DEFAULT_PATHS["armchaos"])
    b.set_defaults(fn=cmd_blindspot)
    default_sc = [os.path.join(HERE, "scenarios.yaml"), os.path.join(HERE, "scenarios_armchaos_extra.yaml")]
    c = sub.add_parser("baseline", help="doctors against plain /diagnostics threshold alerts (synthetic scenarios)")
    c.add_argument("--scenarios", nargs="+", default=default_sc)
    c.add_argument("--seeds", type=int, default=20)
    c.add_argument("--md", help="write the markdown comparison here")
    c.add_argument("--nav2-doctor", default=DEFAULT_PATHS["nav2_doctor"])
    c.add_argument("--armdoc", default=DEFAULT_PATHS["armdoc"])
    c.add_argument("--armchaos", default=DEFAULT_PATHS["armchaos"])
    c.set_defaults(fn=cmd_baseline)
    k = sub.add_parser("lock", help="write the pass criteria for every scenario and lock them (needs run_hygiene) before running")
    k.add_argument("--scenarios", nargs="+", default=default_sc)
    k.add_argument("--seeds", type=int, default=20)
    k.add_argument("--rules", default=os.path.join(HERE, "results", "pass_rules.md"))
    k.set_defaults(fn=cmd_lock)
    v = sub.add_parser("verify", help="check the locked pass criteria were not edited, and were locked before the results")
    v.add_argument("--rules", default=os.path.join(HERE, "results", "pass_rules.md"))
    v.add_argument("results", nargs="*", help="result files whose mtime must be later than the lock")
    v.set_defaults(fn=cmd_verify)
    q = sub.add_parser("report")
    q.add_argument("json")
    q.add_argument("--md")
    q.set_defaults(fn=cmd_report)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()

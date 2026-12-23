"""Detector blind-spot map: every available doctor on every fault scenario, offline, seeded.

Label carried on every result: synthetic scenarios, author-written (see README "Limits").
Doctors are those the bench already runs offline: nav2_doctor and armdoc. slam_doctor and percept_doctor have no
offline adapter here, so they are not in the matrix.

Rules (declared before the first run):
- Per (fault scenario, doctor, seed) one run, using the seeded harness (seeded.py) unchanged.
- The doctor of the scenario's own domain is scored with the bench hit rule (expected code in the window).
- The other doctor gets a fault-free stream of its own domain on the same timeline (the fault has no stream it
  can see) and counts as "flagging" if it raises any WARN/ERROR code in [at, at+for+2] that it was not already
  raising in [2, at). It is therefore a cross-domain flag, not a match on the expected code.
- A cell is "yes" if it flags on at least half of the seeds. A fault is a blind spot if no doctor says yes.
"""
import json
import os
import statistics

from . import __version__
from .score import ALARM_LEVELS, EVAL_START_S, LINGER_S, score_scenario
from .seeded import run_seeded, seeded_scenario, wilson

LABEL = "synthetic scenarios, author-written"
DOCTORS = ("nav2_doctor", "armdoc")
YES_FRACTION = 0.5


def _cross_flag(s2, trace):
    at, hi = s2["at"], s2["at"] + s2["for"] + LINGER_S
    pre, win = set(), {}
    for rep in trace:
        t = rep["t"]
        codes = {c for lv, c in rep["findings"] if lv in ALARM_LEVELS}
        if EVAL_START_S <= t < at:
            pre |= codes
        elif at <= t <= hi:
            for c in codes:
                win.setdefault(c, t)
    new = {c: t for c, t in win.items() if c not in pre}
    first = min(new.values()) if new else None
    return {"hit": bool(new), "ttd": None if first is None else round(first - at, 3), "codes": sorted(new)}


def run_cell(s, doctor, n_seeds, paths=None):
    """Runs for one fault scenario x doctor. Returns the cell dict."""
    own = s["tool"] == doctor
    hits, ttds, codes = 0, [], set()
    for seed in range(n_seeds):
        s2 = seeded_scenario(s, seed)
        if own:
            r = score_scenario(s2, run_seeded(s2, paths))
            r["codes"] = [s["expect"]] if r["hit"] else []
        else:
            sh = dict(s2, kind="healthy", tool=doctor, expect="none")
            r = _cross_flag(s2, run_seeded(sh, paths))
        hits += r["hit"]
        codes.update(r["codes"])
        if r["hit"]:
            ttds.append(r["ttd"])
    lo, hi = wilson(hits, n_seeds)
    return {"doctor": doctor, "own_domain": own, "runs": n_seeds, "hits": hits, "rate": hits / n_seeds,
            "ci": [lo, hi], "ttd_median_s": statistics.median(ttds) if ttds else None,
            "detected": hits >= YES_FRACTION * n_seeds, "codes": sorted(codes)}


def build(scenarios, n_seeds=20, paths=None, doctors=DOCTORS):
    faults = [s for s in scenarios if s["kind"] == "fault"]
    for s in faults:
        if not s.get("fault_id"):
            raise ValueError(f"scenario {s['id']!r}: no fault_id")
    ids = [s["fault_id"] for s in faults]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate fault_id")
    rows = []
    for s in faults:
        cells = {d: run_cell(s, d, n_seeds, paths) for d in doctors}
        rows.append({"fault_id": s["fault_id"], "scenario": s["id"], "domain": s["tool"], "expect": s["expect"],
                     "cells": cells, "blind": not any(c["detected"] for c in cells.values())})
    per = {}
    for d in doctors:
        cs = [r["cells"][d] for r in rows]
        k, n = sum(c["hits"] for c in cs), sum(c["runs"] for c in cs)
        fk = sum(c["detected"] for c in cs)
        own = [c for c in cs if c["own_domain"]]
        cross = [c for c in cs if not c["own_domain"]]
        per[d] = {"faults": len(cs), "faults_detected": fk, "fault_rate": fk / len(cs),
                  "fault_ci": list(wilson(fk, len(cs))), "runs": n, "run_hits": k,
                  "run_rate": k / n if n else None, "run_ci": list(wilson(k, n)),
                  "own_domain_faults": len(own), "own_domain_detected": sum(c["detected"] for c in own),
                  "cross_domain_faults": len(cross), "cross_domain_detected": sum(c["detected"] for c in cross)}
    return {"label": LABEL, "seeds": n_seeds, "doctors": list(doctors), "rows": rows,
            "blind_spots": [r["fault_id"] for r in rows if r["blind"]], "per_doctor": per}


def _p(x):
    return "n/a" if x is None else f"{100 * x:.0f}%"


def markdown(res):
    n = res["seeds"]
    D = res["doctors"]
    L = [f"# Detector blind-spot map ({res['label']})", "",
         f"> **{res['label']}.** Every scenario and expected code was written by the tools' author, all inputs are "
         f"simulated, {n} seeds per cell. This is a map of this bench's coverage, not of real robots, and not a ranking.",
         "", "Cell = seeds flagged / seeds (median time-to-detect, simulated s). `own` = the doctor's own domain "
         "(expected code must appear); `cross` = fault-free stream of its domain, any new WARN/ERROR in the fault window "
         "counts. A cell is YES at half the seeds or more.", "",
         "| Fault | Domain | Expected | " + " | ".join(D) + " | Any doctor |", "|---|---|---|" + "---|" * len(D) + "---|"]
    for r in res["rows"]:
        cs = []
        for d in D:
            c = r["cells"][d]
            t = "-" if c["ttd_median_s"] is None else f"{c['ttd_median_s']:.1f}s"
            cs.append(f"{'YES' if c['detected'] else 'no'} {c['hits']}/{c['runs']} ({t}, {'own' if c['own_domain'] else 'cross'})")
        L.append(f"| {r['fault_id']} | {r['domain']} | {r['expect']} | " + " | ".join(cs) +
                 f" | {'**NOBODY**' if r['blind'] else 'yes'} |")
    L += ["", f"**Faults no doctor flags:** {', '.join(res['blind_spots']) or 'none'} "
              f"({len(res['blind_spots'])} of {len(res['rows'])}).", "",
          f"## Per-doctor detection rate ({res['label']})", "",
          "| Doctor | Faults flagged (fault level) | Wilson 95% CI | Runs flagged (pooled) | Wilson 95% CI | Own domain | Cross domain |",
          "|---|---|---|---|---|---|---|"]
    for d in D:
        p = res["per_doctor"][d]
        L.append(f"| {d} | {p['faults_detected']}/{p['faults']} ({_p(p['fault_rate'])}) | "
                 f"{_p(p['fault_ci'][0])} to {_p(p['fault_ci'][1])} | {p['run_hits']}/{p['runs']} ({_p(p['run_rate'])}) | "
                 f"{_p(p['run_ci'][0])} to {_p(p['run_ci'][1])} | {p['own_domain_detected']}/{p['own_domain_faults']} | "
                 f"{p['cross_domain_detected']}/{p['cross_domain_faults']} |")
    L += ["", "Pooled run intervals treat runs as independent; they are not (same scenarios, same tool code), so they are "
              "optimistic. The fault-level interval has n = number of faults and is wide. Doctors not run: slam_doctor, "
              "percept_doctor (no offline adapter in this bench).", ""]
    return "\n".join(L)


def envelope(res, tools=None):
    findings = []
    for fid in res["blind_spots"]:
        findings.append({"code": "BLIND_SPOT", "severity": "warn",
                         "message": f"no doctor flags {fid} ({res['label']})", "evidence": {"fault_id": fid}})
    for r in res["rows"]:
        for d, c in r["cells"].items():
            if c["detected"] and not c["own_domain"]:
                findings.append({"code": "CROSS_DOMAIN_FLAG", "severity": "info",
                                 "message": f"{d} flags {r['fault_id']} outside its domain ({res['label']})",
                                 "evidence": {"fault_id": r["fault_id"], "doctor": d, "hits": c["hits"], "runs": c["runs"]}})
    status = "warn" if any(f["severity"] == "warn" for f in findings) else "ok"
    return {"schema_version": 1, "tool": "doctorbench-blindspot", "version": __version__, "status": status,
            "exit_code": 0, "findings": findings, "label": res["label"], "seeds": res["seeds"],
            "doctors": res["doctors"], "blind_spots": res["blind_spots"], "per_doctor": res["per_doctor"],
            "matrix": res["rows"], "tools": tools or {}}


def write(path, doc):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as f:
        json.dump(doc, f, indent=1)

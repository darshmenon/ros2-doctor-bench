"""Seeded variant mode. Rules are declared in README.md (addendum) and must stay in step with this file.

Per (scenario, seed): random fault start, random per-message arrival jitter, random message drops, small sensor noise.
Healthy controls run at least HEALTHY_MIN_S simulated seconds. Scoring reuses score.score_scenario unchanged."""
import heapq
import math
import random
import statistics

from .adapters import (ARM_CONTROLLERS, ARM_HZ, ARM_LIMITS, NAV_SERVERS, NAV_SPEED, NAV_STREAM_HZ, _import_from,
                       DEFAULT_PATHS, _arm_sample)
from .scenarios import REPORT_DT
from .score import score_scenario

AT_JITTER_S = 5.0        # fault start = declared `at` + U(0, 5) s
DURATION_PAD_S = 5.0     # fault scenarios run 5 s longer than declared
HEALTHY_MIN_S = 60.0     # healthy controls run max(declared, 60) s
DROP_P = 0.02            # each message independently lost
JITTER_FRAC_ARM = 0.2    # arrival delay U(0, 0.2 * period)
JITTER_FRAC_NAV = 0.5    # arrival delay U(0, 0.5 * period), delivered at the next 0.05 s tick
SIG_POS_ARM, SIG_VEL_ARM, SIG_EFF_ARM = 0.0005, 0.01, 0.1   # rad, rad/s, N*m
SIG_ODOM_NAV, SIG_CMD_NAV = 0.002, 0.005                    # m, m/s


def seeded_scenario(s, seed):
    """Copy of the scenario with its seeded start time / duration; raises nothing, uses its own rng."""
    rng = random.Random(f"{s['id']}:{seed}:plan")
    s2 = dict(s, seed=seed)
    if s["kind"] == "fault":
        s2["at"] = round(s["at"] + rng.uniform(0.0, AT_JITTER_S), 2)
        s2["duration"] = s["duration"] + DURATION_PAD_S
    else:
        s2["duration"] = max(s["duration"], HEALTHY_MIN_S)
    return s2


def run_nav2_seeded(s, path=None, doctor=None):
    """`doctor` is any object with Doctor's feed methods; nav2_doctor's own is used when it is None."""
    if doctor is None:
        _import_from(path or DEFAULT_PATHS["nav2_doctor"])
        from nav2_doctor.doctor import Doctor
        doctor = Doctor()
    rng = random.Random(f"{s['id']}:{s['seed']}:stream")
    d = doctor
    for n in NAV_SERVERS:
        d.lifecycle[n] = "active"
    silent = set(s.get("fault", {}).get("streams", []))
    slowed = s.get("fault", {}).get("rates", {})     # stream -> Hz while the fault is active, as in adapters.run_nav2
    at, end = s.get("at"), (s.get("at", 0) + s.get("for", 0))
    dt = 0.05
    steps = int(round(s["duration"] / dt))
    q, seq, next_report, trace, x = [], 0, 0.0, [], 0.0
    d.set_goal_active(True, 0.0)

    def deliver(name, t, xv, cv):
        if name == "clock":
            d.sim_clock(t)
        elif name == "tf":
            d.tf("map", "odom", t)
            d.tf("odom", "base_link", t)
        elif name == "odom":
            d.pose(xv, 0.0, t)
        elif name in ("scan", "local_costmap"):
            d.seen(name, t)
        elif name == "cmd_vel":
            d.cmd(cv, 0.0, t)
        elif name == "cmd_vel_nav":
            d.cmd_nav(t)

    for i in range(steps + 1):
        t = round(i * dt, 6)
        x += NAV_SPEED * dt
        faulted = at is not None and at <= t < end
        for name, hz in NAV_STREAM_HZ.items():
            if faulted and name in slowed:
                hz = slowed[name]
            if i % int(round(1 / (hz * dt))) != 0 or (faulted and name in silent):
                continue
            if rng.random() < DROP_P:
                continue
            arr = t + rng.uniform(0.0, JITTER_FRAC_NAV / hz)
            seq += 1
            heapq.heappush(q, (arr, seq, name, x + rng.gauss(0, SIG_ODOM_NAV), NAV_SPEED + rng.gauss(0, SIG_CMD_NAV)))
        while q and q[0][0] <= t + 1e-9:
            _, _, name, xv, cv = heapq.heappop(q)
            deliver(name, t, xv, cv)
        if t + 1e-9 >= next_report:
            trace.append({"t": round(t, 3), "findings": [[f.level, f.code] for f in d.diagnose(t)]})
            next_report += REPORT_DT
    return trace


def run_arm_seeded(s, paths=None, core=None):
    """`core` provides State, Config, evaluate and feed_joints; armdoc.core is used when it is None."""
    paths = paths or {}
    if core is None:
        _import_from(paths.get("armdoc", DEFAULT_PATHS["armdoc"]))
        import armdoc.core as core
    _import_from(paths.get("armchaos", DEFAULT_PATHS["armchaos"]))
    Config, State, evaluate, feed_joints = core.Config, core.State, core.evaluate, core.feed_joints
    from armchaos.faults import Sample, make_fault
    from dataclasses import replace
    rng = random.Random(f"{s['id']}:{s['seed']}:stream")
    st = State(t0=0.0)
    st.limits = dict(ARM_LIMITS)
    st.controllers = list(ARM_CONTROLLERS)
    cfg = Config()
    fault = None
    if s["kind"] == "fault":
        params = dict(s["fault"].get("params", {}))
        if s["fault"]["name"] == "noise":
            params["seed"] = s["seed"]
        fault = make_fault(s["fault"]["name"], **params)
    at, end = s.get("at"), s.get("at", 0) + s.get("for", 0)
    dt = 1.0 / ARM_HZ
    steps = int(round(s["duration"] * ARM_HZ))
    q, seq, next_report, trace = [], 0, 0.0, []
    for i in range(steps + 1):
        t = round(i * dt, 6)
        base = _arm_sample(t, Sample)
        base = replace(base, pos=[p + rng.gauss(0, SIG_POS_ARM) for p in base.pos],
                       vel=[v + rng.gauss(0, SIG_VEL_ARM) for v in base.vel],
                       eff=[e + rng.gauss(0, SIG_EFF_ARM) for e in base.eff])
        if rng.random() < DROP_P:
            out = []
        elif fault is not None and at <= t < end:
            out = fault.process(t, base)
        else:
            out = [base]
        if fault is not None:
            out = out + fault.tick(t)
        for o in out:
            seq += 1
            heapq.heappush(q, (t + rng.uniform(0.0, JITTER_FRAC_ARM * dt), seq, o))
        while q and q[0][0] <= t + 1e-9:
            _, _, o = heapq.heappop(q)
            feed_joints(st, t, o.names, o.pos, o.vel, o.eff, lag=t - o.stamp if o.stamp is not None else None)
        if t + 1e-9 >= next_report:
            trace.append({"t": round(t, 3), "findings": [[f.level, f.code] for f in evaluate(st, t, cfg)]})
            next_report += REPORT_DT
    return trace


def run_seeded(s, paths=None, doctor=None, core=None):
    paths = paths or {}
    if s["tool"] == "nav2_doctor":
        return run_nav2_seeded(s, paths.get("nav2_doctor"), doctor)
    if s["tool"] == "armdoc":
        return run_arm_seeded(s, paths, core)
    raise ValueError(s["tool"])


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def run_all(scenarios, n_seeds, paths=None):
    """Return a list of per-run results (score_scenario dicts plus seed and seeded `at`)."""
    out = []
    for s in scenarios:
        for seed in range(n_seeds):
            s2 = seeded_scenario(s, seed)
            r = score_scenario(s2, run_seeded(s2, paths))
            r.update(seed=seed, duration=s2["duration"])
            if s["kind"] == "fault":
                r["at"] = s2["at"]
            out.append(r)
    return out


def aggregate(runs):
    per, ids = {}, []
    for r in runs:
        if r["id"] not in per:
            per[r["id"]] = []
            ids.append(r["id"])
        per[r["id"]].append(r)
    rows = []
    for i in ids:
        rs = per[i]
        n = len(rs)
        if rs[0]["kind"] == "fault":
            hits = [r for r in rs if r["hit"]]
            ttds = [r["ttd"] for r in hits]
            extra, pre = {}, 0
            for r in rs:
                for c in r["extra_codes"]:
                    extra[c] = extra.get(c, 0) + 1
                pre += bool(r["prefault_alarms"])
            rows.append(dict(id=i, tool=rs[0]["tool"], kind="fault", expect=rs[0]["expect"], n=n, hits=len(hits),
                             missed_seeds=[r["seed"] for r in rs if not r["hit"]],
                             ttd_median=statistics.median(ttds) if ttds else None,
                             ttd_min=min(ttds) if ttds else None, ttd_max=max(ttds) if ttds else None,
                             extra_code_runs=extra, prefault_alarm_runs=pre,
                             prefault_codes=sorted({c for r in rs for c in r["prefault_alarms"]}),
                             flaky=0 < len(hits) < n))
        else:
            codes = {}
            for r in rs:
                for c in r["alarm_codes"]:
                    codes[c] = codes.get(c, 0) + 1
            rows.append(dict(id=i, tool=rs[0]["tool"], kind="healthy", n=n,
                             fp_runs=sum(r["false_positive"] for r in rs),
                             fp_seeds=[r["seed"] for r in rs if r["false_positive"]], alarm_code_runs=codes,
                             sim_seconds=sum(r["duration"] for r in rs)))
    pooled = {}
    for tool in sorted({r["tool"] for r in rows}) + ["overall"]:
        sel = [r for r in rows if tool == "overall" or r["tool"] == tool]
        f = [r for r in sel if r["kind"] == "fault"]
        h = [r for r in sel if r["kind"] == "healthy"]
        fn, fh = sum(r["n"] for r in f), sum(r["hits"] for r in f)
        hn, hf = sum(r["n"] for r in h), sum(r["fp_runs"] for r in h)
        pooled[tool] = dict(fault_runs=fn, hits=fh, hit_ci=wilson(fh, fn), healthy_runs=hn, fp_runs=hf,
                            fp_ci=wilson(hf, hn), flaky_scenarios=sum(r["flaky"] for r in f),
                            prefault_alarm_runs=sum(r["prefault_alarm_runs"] for r in f))
    return rows, pooled


def _pc(k, n, ci):
    if not n:
        return "n/a"
    return f"{k}/{n} = {100 * k / n:.0f}% (95% CI {100 * ci[0]:.0f}-{100 * ci[1]:.0f}%)"


def markdown(rows, pooled, n_seeds):
    L = [f"## Seeded bench summary ({n_seeds} seeds per scenario)", "",
         "| Tool | Fault runs | Hits (Wilson 95% CI) | Healthy runs | False-positive runs (Wilson 95% CI) | Flaky fault scenarios | Fault runs with pre-fault alarm |",
         "|---|---|---|---|---|---|---|"]
    for t, a in pooled.items():
        L.append(f"| {t} | {a['fault_runs']} | {_pc(a['hits'], a['fault_runs'], a['hit_ci'])} | {a['healthy_runs']} | "
                 f"{_pc(a['fp_runs'], a['healthy_runs'], a['fp_ci'])} | {a['flaky_scenarios']} | {a['prefault_alarm_runs']} |")
    L += ["", "## Fault scenarios (seeded)", "",
          "| Scenario | Tool | Expected | Hits | TTD median / min / max (s) | Missed seeds | Extra codes (runs) | Pre-fault alarm runs |",
          "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["kind"] != "fault":
            continue
        ttd = "n/a" if r["ttd_median"] is None else f"{r['ttd_median']:.1f} / {r['ttd_min']:.1f} / {r['ttd_max']:.1f}"
        ex = ", ".join(f"{c} ({k})" for c, k in sorted(r["extra_code_runs"].items())) or "-"
        pre = f"{r['prefault_alarm_runs']}" + (f" ({', '.join(r['prefault_codes'])})" if r["prefault_codes"] else "")
        L.append(f"| {r['id']} | {r['tool']} | {r['expect']} | {r['hits']}/{r['n']}{' FLAKY' if r['flaky'] else ''} | {ttd} | "
                 f"{', '.join(map(str, r['missed_seeds'])) or '-'} | {ex} | {pre} |")
    L += ["", "## Healthy controls (seeded)", "",
          "| Scenario | Tool | Runs | False-positive runs | FP seeds | Alarm codes (runs) |", "|---|---|---|---|---|---|"]
    for r in rows:
        if r["kind"] == "healthy":
            codes = ", ".join(f"{c} ({k})" for c, k in sorted(r["alarm_code_runs"].items())) or "-"
            L.append(f"| {r['id']} | {r['tool']} | {r['n']} | {r['fp_runs']} | {', '.join(map(str, r['fp_seeds'])) or '-'} | {codes} |")
    return "\n".join(L) + "\n"

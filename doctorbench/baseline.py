"""Baseline for comparison: plain /diagnostics threshold alerts, no diagnosis. Synthetic scenarios, author-written.

It stands for what a stack gets from stock diagnostics without a doctor: one rate check per stream and one limit check per
joint. The thresholds follow diagnostic_updater's usual defaults (5 s window, 10 % rate tolerance, 5 s maximum stamp
delay); the package itself is not run.

- Stream rate: messages in the last WINDOW_S seconds over that span. None at all: ERROR NO_DATA_<stream>. Below
  (1 - TOLERANCE) x the nominal rate: WARN FREQ_LOW_<stream>.
- Joints: position outside limits, |velocity| or |effort| above the limit: ERROR. No NaN, noise or stall logic.
- Stamp delay above MAX_DELAY_S in the window: WARN STAMP_DELAY_joint_states.

Comparison rule (same for the baseline and the doctors, because their codes differ): a fault is detected in a seed when
any WARN/ERROR code that was not already raised in [2, at) appears in [at, at+for+2]. A healthy run with any WARN/ERROR
at t >= 2 s is a false positive. Detection says nothing about whether the alert names the cause."""
from collections import deque, namedtuple
from types import SimpleNamespace

from .adapters import ARM_HZ, NAV_STREAM_HZ
from .blindspot import LABEL, _cross_flag
from .score import score_scenario
from .seeded import run_seeded, seeded_scenario, wilson

WINDOW_S = 5.0
TOLERANCE = 0.1
MAX_DELAY_S = 5.0

Alert = namedtuple("Alert", "level code")


class Rate:
    def __init__(self, name, hz):
        self.name, self.hz, self.stamps = name, hz, deque()

    def seen(self, t):
        self.stamps.append(t)

    def check(self, t):
        span = min(WINDOW_S, t)
        while self.stamps and self.stamps[0] <= t - span + 1e-9:
            self.stamps.popleft()
        if span < 1.0:                       # too little time to judge a rate
            return []
        if not self.stamps:
            return [Alert("ERROR", f"NO_DATA_{self.name}")]
        if len(self.stamps) / span < (1 - TOLERANCE) * self.hz:
            return [Alert("WARN", f"FREQ_LOW_{self.name}")]
        return []


class NavBaseline:
    """Takes the same calls as nav2_doctor's Doctor, so the bench feeds it the same streams."""

    def __init__(self):
        self.lifecycle = {}
        self.rates = {n: Rate(n, hz) for n, hz in NAV_STREAM_HZ.items()}

    def set_goal_active(self, active, t):
        pass

    def sim_clock(self, t):
        self.rates["clock"].seen(t)

    def tf(self, parent, child, t):
        if child == "base_link":             # one /tf tick carries both transforms
            self.rates["tf"].seen(t)

    def pose(self, x, y, t):
        self.rates["odom"].seen(t)

    def seen(self, name, t):
        self.rates[name].seen(t)

    def cmd(self, v, w, t):
        self.rates["cmd_vel"].seen(t)

    def cmd_nav(self, t):
        self.rates["cmd_vel_nav"].seen(t)

    def diagnose(self, t):
        return [a for r in self.rates.values() for a in r.check(t)]


class _ArmState:
    def __init__(self, t0=0.0):
        self.limits, self.controllers = {}, []
        self.goal_err, self.stall_events = [], []       # filled by goal scenarios; the baseline ignores them
        self.rate = Rate("joint_states", ARM_HZ)
        self.values, self.delayed = set(), None


def _feed_joints(st, t, names, pos, vel, eff, lag=None):
    st.rate.seen(t)
    if lag is not None and lag > MAX_DELAY_S:
        st.delayed = t
    for n, p, v, e in zip(names, pos, vel, eff):
        lim = st.limits.get(n)
        if not lim:
            continue
        if p < lim["lower"] or p > lim["upper"]:
            st.values.add("POSITION_LIMIT")
        if abs(v) > lim["velocity"]:
            st.values.add("VELOCITY_LIMIT")
        if abs(e) > lim["effort"]:
            st.values.add("EFFORT_LIMIT")


def _evaluate(st, t, cfg):
    out = st.rate.check(t) + [Alert("ERROR", c) for c in sorted(st.values)]
    st.values = set()                        # values are alerted in the report period where they were seen
    if st.delayed is not None and t - st.delayed <= WINDOW_S:
        out.append(Alert("WARN", "STAMP_DELAY_joint_states"))
    return out


ARM_CORE = SimpleNamespace(State=_ArmState, Config=lambda: None, evaluate=_evaluate, feed_joints=_feed_joints,
                           stall_then_succeeded=lambda *a: None)


def run_baseline(s, paths=None):
    """Seeded trace of the baseline on one scenario. Only the arm side needs a sibling repo (armchaos fault models)."""
    return run_seeded(s, paths, doctor=NavBaseline() if s["tool"] == "nav2_doctor" else None, core=ARM_CORE)


def compare(scenarios, n_seeds=20, paths=None):
    """One row per scenario: seeds detected (fault) or seeds with a false alarm (healthy), doctor and baseline."""
    rows = []
    for s in scenarios:
        row = {"id": s["id"], "tool": s["tool"], "kind": s["kind"], "n": n_seeds}
        for who, runner in (("doctor", run_seeded), ("baseline", run_baseline)):
            k = 0
            for seed in range(n_seeds):
                s2 = seeded_scenario(s, seed)
                trace = runner(s2, paths)
                if s["kind"] == "fault":
                    k += _cross_flag(s2, trace)["hit"]
                else:
                    k += score_scenario(s2, trace)["false_positive"]
            row[who] = k
        rows.append(row)
    return rows


def markdown(rows):
    L = [f"## Doctors against plain /diagnostics threshold alerts ({LABEL})", "",
         "> Every scenario is synthetic and written by the tools' author. Not evidence about real robots.", "",
         "Detected = any new WARN/ERROR in the fault window, for both; the alert need not name the cause.", "",
         "| Scenario | Kind | Doctor | Baseline |", "|---|---|---|---|"]
    for r in rows:
        what = "seeds detected" if r["kind"] == "fault" else "seeds with false alarm"
        L.append(f"| {r['id']} | {r['kind']}, {what} | {r['doctor']}/{r['n']} | {r['baseline']}/{r['n']} |")
    L += ["", "| Pooled | Doctor (Wilson 95% CI) | Baseline (Wilson 95% CI) |", "|---|---|---|"]
    for kind, name in (("fault", "Fault runs detected"), ("healthy", "Healthy runs with false alarm")):
        rs = [r for r in rows if r["kind"] == kind]
        n = sum(r["n"] for r in rs)
        if not n:
            continue
        cells = []
        for who in ("doctor", "baseline"):
            k = sum(r[who] for r in rs)
            lo, hi = wilson(k, n)
            cells.append(f"{k}/{n} ({100 * lo:.0f}-{100 * hi:.0f}%)")
        L.append(f"| {name} | {cells[0]} | {cells[1]} |")
    return "\n".join(L) + "\n"

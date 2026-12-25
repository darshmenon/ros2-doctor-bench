"""Feed a scenario to a tool's ROS-free core in simulated time. Each adapter returns a trace:
a list of {"t": seconds, "findings": [[level, code], ...]} produced every REPORT_DT."""
import os
import sys

from .scenarios import REPORT_DT

# the tools are expected to be checked out next to this repo; pass --nav2-doctor / --armdoc / --armchaos to override
_SIBLINGS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_PATHS = {n: os.path.join(_SIBLINGS, n) for n in ("nav2_doctor", "armdoc", "armchaos")}


def _import_from(path):
    if not os.path.isdir(path):
        raise SystemExit(f"doctorbench: tool folder not found: {path} (check it out next to this repo or pass --nav2-doctor / --armdoc / --armchaos)")
    if path not in sys.path:
        sys.path.insert(0, path)


# ---- nav2_doctor -----------------------------------------------------------
NAV_STREAM_HZ = {"clock": 20, "tf": 20, "odom": 20, "scan": 10, "local_costmap": 5, "cmd_vel": 10, "cmd_vel_nav": 10}
NAV_SERVERS = ("controller_server", "planner_server", "bt_navigator", "behavior_server",
               "smoother_server", "waypoint_follower")
NAV_SPEED = 0.3   # m/s, robot drives straight while a goal is active


def run_nav2(s, path=None):
    _import_from(path or DEFAULT_PATHS["nav2_doctor"])
    from nav2_doctor.doctor import Doctor
    d = Doctor()
    for n in NAV_SERVERS:
        d.lifecycle[n] = "active"
    silent = set(s.get("fault", {}).get("streams", []))
    slowed = s.get("fault", {}).get("rates", {})     # stream -> Hz while the fault is active (degraded, not silent)
    at, end = s.get("at"), (s.get("at", 0) + s.get("for", 0))
    dt = 0.05
    steps = int(round(s["duration"] / dt))
    next_report, trace, x = 0.0, [], 0.0
    d.set_goal_active(True, 0.0)
    for i in range(steps + 1):
        t = round(i * dt, 6)
        x += NAV_SPEED * dt
        faulted = at is not None and at <= t < end
        for name, hz in NAV_STREAM_HZ.items():
            if faulted and name in slowed:
                hz = slowed[name]
            if i % int(round(1 / (hz * dt))) != 0 or (faulted and name in silent):
                continue
            if name == "clock":
                d.sim_clock(t)
            elif name == "tf":
                d.tf("map", "odom", t)
                d.tf("odom", "base_link", t)
            elif name == "odom":
                d.pose(x, 0.0, t)
            elif name == "scan":
                d.seen("scan", t)
            elif name == "local_costmap":
                d.seen("local_costmap", t)
            elif name == "cmd_vel":
                d.cmd(NAV_SPEED, 0.0, t)
            elif name == "cmd_vel_nav":
                d.cmd_nav(t)
        if t + 1e-9 >= next_report:
            trace.append({"t": round(t, 3), "findings": [[f.level, f.code] for f in d.diagnose(t)]})
            next_report += REPORT_DT
    return trace


# ---- armdoc (+ armchaos fault models) ---------------------------------------
ARM_JOINTS = ["j0", "j1", "j2"]
ARM_HZ = 50
ARM_LIMITS = {n: {"lower": -3.0, "upper": 3.0, "velocity": 3.0, "effort": 50.0} for n in ARM_JOINTS}
ARM_CONTROLLERS = [("arm_controller", "joint_trajectory_controller/JointTrajectoryController", "active"),
                   ("joint_state_broadcaster", "joint_state_broadcaster/JointStateBroadcaster", "active")]


def _arm_sample(t, Sample):
    import math
    w = 2 * math.pi * 0.5
    return Sample(names=list(ARM_JOINTS),
                  pos=[0.5 * math.sin(w * t + i) for i in range(3)],
                  vel=[0.5 * w * math.cos(w * t + i) for i in range(3)],
                  eff=[0.0, 0.0, 0.0], stamp=t)


def run_arm(s, paths=None):
    paths = paths or {}
    _import_from(paths.get("armdoc", DEFAULT_PATHS["armdoc"]))
    _import_from(paths.get("armchaos", DEFAULT_PATHS["armchaos"]))
    import math
    from armdoc.core import Config, State, evaluate, feed_joints, stall_then_succeeded
    from armchaos.faults import Sample, make_fault
    st = State(t0=0.0)
    st.limits = dict(ARM_LIMITS)
    st.controllers = list(ARM_CONTROLLERS)
    cfg = Config()
    fault = None
    goal = s.get("goal")          # {start, end, peak, [stall_at, stall_for, stall_err]}: a goal that ends SUCCEEDED
    goal_done = False
    if s["kind"] == "fault" and not goal:
        fault = make_fault(s["fault"]["name"], **s["fault"].get("params", {}))
    at, end = s.get("at"), s.get("at", 0) + s.get("for", 0)
    dt = 1.0 / ARM_HZ
    steps = int(round(s["duration"] * ARM_HZ))
    next_report, trace = 0.0, []
    for i in range(steps + 1):
        t = round(i * dt, 6)
        sample = _arm_sample(t, Sample)
        out = []
        if fault is not None:
            if at <= t < end:
                out = fault.process(t, sample)
            else:
                out = [sample]
            out = out + fault.tick(t)       # delayed samples (lag) keep draining after the window
        else:
            out = [sample]
        for o in out:
            lag = t - o.stamp if o.stamp is not None else None
            feed_joints(st, t, o.names, o.pos, o.vel, o.eff, lag=lag)
        if goal:
            gs, ge = goal["start"], goal["end"]
            if gs <= t < ge:
                err = 0.1 + (goal.get("peak", 0.6) - 0.1) * math.sin(math.pi * (t - gs) / (ge - gs))
                sa = goal.get("stall_at")
                if sa is not None and sa <= t < sa + goal["stall_for"]:
                    err = goal["stall_err"]
                st.goal_err.append((t, err))
            elif t >= ge and not goal_done:
                goal_done = True
                res = stall_then_succeeded(st.goal_err, gs, ge, cfg)
                if res:
                    st.stall_events.append((t, res[0], res[1]))
        if t + 1e-9 >= next_report:
            trace.append({"t": round(t, 3), "findings": [[f.level, f.code] for f in evaluate(st, t, cfg)]})
            next_report += REPORT_DT
    return trace


def run_scenario(s, paths=None):
    paths = paths or {}
    if s["tool"] == "nav2_doctor":
        return run_nav2(s, paths.get("nav2_doctor"))
    if s["tool"] == "armdoc":
        return run_arm(s, paths)
    raise ValueError(f"no adapter for {s['tool']!r}")

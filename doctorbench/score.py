"""Scoring. The hit rule is declared in README.md; keep the two in step."""
import statistics

LINGER_S = 2.0
EVAL_START_S = 2.0
ALARM_LEVELS = ("WARN", "ERROR")


def _alarms(report):
    return [c for lv, c in report["findings"] if lv in ALARM_LEVELS]


def score_scenario(s, trace):
    """Return a result dict for one scenario from its trace."""
    r = {"id": s["id"], "tool": s["tool"], "kind": s["kind"], "expect": s["expect"]}
    if s["kind"] == "healthy":
        alarms = {}
        for rep in trace:
            if rep["t"] >= EVAL_START_S:
                for c in _alarms(rep):
                    alarms.setdefault(c, rep["t"])
        r.update(false_positive=bool(alarms), alarm_codes=alarms)
        return r
    at, end = s["at"], s["at"] + s["for"]
    hi = end + LINGER_S
    first = None
    extra, pre = {}, {}
    for rep in trace:
        t = rep["t"]
        if at <= t <= hi:
            for lv, c in rep["findings"]:
                if c == s["expect"]:
                    first = t if first is None else first
                elif lv in ALARM_LEVELS:
                    extra.setdefault(c, t)
        elif EVAL_START_S <= t < at:
            for c in _alarms(rep):
                pre.setdefault(c, t)
    r.update(hit=first is not None, ttd=None if first is None else round(first - at, 3),
             extra_codes=sorted(extra), prefault_alarms=sorted(pre))
    return r


def summarize(results):
    """Per-tool and overall aggregates."""
    def agg(rs):
        faults = [x for x in rs if x["kind"] == "fault"]
        healthy = [x for x in rs if x["kind"] == "healthy"]
        hits = [x for x in faults if x["hit"]]
        ttds = [x["ttd"] for x in hits]
        return {
            "fault_scenarios": len(faults), "hits": len(hits),
            "detection_rate": (len(hits) / len(faults)) if faults else None,
            "ttd_median_s": statistics.median(ttds) if ttds else None,
            "ttd_max_s": max(ttds) if ttds else None,
            "healthy_runs": len(healthy),
            "healthy_false_positives": sum(1 for x in healthy if x["false_positive"]),
            "false_positive_rate": (sum(1 for x in healthy if x["false_positive"]) / len(healthy)) if healthy else None,
            "prefault_alarm_scenarios": sum(1 for x in faults if x["prefault_alarms"]),
        }
    out = {t: agg([x for x in results if x["tool"] == t]) for t in sorted({x["tool"] for x in results})}
    out["overall"] = agg(results)
    return out


def _pct(v):
    return "n/a" if v is None else f"{100 * v:.0f}%"


def _num(v):
    return "n/a" if v is None else f"{v:.1f}"


def markdown(results, summary):
    L = ["## Summary", "",
         "| Tool | Faults | Hits | Detection rate | TTD median (s) | TTD max (s) | Healthy runs | False-positive runs | FP rate | Faults with pre-fault alarm |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for t, a in summary.items():
        L.append(f"| {t} | {a['fault_scenarios']} | {a['hits']} | {_pct(a['detection_rate'])} | {_num(a['ttd_median_s'])} | "
                 f"{_num(a['ttd_max_s'])} | {a['healthy_runs']} | {a['healthy_false_positives']} | "
                 f"{_pct(a['false_positive_rate'])} | {a['prefault_alarm_scenarios']} |")
    L += ["", "## Fault scenarios", "",
          "| Scenario | Tool | Expected | Result | TTD (s) | Extra codes in window | Pre-fault alarms |", "|---|---|---|---|---|---|---|"]
    for x in results:
        if x["kind"] == "fault":
            L.append(f"| {x['id']} | {x['tool']} | {x['expect']} | {'HIT' if x['hit'] else 'MISS'} | {_num(x['ttd'])} | "
                     f"{', '.join(x['extra_codes']) or '-'} | {', '.join(x['prefault_alarms']) or '-'} |")
    L += ["", "## Healthy controls", "", "| Scenario | Tool | Result | Alarm codes (first time) |", "|---|---|---|---|"]
    for x in results:
        if x["kind"] == "healthy":
            codes = ", ".join(f"{c}@{t}s" for c, t in x["alarm_codes"].items()) or "-"
            L.append(f"| {x['id']} | {x['tool']} | {'FALSE POSITIVE' if x['false_positive'] else 'quiet'} | {codes} |")
    return "\n".join(L) + "\n"

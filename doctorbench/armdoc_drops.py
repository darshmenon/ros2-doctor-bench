"""armdoc NOISY_JOINTS false-positive rate vs message-drop probability on healthy controls.
Rules are declared in README.md (addendum 'armdoc drop-rate study'). Reuses seeded.run_arm_seeded unchanged and only
overrides the drop probability and, for the stationary condition, the synthetic trajectory."""
import json
import sys

from . import seeded
from .score import score_scenario

RATES = [0.0, 0.0025, 0.005, 0.01, 0.02]
SEEDS = 20
DURATION = 60.0


def _still_sample(t, Sample):
    return Sample(names=["j0", "j1", "j2"], pos=[0.3, -0.2, 0.5], vel=[0.0, 0.0, 0.0], eff=[0.0, 0.0, 0.0], stamp=t)


def run(path_armdoc=None):
    orig_sample, orig_p = seeded._arm_sample, seeded.DROP_P
    res = []
    try:
        for cond, fn in (("moving", orig_sample), ("stationary", _still_sample)):
            seeded._arm_sample = fn
            for p in RATES:
                seeded.DROP_P = p
                runs = []
                for seed in range(SEEDS):
                    s = {"id": f"arm-healthy-{cond}", "tool": "armdoc", "kind": "healthy", "expect": "none",
                         "duration": DURATION, "seed": seed}
                    tr = seeded.run_arm_seeded(s)
                    r = score_scenario(s, tr)
                    runs.append(dict(seed=seed, fp=r["false_positive"], codes=r["alarm_codes"]))
                k = sum(r["fp"] for r in runs)
                lo, hi = seeded.wilson(k, SEEDS)
                codes = {}
                for r in runs:
                    for c in r["codes"]:
                        codes[c] = codes.get(c, 0) + 1
                res.append(dict(condition=cond, drop_p=p, runs=SEEDS, fp_runs=k, ci=[lo, hi], codes=codes,
                                fp_seeds=[r["seed"] for r in runs if r["fp"]]))
    finally:
        seeded._arm_sample, seeded.DROP_P = orig_sample, orig_p
    return res


def md(res):
    L = ["## armdoc NOISY_JOINTS false positives vs message-drop probability (healthy, 60 s, 20 seeds)", "",
         "False-positive run = any WARN/ERROR at t >= 2.0 s. Synthetic inputs written by the tool author; drops remove "
         "whole messages (all joints).", "",
         "| Condition | Drop p | FP runs | FP rate (Wilson 95% CI) | Codes (runs) |", "|---|---|---|---|---|"]
    for r in res:
        c = ", ".join(f"{k} ({v})" for k, v in sorted(r["codes"].items())) or "-"
        L.append(f"| {r['condition']} | {100 * r['drop_p']:.2f}% | {r['fp_runs']}/{r['runs']} | "
                 f"{100 * r['fp_runs'] / r['runs']:.0f}% ({100 * r['ci'][0]:.0f}-{100 * r['ci'][1]:.0f}%) | {c} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "results/armdoc_drops.json"
    mdp = sys.argv[2] if len(sys.argv) > 2 else "results/armdoc_drops.md"
    res = run()
    json.dump(res, open(out, "w"), indent=1)
    open(mdp, "w").write(md(res))
    print(md(res))

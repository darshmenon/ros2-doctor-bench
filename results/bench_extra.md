## Summary

| Tool | Faults | Hits | Detection rate | TTD median (s) | TTD max (s) | Healthy runs | False-positive runs | FP rate | Faults with pre-fault alarm |
|---|---|---|---|---|---|---|---|---|---|
| armdoc | 4 | 4 | 100% | 2.2 | 3.0 | 0 | 0 | n/a | 0 |
| overall | 4 | 4 | 100% | 2.2 | 3.0 | 0 | 0 | n/a | 0 |

## Fault scenarios

| Scenario | Tool | Expected | Result | TTD (s) | Extra codes in window | Pre-fault alarms |
|---|---|---|---|---|---|---|
| arm-slow | armdoc | JOINT_STATES_STALE | HIT | 2.5 | - | - |
| arm-stutter | armdoc | JOINT_STATES_STALE | HIT | 3.0 | - | - |
| arm-spike | armdoc | LIMIT_VEL | HIT | 0.0 | - | - |
| arm-squeeze | armdoc | EFFORT_SAT | HIT | 2.0 | - | - |

## Healthy controls

| Scenario | Tool | Result | Alarm codes (first time) |
|---|---|---|---|

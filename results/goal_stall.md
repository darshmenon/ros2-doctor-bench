## Summary

| Tool | Faults | Hits | Detection rate | TTD median (s) | TTD max (s) | Healthy runs | False-positive runs | FP rate | Faults with pre-fault alarm |
|---|---|---|---|---|---|---|---|---|---|
| armdoc | 2 | 2 | 100% | 3.5 | 5.5 | 2 | 0 | 0% | 0 |
| overall | 2 | 2 | 100% | 3.5 | 5.5 | 2 | 0 | 0% | 0 |

## Fault scenarios

| Scenario | Tool | Expected | Result | TTD (s) | Extra codes in window | Pre-fault alarms |
|---|---|---|---|---|---|---|
| goal-stall-long | armdoc | STALL_THEN_SUCCEEDED | HIT | 5.5 | - | - |
| goal-stall-short | armdoc | STALL_THEN_SUCCEEDED | HIT | 1.5 | - | - |

## Healthy controls

| Scenario | Tool | Result | Alarm codes (first time) |
|---|---|---|---|
| goal-clean-normal | armdoc | quiet | - |
| goal-clean-blip | armdoc | quiet | - |

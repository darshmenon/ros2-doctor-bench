## Summary

| Tool | Faults | Hits | Detection rate | TTD median (s) | TTD max (s) | Healthy runs | False-positive runs | FP rate | Faults with pre-fault alarm |
|---|---|---|---|---|---|---|---|---|---|
| nav2_doctor | 3 | 1 | 33% | 2.5 | 2.5 | 0 | 0 | n/a | 0 |
| overall | 3 | 1 | 33% | 2.5 | 2.5 | 0 | 0 | n/a | 0 |

## Fault scenarios

| Scenario | Tool | Expected | Result | TTD (s) | Extra codes in window | Pre-fault alarms |
|---|---|---|---|---|---|---|
| nav2-scan-slow-stale | nav2_doctor | SCAN_STALE | HIT | 2.5 | - | - |
| nav2-scan-3hz | nav2_doctor | MIN_RATE | MISS | n/a | - | - |
| nav2-odom-3hz | nav2_doctor | MIN_RATE | MISS | n/a | - | - |

## Healthy controls

| Scenario | Tool | Result | Alarm codes (first time) |
|---|---|---|---|

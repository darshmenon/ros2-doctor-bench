## Summary

| Tool | Faults | Hits | Detection rate | TTD median (s) | TTD max (s) | Healthy runs | False-positive runs | FP rate | Faults with pre-fault alarm |
|---|---|---|---|---|---|---|---|---|---|
| armdoc | 5 | 5 | 100% | 0.5 | 3.5 | 2 | 0 | 0% | 0 |
| nav2_doctor | 5 | 5 | 100% | 2.0 | 2.0 | 2 | 0 | 0% | 0 |
| overall | 10 | 10 | 100% | 2.0 | 3.5 | 4 | 0 | 0% | 0 |

## Fault scenarios

| Scenario | Tool | Expected | Result | TTD (s) | Extra codes in window | Pre-fault alarms |
|---|---|---|---|---|---|---|
| nav2-bridge-hang | nav2_doctor | TF_FREEZE | HIT | 2.0 | CLOCK_STALLED, COSTMAP_STALE, ODOM_STALE, SCAN_STALE | - |
| nav2-scan-dead | nav2_doctor | SCAN_STALE | HIT | 2.0 | - | - |
| nav2-odom-dead | nav2_doctor | ODOM_STALE | HIT | 2.0 | - | - |
| nav2-controller-hang | nav2_doctor | NO_CMD_VEL | HIT | 2.0 | - | - |
| nav2-clock-stall | nav2_doctor | CLOCK_STALLED | HIT | 2.0 | - | - |
| arm-freeze | armdoc | JOINT_STATES_STALE | HIT | 2.0 | - | - |
| arm-nan | armdoc | JOINT_NAN | HIT | 0.0 | - | - |
| arm-spoof | armdoc | LIMIT_POS | HIT | 0.0 | NOISY_JOINTS | - |
| arm-noise | armdoc | NOISY_JOINTS | HIT | 0.5 | - | - |
| arm-lag | armdoc | STREAM_LAG | HIT | 3.5 | JOINT_STATES_STALE, NOISY_JOINTS | - |

## Healthy controls

| Scenario | Tool | Result | Alarm codes (first time) |
|---|---|---|---|
| nav2-healthy-driving | nav2_doctor | quiet | - |
| nav2-healthy-driving-long | nav2_doctor | quiet | - |
| arm-healthy-sine | armdoc | quiet | - |
| arm-healthy-long | armdoc | quiet | - |

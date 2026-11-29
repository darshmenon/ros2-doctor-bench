## Seeded bench summary (20 seeds per scenario)

| Tool | Fault runs | Hits (Wilson 95% CI) | Healthy runs | False-positive runs (Wilson 95% CI) | Flaky fault scenarios | Fault runs with pre-fault alarm |
|---|---|---|---|---|---|---|
| armdoc | 180 | 180/180 = 100% (95% CI 98-100%) | 40 | 40/40 = 100% (95% CI 91-100%) | 0 | 180 |
| nav2_doctor | 100 | 100/100 = 100% (95% CI 96-100%) | 40 | 0/40 = 0% (95% CI 0-9%) | 0 | 0 |
| overall | 280 | 280/280 = 100% (95% CI 99-100%) | 80 | 40/80 = 50% (95% CI 39-61%) | 0 | 180 |

## Fault scenarios (seeded)

| Scenario | Tool | Expected | Hits | TTD median / min / max (s) | Missed seeds | Extra codes (runs) | Pre-fault alarm runs |
|---|---|---|---|---|---|---|---|
| nav2-bridge-hang | nav2_doctor | TF_FREEZE | 20/20 | 2.3 / 2.1 / 2.5 | - | CLOCK_STALLED (20), CMD_NO_MOTION (14), COSTMAP_STALE (20), ODOM_STALE (20), SCAN_STALE (20) | 0 |
| nav2-scan-dead | nav2_doctor | SCAN_STALE | 20/20 | 2.2 / 2.0 / 2.5 | - | - | 0 |
| nav2-odom-dead | nav2_doctor | ODOM_STALE | 20/20 | 2.2 / 2.1 / 2.5 | - | CMD_NO_MOTION (10) | 0 |
| nav2-controller-hang | nav2_doctor | NO_CMD_VEL | 20/20 | 2.2 / 2.1 / 2.5 | - | - | 0 |
| nav2-clock-stall | nav2_doctor | CLOCK_STALLED | 20/20 | 2.3 / 2.1 / 2.5 | - | - | 0 |
| arm-freeze | armdoc | JOINT_STATES_STALE | 20/20 | 2.3 / 2.1 / 2.5 | - | NOISY_JOINTS (17) | 20 (NOISY_JOINTS) |
| arm-nan | armdoc | JOINT_NAN | 20/20 | 0.2 / 0.0 / 0.5 | - | NOISY_JOINTS (20) | 20 (NOISY_JOINTS) |
| arm-spoof | armdoc | LIMIT_POS | 20/20 | 0.2 / 0.0 / 0.5 | - | NOISY_JOINTS (20) | 20 (NOISY_JOINTS) |
| arm-noise | armdoc | NOISY_JOINTS | 20/20 | 0.2 / 0.1 / 0.5 | - | - | 20 (NOISY_JOINTS) |
| arm-lag | armdoc | STREAM_LAG | 20/20 | 3.3 / 3.1 / 3.5 | - | JOINT_STATES_STALE (20), NOISY_JOINTS (20) | 20 (NOISY_JOINTS) |
| arm-slow | armdoc | JOINT_STATES_STALE | 20/20 | 2.2 / 2.1 / 2.5 | - | NOISY_JOINTS (19) | 20 (NOISY_JOINTS) |
| arm-stutter | armdoc | JOINT_STATES_STALE | 20/20 | 3.3 / 3.0 / 3.5 | - | NOISY_JOINTS (20) | 20 (NOISY_JOINTS) |
| arm-spike | armdoc | LIMIT_VEL | 20/20 | 0.2 / 0.0 / 0.5 | - | NOISY_JOINTS (20) | 20 (NOISY_JOINTS) |
| arm-squeeze | armdoc | EFFORT_SAT | 20/20 | 2.3 / 2.0 / 2.5 | - | NOISY_JOINTS (20) | 20 (NOISY_JOINTS) |

## Healthy controls (seeded)

| Scenario | Tool | Runs | False-positive runs | FP seeds | Alarm codes (runs) |
|---|---|---|---|---|---|
| nav2-healthy-driving | nav2_doctor | 20 | 0 | - | - |
| nav2-healthy-driving-long | nav2_doctor | 20 | 0 | - | - |
| arm-healthy-sine | armdoc | 20 | 20 | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19 | NOISY_JOINTS (20) |
| arm-healthy-long | armdoc | 20 | 20 | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19 | NOISY_JOINTS (20) |

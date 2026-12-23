# Detector blind-spot map (synthetic scenarios, author-written)

> **synthetic scenarios, author-written.** Every scenario and expected code was written by the tools' author, all inputs are simulated, 20 seeds per cell. This is a map of this bench's coverage, not of real robots, and not a ranking.

Cell = seeds flagged / seeds (median time-to-detect, simulated s). `own` = the doctor's own domain (expected code must appear); `cross` = fault-free stream of its domain, any new WARN/ERROR in the fault window counts. A cell is YES at half the seeds or more.

| Fault | Domain | Expected | nav2_doctor | armdoc | Any doctor |
|---|---|---|---|---|---|
| nav2fi.hang.bridge | nav2_doctor | TF_FREEZE | YES 20/20 (2.3s, own) | no 0/20 (-, cross) | yes |
| nav2fi.mute.scan | nav2_doctor | SCAN_STALE | YES 20/20 (2.2s, own) | no 0/20 (-, cross) | yes |
| nav2fi.mute.odom | nav2_doctor | ODOM_STALE | YES 20/20 (2.2s, own) | no 0/20 (-, cross) | yes |
| nav2fi.hang.controller | nav2_doctor | NO_CMD_VEL | YES 20/20 (2.2s, own) | no 0/20 (-, cross) | yes |
| nav2fi.mute.clock | nav2_doctor | CLOCK_STALLED | YES 20/20 (2.3s, own) | no 0/20 (-, cross) | yes |
| armchaos.freeze | armdoc | JOINT_STATES_STALE | no 0/20 (-, cross) | YES 20/20 (2.3s, own) | yes |
| armchaos.nan | armdoc | JOINT_NAN | no 0/20 (-, cross) | YES 20/20 (0.2s, own) | yes |
| armchaos.spoof | armdoc | LIMIT_POS | no 0/20 (-, cross) | YES 20/20 (0.2s, own) | yes |
| armchaos.noise | armdoc | NOISY_JOINTS | no 0/20 (-, cross) | YES 20/20 (0.2s, own) | yes |
| armchaos.lag | armdoc | STREAM_LAG | no 0/20 (-, cross) | YES 20/20 (3.3s, own) | yes |
| armchaos.slow | armdoc | JOINT_STATES_STALE | no 0/20 (-, cross) | YES 20/20 (2.2s, own) | yes |
| armchaos.stutter | armdoc | JOINT_STATES_STALE | no 0/20 (-, cross) | YES 20/20 (3.3s, own) | yes |
| armchaos.spike | armdoc | LIMIT_VEL | no 0/20 (-, cross) | YES 20/20 (0.2s, own) | yes |
| armchaos.squeeze | armdoc | EFFORT_SAT | no 0/20 (-, cross) | YES 20/20 (2.3s, own) | yes |

**Faults no doctor flags:** none (0 of 14).

## Per-doctor detection rate (synthetic scenarios, author-written)

| Doctor | Faults flagged (fault level) | Wilson 95% CI | Runs flagged (pooled) | Wilson 95% CI | Own domain | Cross domain |
|---|---|---|---|---|---|---|
| nav2_doctor | 5/14 (36%) | 16% to 61% | 100/280 (36%) | 30% to 41% | 5/5 | 0/9 |
| armdoc | 9/14 (64%) | 39% to 84% | 180/280 (64%) | 59% to 70% | 9/9 | 0/5 |

Pooled run intervals treat runs as independent; they are not (same scenarios, same tool code), so they are optimistic. The fault-level interval has n = number of faults and is wide. Doctors not run: slam_doctor, percept_doctor (no offline adapter in this bench).

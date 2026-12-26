# ros2-doctor-bench

**Use it when** you have changed `nav2_doctor` (robot navigation checker) or `armdoc` (robot arm checker) and want to know whether they still report the expected problem on a set of made-up faults.

> **Read this first:** every input is synthetic, and the scenarios and expected findings were written by the author of the tools. This is a regression check, not evidence about real robots, and not a ranking of the tools.

**Headline:** the seeded section (20 seeds per scenario, with Wilson 95% intervals) is the number to quote; the single-seed run below has 10 fault and 4 healthy scenarios and is too small for rates. See "Seeded results".

**What you get back:** for each tool, how many faults were detected, how quickly, and how often it raised an alarm on a healthy run. From the original run (`results/bench.md`): 10 of 10 faults detected, 0 of 4 healthy runs with a false alarm.

**First command,** from this folder, with `nav2_doctor`, `armdoc` and `armchaos` checked out next to it (needs `python3` with `pyyaml`):

```bash
python3 -m doctorbench run --out out/bench.json --nav2-doctor ../nav2_doctor --armdoc ../armdoc --armchaos ../armchaos
```

## What it is

An offline benchmark that scores two ROS 2 diagnosis tools, `nav2_doctor` and `armdoc`, against a fixed list of fault
scenarios: how often the expected finding appears (detection rate), how long it takes (time-to-diagnose), and whether
the tool raises alarms on healthy runs (false positives).

No ROS, no simulator, no network. It imports each tool's ROS-free core (`nav2_doctor.doctor.Doctor`,
`armdoc.core.evaluate`) and feeds it synthetic timed event streams, in simulated time.

## Hit rule (declared before the first run)

Reports are produced every 0.5 s of simulated time. For a fault scenario with the fault active in `[at, at + for)`:

- HIT: the scenario's single expected code appears, at any level, in at least one report with
  `at <= t <= at + for + 2.0` (2.0 s linger after the fault ends). Otherwise MISS.
- Time-to-diagnose: `t_first_hit - at`, in simulated seconds, resolution 0.5 s. Only defined for hits. It includes the
  tool's own staleness thresholds.
- Other codes seen inside the same window are listed as "extra codes" and do not change HIT/MISS.
- Pre-fault alarm: any WARN or ERROR code in a report with `2.0 <= t < at` of a fault scenario. Counted and shown
  separately from the healthy-run false positives.
- Healthy control: a false positive is any WARN or ERROR code in any report with `t >= 2.0`. False-positive rate is
  healthy runs with at least one alarm divided by healthy runs. Levels other than WARN and ERROR (for example
  `OK`/`HEALTHY`) are not alarms.
- Detection rate is hits divided by fault scenarios, per tool and overall.

The rule lives in `doctorbench/score.py`; the scenarios and their expected codes are in `scenarios.yaml`.

### Addendum 2026-11-29: seeded-run rules (declared before the seeded bench was run)

The rule above is unchanged and still governs `scenarios.yaml` and `results/bench.*`, which are not modified. The
seeded mode (`python3 -m doctorbench seeded`) reuses the same scoring function (`score_scenario`, same 0.5 s reports,
2.0 s linger, 2.0 s evaluation start, same HIT / extra-code / pre-fault / false-positive definitions) on each run, and
adds these rules, fixed before the first seeded run:

- Scenarios: everything in `scenarios.yaml` plus `scenarios_armchaos_extra.yaml` (new, covers the armchaos models
  `slow`, `stutter`, `spike`, `squeeze`). Expected codes for the new ones were taken from the armchaos README fault
  table and the armdoc checks, before being run: `slow` and `stutter` -> `JOINT_STATES_STALE` (armdoc has no
  rate or stutter code, it reports a stale stream), `spike` -> `LIMIT_VEL`, `squeeze` -> `EFFORT_SAT`. All four have a
  documented code. Because the extra file is separate, the original bench has the same 10 faults and 4 healthy runs.
- Seeds: 20 per scenario (seed 0..19), each with its own random generator seeded from `scenario id : seed`. Same seed,
  same run.
- Random fault start: `at` = declared `at` + uniform(0, 5) s (rounded to 0.01 s). Fault length is unchanged, and the run
  is 5 s longer than declared. The hit window, time-to-diagnose and pre-fault window use this seeded `at`.
- Stream imperfections, on every stream: each message is dropped with probability 0.02; each message arrives late by
  uniform(0, 0.5 period) for `nav2_doctor` (delivered at the next 0.05 s tick) and uniform(0, 0.2 period) for
  `armdoc` (50 Hz joint states, header stamps keep the send time). Fault models act on the stream as before.
- Sensor noise: `armdoc` joint position sigma 0.0005 rad, velocity 0.01 rad/s, effort 0.1 N*m (the armdoc noise check
  fires above 0.002 rad); `nav2_doctor` odom x sigma 0.002 m, commanded speed sigma 0.005 m/s. The `noise` fault model's
  own seed is the run seed.
- Healthy controls run `max(declared duration, 60)` s per seed, so 45 s and 30 s controls become 60 s, the 120 s ones
  stay 120 s. False-positive rate is runs with any WARN/ERROR at `t >= 2.0` over runs, per scenario and pooled.
- Reporting: hits per scenario over 20 seeds, TTD median/min/max over hits, missed seeds, a scenario is "flaky" if it
  hits on some seeds but not all, extra codes counted by runs, pre-fault alarm runs, and Wilson 95% intervals on the
  pooled rates. Pooled rates treat the runs as independent; they are not (same scenarios, same tool code), so the
  intervals are optimistic.
- No scenario, parameter, threshold or tool change after seeing seeded results. If a result looks like a bench bug
  (for example jitter in arrival times upsetting armdoc's even-spacing noise estimate), it is reported as such, the
  original output is kept, and nothing is re-run to make it go away.

## Usage

```
python3 -m doctorbench run  --out results/bench.json     # run every scenario, write raw traces + scores
python3 -m doctorbench report results/bench.json --md results/bench.md
python3 -m pytest tests
```

Tool locations default to folders next to this one (`../nav2_doctor`, `../armdoc`, `../armchaos`; read-only imports, nothing is written
there); override with `--nav2-doctor PATH` / `--armdoc PATH` / `--armchaos PATH` (`armchaos` supplies the fault
models). Needs `python3` with `pyyaml` (and `pytest` for the tests).

## How scenarios reach the tools

| Tool | Path used | Fault source |
|---|---|---|
| `nav2_doctor` | `Doctor.seen/tf/pose/cmd/cmd_nav/sim_clock/set_goal_active` then `diagnose(t)`, the same calls its ROS callbacks make | Streams go silent, which is what `nav2_fault_inject` does to a node (SIGSTOP). The mapping from a frozen node to silent streams is written in `doctorbench/adapters.py`; the injector itself is not run |
| `armdoc` | `armdoc.core.feed_joints` then `evaluate(state, t)` | The real `armchaos.faults` models (`freeze`, `nan`, `spoof`, `noise`, `lag`) applied to a synthetic joint stream |

## Limits

Read these before quoting any number.

- **This is a harness check, not evidence about real robots.** Every stream is synthetic and every fault is the
  textbook version of the failure. Nothing here ran on ROS, DDS, Gazebo or hardware.
- **Not independent.** The scenarios and expected codes were written by the same person who owns the tools, with the
  tools' codes and thresholds in hand. A 100% detection rate therefore shows the tools still do what their own
  documentation says on these inputs (a regression check); it does not rank them or say how they do on unseen faults.
  A first dry run with the same code preceded the recorded run, and no scenario or rule was changed between them.
- **Small n.** (original run; see the seeded section below for 20 seeds) 5 fault scenarios and 2 healthy controls per tool, one seed (armdoc `noise` uses seed 0). Rates move in
  steps of 20%.
- **Time-to-diagnose is simulated time**, 0.5 s resolution. It mostly reflects each tool's staleness thresholds
  (for example `nav2_doctor` stale after 2.0 s), not CPU time, discovery latency or report period on a live graph.
- **Healthy controls are short and quiet by construction**: steady streams, no jitter, no dropped messages, no
  startup transient, no lifecycle transitions. Real stacks will raise more false positives than this measures.
- **nav2_doctor's lifecycle, graph-query and parameter checks are not exercised** (`NODE_*`, `NO_CMD_SUBSCRIBER`,
  `INFLATION_SMALL`, filter checks): they need a live graph. `nav2_doctor` has a rosbag2 replay mode only as a design
  note, so none is used.
- **armdoc's controller-manager faults are not run** (`deactivate`, and the MoveIt checks); the `armchaos` `slow`,
  `stutter`, `spike` and `squeeze` models exist but have no scenario in `scenarios.yaml`; they are in `scenarios_armchaos_extra.yaml`.
- `nav2_fault_inject` and `armchaos` are used as fault vocabulary / models only; their own CLIs, process pausing,
  relays and `--check`/`--armdoc` scoring are not run.
- The lag scenario feeds late samples at their arrival time with `lag = arrival - original stamp`; armchaos's relay
  keeps original header stamps, which is the same quantity, but the ROS timestamp plumbing is not tested.
- The tool repos had uncommitted changes when run (recorded in `results/bench.json` under `tools`), so the numbers
  describe that working tree, not a tagged release.

## What would need a live stack

Real `/tf`, `/odom`, `/scan` and `/clock` traffic with jitter and drops, `nav2_fault_inject` actually pausing
`ros_gz_bridge` / `controller_server`, `armchaos` relaying a live `/joint_states` into `armdoc`, lifecycle and
`controller_manager` queries, wall-clock time-to-diagnose, and healthy runs long enough to show real false-positive
behaviour. The scenario file format (one expected code per fault) would carry over; only `doctorbench/adapters.py`
would be replaced by a launcher.

## Results (one full run, `results/bench.json`, `results/bench.md`)

Before a run, `python3 -m doctorbench lock` writes the pass criteria of every scenario to `results/pass_rules.md` and hashes them with [run_hygiene](https://github.com/darshmenon/run_hygiene); after it, `python3 -m doctorbench verify results/seeded.json` fails if the rules were edited or locked after the results.

Degraded-rate scenarios (`scenarios_degraded_rate.yaml`, synthetic, expectations written before the first run, result in `results/degraded_rate.md`): a stream that keeps publishing but slowly. Scan at 0.2 Hz is caught as `SCAN_STALE`; scan or odometry at 3 Hz is missed (0 of 2), because nav2_doctor only checks rates when `--min-rate` is given and the bench does not pass it. One run, made-up rates, not real robots.

Run with `python3 -m doctorbench run --out results/bench.json --md results/bench.md`; 20 tests pass.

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

Reading it: all 10 expected codes appeared within the window and the 4 healthy runs stayed quiet, so on these inputs
nothing separates the tools from their documented behaviour. Two things the extra-codes column shows: a bridge hang
raises several findings besides `TF_FREEZE`, and the armdoc `spoof` step edge also trips `NOISY_JOINTS` (the noise
estimate reacts to the discontinuity); the rule does not penalise either.

## Seeded results (2026-11-29, `results/seeded.json`, `results/seeded.md`)

Run once, with the rules in the addendum above, after those rules were written: `python3 -m doctorbench seeded --out
results/seeded.json --md results/seeded.md` (20 seeds, 14 fault scenarios, 4 healthy controls, about 15 s of CPU).
The original run was repeated unchanged first: results and traces identical to `results/bench.json`. The four new
armchaos scenarios, run once without seeds (`results/bench_extra.json`), all hit.

**The `armdoc` false-positive result below is pre-0.6.4** (run on armdoc commit `d0b7bee`, release 0.6.3, with one uncommitted file). It is kept as recorded. The drop-rate study repeated after the fix shows 0/20 (see [Drop-rate study results](#drop-rate-study-results)); no re-run of the full seeded bench on 0.6.4 is saved here.

| Tool | Fault runs | Hits | Healthy runs | False-positive runs | Fault runs with pre-fault alarm |
|---|---|---|---|---|---|
| armdoc (pre-0.6.4) | 180 | 180 (100%) | 40 | 40 (100%) | 180 |
| nav2_doctor | 100 | 100 (100%) | 40 | 0 (0%, 95% CI 0-9%) | 0 |

- No misses and no flaky scenarios: every expected code appeared on every seed (TTD 0.0 to 3.5 s, medians in
  `results/seeded.md`). The seeded fault start did not change any hit.
- Extra codes: `nav2_doctor` bridge hang adds `CLOCK_STALLED`, `COSTMAP_STALE`, `ODOM_STALE`, `SCAN_STALE` (20 of 20
  seeds) and `CMD_NO_MOTION` (14 of 20); odom-dead adds `CMD_NO_MOTION` (10 of 20). `armdoc` adds `NOISY_JOINTS` to
  most fault runs and `JOINT_STATES_STALE` to every lag run.
- armdoc raised `NOISY_JOINTS` on all 40 healthy runs and in the pre-fault part of all 180 fault runs. A one-off
  diagnostic after the run (not saved, nothing changed) isolated the cause: with message drops switched off the alarm
  disappears, with jitter or position noise alone it does not appear. armdoc's noise estimate (fourth difference of the
  last second of samples) assumes evenly spaced samples, so a lost 50 Hz message in a moving joint looks like noise.
  Whether this is a real armdoc weakness under 2% message loss or a bench choice (2% loss on a 50 Hz stream, applied
  independently on every message) is not settled by this run; both readings are possible, and the 100% armdoc
  false-positive rate should not be quoted without that caveat. Because armdoc's alarm is present before the fault in
  every fault run, its hits are not evidence that the fault, rather than the noise code, was seen: the expected
  codes were nonetheless present in the hit window as the rule requires.
- nav2_doctor stayed quiet on 40 of 40 healthy runs (45/60/120 s), with 2% drops and jitter on every stream.
- Wilson intervals assume independent runs; they are not independent (same tools, same scenarios), so read them as
  optimistic. The limits above still apply: synthetic inputs written by the tool author, simulation only, no real
  robots, not a ranking of the tools.

### Addendum 2026-11-29: armdoc drop-rate study rules (declared before it was run)

A small measurement-only study of one question: at what message-drop probability does armdoc start raising
`NOISY_JOINTS` on healthy controls. No tool, scenario, threshold or existing result file is changed; output goes to new
files `results/armdoc_drops.json` and `results/armdoc_drops.md`, produced by the new `doctorbench/armdoc_drops.py`.

- Settings: exactly the seeded-run settings (`doctorbench/seeded.py`): armdoc 50 Hz, arrival jitter uniform(0, 0.2
  period), position sigma 0.0005 rad, velocity 0.01 rad/s, effort 0.1 N*m, default armdoc `Config`, 0.5 s reports.
  Only the drop probability changes: 0, 0.0025, 0.005, 0.01, 0.02.
- Runs: 60 s simulated, 20 seeds (0..19) per drop rate and condition. The same seed gives the same noise and jitter and
  the same drop random draws at every drop rate (a message dropped at 0.25% is also dropped at all higher rates), so
  the rates are directly comparable and the counts cannot fall as the rate rises except through the tool's behaviour.
- Alarm threshold / false-positive run: any WARN or ERROR finding in any report at `t >= 2.0` s (the same scoring
  function `score_scenario` as the healthy controls). The study reports runs with a false positive over runs, a Wilson
  95% interval, which codes appeared, and the number of messages dropped.
- Stationary vs moving: drops in this harness remove a whole `joint_states` message (all joints at once), so a drop
  cannot hit one joint only. The cheap, honest version is two conditions: `moving` (the existing healthy sine
  trajectory on all three joints) and `stationary` (all three joints held at constant positions, same noise, jitter and
  drops). A mixed stationary/moving arm and per-joint drops are not run.
- No parameter, rule or condition change after seeing results; the output is kept as produced.

## Drop-rate study results

Healthy `armdoc` runs with a false positive, out of 20, 60 s each, synthetic inputs. Before: `results/armdoc_drops.md`
(**pre-0.6.4**). After: `results/armdoc_drops_after.md` (with the dropped-message fix released in armdoc 0.6.4; the
file does not record the armdoc commit). Running the study again on armdoc 0.6.4 (commit `f7cf656`) gave the same table
as the after file.

| Condition | Drop probability | Before (pre-0.6.4) | After |
|---|---|---|---|
| moving | 0% | 0/20 | 0/20 |
| moving | 0.25%, 0.5%, 1%, 2% (each) | 20/20 (`NOISY_JOINTS`) | 0/20 |
| stationary | 0% to 2% (each of the five rates) | 0/20 | 0/20 |

## Blind-spot map (2026-12-24, `results/blindspot.md`, `results/blindspot.json`)

**Synthetic scenarios, author-written.** `python3 -m doctorbench blindspot --md results/blindspot.md --json results/blindspot.json` runs every doctor the bench can run offline (`nav2_doctor`, `armdoc`) on every fault scenario (14, 20 seeds each, the seeded harness unchanged) and prints a fault x doctor matrix: flagged seeds, median time-to-detect, a column for "any doctor", the list of faults nobody flags, and a per-doctor rate with Wilson 95% intervals. The JSON is the shared envelope (`schema_version` 1, `BLIND_SPOT` and `CROSS_DOMAIN_FLAG` findings) plus the full matrix. Every fault scenario now has a `fault_id` (`armchaos.<model>` or `nav2fi.hang|mute.<target>`; `mute` is a single-stream silence written for this bench, `hang` is what `nav2_fault_inject` does to a node).

Rules: the doctor of the scenario's own domain must show the expected code (the normal hit rule); the other doctor sees a fault-free stream of its own domain and counts only if it raises a new WARN/ERROR in the fault window. A cell is YES at 10 of 20 seeds. Result of the one run: no fault is unflagged (0 of 14), and no doctor flags anything outside its own domain (0 of 14 cross cells), so the map has no blind spot and no cross-domain hit. That is because every scenario was written for a doctor that has a check for it, not evidence that nothing is missed; the map shows blind spots only once scenarios exist for faults no doctor was written for (for example `slam_doctor` and `percept_doctor` have no offline adapter here, and the `scenarios_goal_stall.yaml` faults are not run seeded). Pooled run intervals are optimistic (runs are not independent).

### Addendum: goal-stall scenarios (`scenarios_goal_stall.yaml`)

Four synthetic scenarios for armdoc's `STALL_THEN_SUCCEEDED` (a goal that ends SUCCEEDED while tracking error sat above 1.0 rad), written before the first run: two stalls (5 s and 1 s at 4.3 rad) and two controls (a normal 0.63 rad move, and a 0.3 s blip). Same hit rule as above. Result (`results/goal_stall.md`): 2 of 2 stalls detected, 0 of 2 controls alarmed. These are made-up error curves shaped after the UR3 traces, so this checks the rule's logic only; it does not show how the rule behaves on real robot data, and the 1.0 rad threshold was set from the same traces the curves imitate.

```bash
python3 -m doctorbench run --scenarios scenarios_goal_stall.yaml --out results/goal_stall.json --md results/goal_stall.md --nav2-doctor ../nav2_doctor --armdoc ../armdoc --armchaos ../armchaos
```

## Baseline: plain `/diagnostics` threshold alerts

**All scenarios are synthetic** and written by the tools' author. `python3 -m doctorbench baseline --md out/baseline.md` runs the doctors and a baseline on the same seeded streams. The baseline ([doctorbench/baseline.py](doctorbench/baseline.py)) is what stock diagnostics give without a doctor: a rate check per stream (5 s window, 10% tolerance), position, velocity and effort limits per joint, and a 5 s stamp-delay limit, modelled on `diagnostic_updater` defaults (the package itself is not run). Because the codes differ, both sides are scored by one rule: detected means any new WARN or ERROR in the fault window, whether or not it names the cause, and any WARN or ERROR on a healthy run is a false alarm. The hit rule above is not changed. No comparison results are saved yet.

## Tested on

Only what was actually run (dates are when):
- 2026-12-19: the unit tests (`python3 -m pytest -q`), 27 pass, Python 3.10 on Ubuntu 22.04, no ROS simulation. Results described elsewhere in this README were produced by the author earlier and were not rerun on this date.

## Works well with

| Repo | How |
|---|---|
| [nav2_doctor](https://github.com/darshmenon/nav2_doctor) | scored |
| [armdoc](https://github.com/darshmenon/armdoc) | scored |
| [armchaos](https://github.com/darshmenon/armchaos) | fault ideas |
| [ros2-doctor-tools](https://github.com/darshmenon/ros2-doctor-tools) | uses or checks this repo |

More robotics tools and stacks: [github.com/darshmenon](https://github.com/darshmenon?tab=repositories). If this helps you, a star on the repos you use is appreciated.

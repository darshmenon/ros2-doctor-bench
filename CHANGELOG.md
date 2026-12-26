# Changelog

## Unreleased
- `baseline` command: the doctors against plain `/diagnostics` threshold alerts on the same seeded, synthetic scenarios, scored by one code-agnostic rule.
- The seeded harness now applies `fault.rates` (it ignored slowed streams before).
- `lock` and `verify` commands: pass criteria of every scenario written to a file and hashed with run_hygiene before a run.
- Degraded-rate nav2 scenarios (`scenarios_degraded_rate.yaml`, `fault.rates`), synthetic.
- `blindspot` command: every doctor on every fault scenario, matrix with time-to-detect, unflagged faults, Wilson intervals, markdown and shared JSON envelope. `fault_id` added to every fault scenario.
- README says at the top that the seeded results are the headline and the single-seed run is small.
- Test that every `scenarios*.yaml` loads and that scenario ids are unique across all three files.
- CHANGELOG added.

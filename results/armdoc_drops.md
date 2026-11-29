## armdoc NOISY_JOINTS false positives vs message-drop probability (healthy, 60 s, 20 seeds)

False-positive run = any WARN/ERROR at t >= 2.0 s. Synthetic inputs written by the tool author; drops remove whole messages (all joints).

| Condition | Drop p | FP runs | FP rate (Wilson 95% CI) | Codes (runs) |
|---|---|---|---|---|
| moving | 0.00% | 0/20 | 0% (0-16%) | - |
| moving | 0.25% | 20/20 | 100% (84-100%) | NOISY_JOINTS (20) |
| moving | 0.50% | 20/20 | 100% (84-100%) | NOISY_JOINTS (20) |
| moving | 1.00% | 20/20 | 100% (84-100%) | NOISY_JOINTS (20) |
| moving | 2.00% | 20/20 | 100% (84-100%) | NOISY_JOINTS (20) |
| stationary | 0.00% | 0/20 | 0% (0-16%) | - |
| stationary | 0.25% | 0/20 | 0% (0-16%) | - |
| stationary | 0.50% | 0/20 | 0% (0-16%) | - |
| stationary | 1.00% | 0/20 | 0% (0-16%) | - |
| stationary | 2.00% | 0/20 | 0% (0-16%) | - |

# CrossLoco Local Module Reproduction

## Scope

This directory reproduces CPU-testable building blocks from `CrossLoco: Human Motion Driven Control of Legged Robots via Guided Unsupervised Reinforcement Learning` (ICLR 2024).

It does **not** claim a complete reproduction of the Aliengo/Isaac Gym experiments or sim-to-real validation. The paper has no real-robot experiment, and the official CrossLoco code, LaFAN1 preprocessing, and Aliengo environment are not yet confirmed in the local archive.

## Local Phase Goal

Validate the interfaces before spending GPU-server time:

```text
human feature construction
-> R2H / H2R mapper shapes
-> robot -> human -> robot cycle
-> correspondence reward
-> root / torque / joint-limit reward composition
-> CPU unit tests
```

## Paper-aligned Interfaces

| Item | Paper-reported setting | Local status |
|---|---:|---|
| Human pose | 23 dimensions | Implemented |
| Robot pose | 17 dimensions | Implemented |
| Robot state | 47 dimensions | Implemented |
| Human feature | 188 dimensions | Implemented with explicit 47-dimensional auxiliary block |
| Human future frames | 1 / 2 / 10 / 30 | Implemented as four ordered samples |
| Robot action | 12 dimensions for Aliengo | Interface only; Go2 remapping deferred |
| Network | 3 hidden layers, width 512 | Implemented |
| Policy/critic activation | ELU | Policy implemented; critic deferred until PPO stage |
| Mapper activation | ReLU | Implemented |
| Reward weights | `[1.0, 1.0, 0.0001, 5.0]` | Implemented |

The paper record gives the 188-dimensional feature total but does not fully specify every concatenated field in the local PDF notes. The final 47-dimensional block is explicit `auxiliary_features`, rather than silently inventing an incompatible LaFAN1 preprocessing rule. It must be replaced after official code or preprocessing details are verified.

## Files

- `src/crossloco_cpu.py`: CPU-testable feature, mapper, policy, cycle and reward functions.
- `tests/test_crossloco_cpu.py`: Shape, reward ordering and weighting tests.
- `results/`: Small text, JSON or CSV summaries only.
- `改动记录.md`: Every implementation change, rationale, result and limitation.

## Run Tests

```bash
python -m unittest discover -s tests -v
```

## Later GPU Phase

Do not start a server training job until this local phase passes. The intended Isaac Lab/Go2 comparison is:

```text
A. No human-motion prior
B. Root tracking only
C. R2H only
D. R2H + H2R cycle consistency
```

Use identical robot task, PPO configuration, training steps, seeds, action clips and perturbation protocol. Record task success, momentary success, root tracking, diversity, joint-limit violations, torque peaks, recovery rate, inference latency, memory and failure categories.

## GitHub Archive Rule

This is a temporary local working directory. Commit source, tests, README, change log, configuration, compact results and environment notes to the private repository:

`https://github.com/Epigone-of-Hestia/embodied-rl-reproductions`

Never commit PDFs, raw LaFAN1 data, Isaac cache, checkpoints, credentials, SSH keys or full TensorBoard logs. Delete this local directory only after the remote branch, commit ID and file list are verified.

## Local Environment Note

The local CPU test environment currently has PyTorch `2.3.1+cpu` and NumPy `2.4.4`. Tests pass, but PyTorch emits a NumPy 1.x/2.x binary compatibility warning during tensor execution. Do not treat this CPU-only environment as the future Isaac Lab environment; re-run the tests in the server environment before GPU training.

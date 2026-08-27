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
| Human feature | 188 dimensions | Author-issue block schema: 4 future blocks × 47 dimensions; experiment assumptions documented |
| Human future frames | 1 / 2 / 10 / 30 | Implemented as strict future windows; tail frames are rejected, never padded |
| Robot action | 12 dimensions for Aliengo | Interface only; Go2 remapping deferred |
| Network | 3 hidden layers, width 512 | Implemented |
| Policy/critic activation | ELU | Policy implemented; critic deferred until PPO stage |
| Mapper activation | ReLU | Implemented |
| Reward weights | `[1.0, 1.0, 0.0001, 5.0]` | Implemented |

A public author response provides the block-level `4 × 47 = 188` structure: each future block contains root height 1, root orientation 4, root velocity 6, joint position 18 and joint velocity 18. The local adapter implements that block layout and documents its experiment-defined joint ordering, coordinates and normalization in `docs/crossloco/SCHEMA.md`. Those unresolved conventions mean this is an auditable module-level implementation, not an index-level paper-equivalent LaFAN1 adapter.

## Files

- `src/crossloco_cpu.py`: CPU-testable feature, mapper, policy, cycle and reward functions.
- `tests/test_crossloco_cpu.py`: Shape, reward ordering and weighting tests.
- `results/`: Small text, JSON or CSV summaries only.
- `改动记录.md`: Every implementation change, rationale, result and limitation.

## Run Tests

```bash
python -m unittest discover -s tests -v
```

## Tonight's Server Sequence

```text
A CPU contract
-> server environment/GPU check
-> B official Go2 smoke (16 env, 1 iteration, seed 42, headless)
-> preflight metadata
-> stop C/D if the human schema remains unverified
-> only run C/D after a verified adapter exists
```

Generate a preflight report on the server with:

```bash
python scripts/crossloco_preflight.py --config configs/crossloco/B_official_go2_smoke.yaml --output results/server_preflight.json
python scripts/run_official_go2_smoke.py --isaac-root /root/autodl-tmp/IsaacLab --output results/go2_smoke_command.json --dry-run
```

The smoke wrapper only emits a command and metadata. It does not claim to run Isaac Lab locally. The actual command must be checked against the server's Isaac Lab checkout and existing GuidedRL launcher before execution.

Do not start a CrossLoco PPO training job while `SCHEMA.md` remains unverified. The current `auxiliary_features` block is a shape-test placeholder, not an official LaFAN1 adapter.

## Later GPU Phase

Do not start a server training job until this local phase passes. The intended Isaac Lab/Go2 comparison is:

```text
A. No human-motion prior
B. Root tracking only
C. R2H only
D. R2H + H2R cycle consistency
```

Use identical robot task, PPO configuration, training steps, seeds, action clips and perturbation protocol. Record task success, momentary success, root tracking, diversity, joint-limit violations, torque peaks, recovery rate, inference latency, memory and failure categories.

## Completed Module Study

The current module study used deterministic synthetic motion, a fixed seed and 120 optimization steps to verify the author-issue block schema and cycle-training loop.

| Variant | Input | Initial loss | Final loss | Final correspondence reward | Interpretation |
|---|---|---:|---:|---:|---|
| Full future | Four future 47-dimensional blocks | 0.222538 | 0.00002315 | 0.999574 | Module loop converged |
| No future | Current 47-dimensional block repeated to preserve input width | 0.221935 | 0.00002403 | 0.999574 | Active-change control also converged |

Both variants passed finite-value checks and checkpoint save/load verification. The full-future loss was slightly lower in this synthetic study, but this is not evidence that future human motion improves Go2 locomotion. It only proves that both paths are executable under fixed toy conditions.

See `results/module_study_manifest.json` for hashes, dimensions, fixed conditions and evidence boundaries.

## GitHub Archive Rule

This is a temporary local working directory. Commit source, tests, README, change log, configuration, compact results and environment notes to the private repository:

`https://github.com/Epigone-of-Hestia/embodied-rl-reproductions`

Never commit PDFs, raw LaFAN1 data, Isaac cache, checkpoints, credentials, SSH keys or full TensorBoard logs. Delete this local directory only after the remote branch, commit ID and file list are verified.

## Local Environment Note

The local CPU test environment currently has PyTorch `2.3.1+cpu` and NumPy `2.4.4`. Tests pass, but PyTorch emits a NumPy 1.x/2.x binary compatibility warning during tensor execution. Do not treat this CPU-only environment as the future Isaac Lab environment; re-run the tests in the server environment before GPU training.

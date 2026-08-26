# CrossLoco Feature Schema Contract

## Evidence status

This contract separates what the paper explicitly reports from what still needs
verification. It is a preflight guard, not an invented LaFAN1 preprocessing spec.

| Field | Paper evidence | Shape | Status |
|---|---|---:|---|
| `human_pose` | Human pose representation | `23` | confirmed dimension; units/coordinates unverified |
| `robot_pose` | Robot pose representation | `17` | confirmed dimension; coordinates unverified |
| `robot_state` | Pose, root velocity, joint velocity, previous action | `47` | dimension and components strongly supported; exact ordering unverified |
| `human_feature` | Human pose, root velocity and joint velocity at future offsets | `188` | total dimension confirmed; field layout unverified |
| `future_offsets` | Future frames 1, 2, 10, 30 | `[1, 2, 10, 30]` | confirmed offsets; frame rate and boundary policy unverified |
| `feature_units` | Not specified in paper record | n/a | unverified |
| `coordinate_frame` | Not specified in paper record | n/a | unverified |
| `LaFAN1_adapter` | Dataset named in paper | n/a | unverified; do not use for training |

A useful but unverified arithmetic clue is `188 = 4 * 47`. It may indicate four
47-dimensional temporal blocks, but the paper does not provide enough detail to
make that implementation claim. The CPU module therefore keeps its auxiliary
block explicit and does not call it an official feature layout.

## Runtime rules

- `schema_version: crossloco-human-feature-v0-unverified` is valid only for
  shape/forward contract tests.
- Any CrossLoco training configuration must set `schema_status: verified`.
- A preflight with `schema_status: unverified` must fail before PPO or simulator
  training starts.
- No zero, random, or `auxiliary_features` placeholder may be passed as a
  substitute for the paper's human feature during training.
- A verified adapter must declare source revision, units, coordinate frame,
  sampling rate, offset boundary behavior, normalization statistics and exact
  concatenation order.

## Required verified adapter interface

```text
schema_version: crossloco-human-feature-v1
schema_status: verified
source: <dataset or preprocessing revision>
feature_dim: 188
future_offsets: [1, 2, 10, 30]
frame_rate_hz: <number>
coordinate_frame: <name>
units: <documented units>
boundary_policy: <reject or documented padding>
normalization: <documented statistics>
concatenation_order: <explicit list>
```

Until these fields are verified, only configuration A (CPU contract) and
configuration B (official Go2 environment smoke test) are allowed.

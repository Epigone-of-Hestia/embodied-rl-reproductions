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

## Author issue clarification and experiment schema

A public author response on the CrossLoco repository clarifies the block-level
arithmetic as four future offsets, each with 47 fields:

```text
47 = root height 1 + root orientation 4 + root velocity 6
   + joint position 18 + joint velocity 18
188 = 4 * 47 at offsets [1, 2, 10, 30]
```

The reproduction implements this **block-level author-issue schema**. It is not
an index-level paper-equivalent schema: the author did not provide joint names,
joint ordering, axis selection, coordinate frames, velocity reference frames,
normalization, exact LaFAN1 clips, or a complete `human_dataset.py` release.
The local adapter uses an explicit experiment-defined joint ordering and does
not call synthetic or future experimental data an official CrossLoco feature.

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

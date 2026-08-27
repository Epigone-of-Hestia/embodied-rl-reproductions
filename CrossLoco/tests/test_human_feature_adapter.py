from __future__ import annotations

import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from human_feature_adapter import (
    BLOCK_DIM,
    HUMAN_FEATURE_DIM,
    FeatureSchema,
    FeatureSchemaError,
    build_feature_windows,
    enforce_quaternion_continuity,
    make_synthetic_motion,
)


class HumanFeatureAdapterTest(unittest.TestCase):
    def test_feature_shape_and_future_offsets(self) -> None:
        sequence = make_synthetic_motion(frames=64)
        schema = FeatureSchema()
        feature, pose = build_feature_windows(sequence, schema)
        self.assertEqual(feature.shape, (34, HUMAN_FEATURE_DIM))
        self.assertEqual(pose.shape, (34, 23))
        self.assertEqual(HUMAN_FEATURE_DIM, 4 * BLOCK_DIM)
        self.assertTrue(torch.isfinite(feature).all())

    def test_short_sequence_is_rejected(self) -> None:
        with self.assertRaisesRegex(FeatureSchemaError, "largest future offset"):
            make_synthetic_motion(frames=30)

    def test_quaternion_continuity_flips_sign(self) -> None:
        quaternion = torch.tensor([[1.0, 0.0, 0.0, 0.0], [-1.0, 0.0, 0.0, 0.0]])
        continuous = enforce_quaternion_continuity(quaternion)
        self.assertGreater(torch.dot(continuous[0], continuous[1]), 0.0)
        self.assertTrue(torch.allclose(continuous.norm(dim=-1), torch.ones(2)))

    def test_nan_is_rejected(self) -> None:
        sequence = make_synthetic_motion(frames=64)
        invalid = sequence.__class__(
            sequence.root_height,
            sequence.root_orientation,
            sequence.root_velocity,
            torch.full_like(sequence.joint_position, float("nan")),
            sequence.joint_velocity,
        )
        with self.assertRaisesRegex(FeatureSchemaError, "NaN"):
            build_feature_windows(invalid, FeatureSchema())


if __name__ == "__main__":
    unittest.main()

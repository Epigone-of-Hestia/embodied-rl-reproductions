from __future__ import annotations

import sys
import unittest
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from crossloco_cpu import (
    HumanToRobotMapper,
    RobotPolicy,
    RobotToHumanMapper,
    SPEC,
    build_human_feature,
    correspondence_reward,
    cycle_reconstruct,
    root_tracking_reward,
    total_reward,
)


def make_human_feature(batch: int = 4) -> torch.Tensor:
    return build_human_feature(
        current_pose=torch.randn(batch, SPEC.human_pose_dim),
        future_poses=torch.randn(batch, 4, SPEC.human_pose_dim),
        root_velocity=torch.randn(batch, 3),
        joint_velocity=torch.randn(batch, SPEC.human_pose_dim),
        auxiliary_features=torch.randn(batch, 47),
    )


class CrossLocoCpuTest(unittest.TestCase):
    def test_human_feature_has_reported_dimension(self) -> None:
        feature = make_human_feature()
        self.assertEqual(feature.shape, (4, SPEC.human_feature_dim))

    def test_human_feature_rejects_wrong_future_frame_count(self) -> None:
        with self.assertRaisesRegex(ValueError, "future_poses"):
            build_human_feature(
                current_pose=torch.randn(2, SPEC.human_pose_dim),
                future_poses=torch.randn(2, 3, SPEC.human_pose_dim),
                root_velocity=torch.randn(2, 3),
                joint_velocity=torch.randn(2, SPEC.human_pose_dim),
                auxiliary_features=torch.randn(2, 47),
            )

    def test_human_feature_rejects_unverified_offsets(self) -> None:
        with self.assertRaisesRegex(ValueError, "future_offsets"):
            build_human_feature(
                current_pose=torch.randn(2, SPEC.human_pose_dim),
                future_poses=torch.randn(2, 4, SPEC.human_pose_dim),
                root_velocity=torch.randn(2, 3),
                joint_velocity=torch.randn(2, SPEC.human_pose_dim),
                auxiliary_features=torch.randn(2, 47),
                future_offsets=(1, 2, 3, 4),
            )

    def test_mapper_and_policy_shapes(self) -> None:
        batch = 3
        r2h = RobotToHumanMapper()
        h2r = HumanToRobotMapper()
        policy = RobotPolicy()
        robot_pose = torch.randn(batch, SPEC.robot_pose_dim)
        human_reconstruction, robot_reconstruction = cycle_reconstruct(robot_pose, r2h, h2r)
        action = policy(
            torch.cat([torch.randn(batch, SPEC.robot_state_dim), make_human_feature(batch)], dim=-1)
        )
        self.assertEqual(human_reconstruction.shape, (batch, SPEC.human_pose_dim))
        self.assertEqual(robot_reconstruction.shape, (batch, SPEC.robot_pose_dim))
        self.assertEqual(action.shape, (batch, SPEC.robot_action_dim))

    def test_correspondence_reward_prefers_exact_reconstruction(self) -> None:
        human_pose = torch.randn(4, SPEC.human_pose_dim)
        robot_pose = torch.randn(4, SPEC.robot_pose_dim)
        perfect = correspondence_reward(human_pose, human_pose, robot_pose, robot_pose)
        poor = correspondence_reward(human_pose, human_pose + 2.0, robot_pose, robot_pose + 2.0)
        self.assertTrue(torch.all(perfect > poor))
        self.assertTrue(torch.all(perfect <= 1.0))
        self.assertTrue(torch.all(perfect > 0.99))

    def test_correspondence_reward_uses_squared_l2_sum(self) -> None:
        human_pose = torch.zeros(1, SPEC.human_pose_dim)
        robot_pose = torch.zeros(1, SPEC.robot_pose_dim)
        reconstructed_human = torch.zeros_like(human_pose)
        reconstructed_robot = torch.zeros_like(robot_pose)
        reconstructed_human[0, 0] = 1.0
        reconstructed_robot[0, 0] = 2.0
        reward = correspondence_reward(
            human_pose, reconstructed_human, robot_pose, reconstructed_robot
        )
        self.assertTrue(torch.allclose(reward, torch.exp(torch.tensor([-5.0]))))

    def test_total_reward_matches_reported_weighting(self) -> None:
        correspondence = torch.tensor([0.5])
        root = torch.tensor([0.25])
        torque = torch.tensor([-10.0])
        limit = torch.tensor([-0.1])
        reward = total_reward(correspondence, root, torque, limit)
        expected = torch.tensor([0.5 + 0.25 - 0.001 - 0.5])
        self.assertTrue(torch.allclose(reward, expected))

    def test_root_tracking_reward_is_monotonic(self) -> None:
        rewards = root_tracking_reward(torch.tensor([0.0, 1.0, 2.0]))
        self.assertGreater(rewards[0], rewards[1])
        self.assertGreater(rewards[1], rewards[2])


if __name__ == "__main__":
    unittest.main()

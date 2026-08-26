"""CPU-testable CrossLoco building blocks.

This is a local module reproduction of the paper's interfaces, not a claim of
full Aliengo/Isaac Gym reproduction. It keeps the paper's reported dimensions
and reward decomposition while leaving the robot simulator out of scope.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import Tensor, nn


@dataclass(frozen=True)
class CrossLocoSpec:
    human_pose_dim: int = 23
    robot_pose_dim: int = 17
    robot_state_dim: int = 47
    human_feature_dim: int = 188
    robot_action_dim: int = 12


SPEC = CrossLocoSpec()


class MLP(nn.Module):
    """Three-hidden-layer mapper/policy matching the reported 512 width."""

    def __init__(self, input_dim: int, output_dim: int, activation: type[nn.Module]) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 512),
            activation(),
            nn.Linear(512, 512),
            activation(),
            nn.Linear(512, 512),
            activation(),
            nn.Linear(512, output_dim),
        )

    def forward(self, x: Tensor) -> Tensor:
        return self.net(x)


class RobotToHumanMapper(MLP):
    def __init__(self, spec: CrossLocoSpec = SPEC) -> None:
        super().__init__(spec.robot_pose_dim, spec.human_pose_dim, nn.ReLU)


class HumanToRobotMapper(MLP):
    def __init__(self, spec: CrossLocoSpec = SPEC) -> None:
        super().__init__(spec.human_pose_dim, spec.robot_pose_dim, nn.ReLU)


class RobotPolicy(MLP):
    def __init__(self, spec: CrossLocoSpec = SPEC) -> None:
        super().__init__(spec.robot_state_dim + spec.human_feature_dim, spec.robot_action_dim, nn.ELU)


def build_human_feature(
    current_pose: Tensor,
    future_poses: Tensor,
    root_velocity: Tensor,
    joint_velocity: Tensor,
    auxiliary_features: Tensor,
    spec: CrossLocoSpec = SPEC,
    *,
    future_offsets: tuple[int, int, int, int] = (1, 2, 10, 30),
) -> Tensor:
    """Build and validate a fixed-size human motion feature.

    The paper reports a 188-dimensional feature containing human pose, root
    velocity and joint velocity information at future offsets 1/2/10/30. The
    exact preprocessing concatenation is not fully specified, so the remaining
    representation is kept as an explicit auxiliary block for shape-only tests.
    It must not be used as a training adapter until the schema is verified.

    ``future_poses`` stores the paper's 1/2/10/30-frame samples in order.
    """
    if tuple(future_offsets) != (1, 2, 10, 30):
        raise ValueError("future_offsets must be the paper's [1, 2, 10, 30] frame offsets")
    if current_pose.ndim != 2 or current_pose.shape[-1] != spec.human_pose_dim:
        raise ValueError(f"current_pose must have shape [B, {spec.human_pose_dim}]")
    if future_poses.ndim != 3 or future_poses.shape[1:] != (4, spec.human_pose_dim):
        raise ValueError(
            f"future_poses must have shape [B, 4, {spec.human_pose_dim}]"
        )
    if root_velocity.ndim != 2 or root_velocity.shape[-1] != 3:
        raise ValueError("root_velocity must have shape [B, 3]")
    if joint_velocity.ndim != 2 or joint_velocity.shape[-1] != spec.human_pose_dim:
        raise ValueError(
            f"joint_velocity must have shape [B, {spec.human_pose_dim}]")
    if auxiliary_features.ndim != 2 or auxiliary_features.shape[-1] != 47:
        raise ValueError("auxiliary_features must have shape [B, 47]")
    batch = current_pose.shape[0]
    tensors = (future_poses, root_velocity, joint_velocity, auxiliary_features)
    if any(t.shape[0] != batch for t in tensors):
        raise ValueError("all feature components must have the same batch size")
    feature = torch.cat(
        [current_pose, future_poses.flatten(start_dim=1), root_velocity, joint_velocity, auxiliary_features],
        dim=-1,
    )
    if feature.shape[-1] != spec.human_feature_dim:
        raise AssertionError(f"unexpected feature dimension: {feature.shape[-1]}")
    return feature


def correspondence_reward(
    human_pose: Tensor,
    reconstructed_human_pose: Tensor,
    robot_pose: Tensor,
    reconstructed_robot_pose: Tensor,
    *,
    eps: float = 1e-8,
) -> Tensor:
    """Compute the cycle-consistency correspondence reward."""
    if human_pose.shape != reconstructed_human_pose.shape:
        raise ValueError("human pose tensors must have matching shapes")
    if robot_pose.shape != reconstructed_robot_pose.shape:
        raise ValueError("robot pose tensors must have matching shapes")
    # Eq. 8 uses squared L2 norms; do not average over feature dimensions.
    human_error = (human_pose - reconstructed_human_pose).pow(2).sum(dim=-1)
    robot_error = (robot_pose - reconstructed_robot_pose).pow(2).sum(dim=-1)
    return torch.exp(-(human_error + robot_error).clamp_min(eps))


def root_tracking_reward(root_error: Tensor) -> Tensor:
    """Reward small root-motion tracking error."""
    return torch.exp(-root_error.clamp_min(0.0))


def total_reward(
    correspondence: Tensor,
    root_tracking: Tensor,
    torque_penalty: Tensor,
    joint_limit_penalty: Tensor,
    *,
    weights: tuple[float, float, float, float] = (1.0, 1.0, 0.0001, 5.0),
) -> Tensor:
    """Combine the four reported CrossLoco reward terms."""
    if not (correspondence.shape == root_tracking.shape == torque_penalty.shape == joint_limit_penalty.shape):
        raise ValueError("all reward terms must have matching shapes")
    w_cpd, w_root, w_tor, w_lim = weights
    return (
        w_cpd * correspondence
        + w_root * root_tracking
        + w_tor * torque_penalty
        + w_lim * joint_limit_penalty
    )


def cycle_reconstruct(
    robot_pose: Tensor,
    r2h: RobotToHumanMapper,
    h2r: HumanToRobotMapper,
) -> tuple[Tensor, Tensor]:
    """Run robot -> human -> robot and return both reconstructions."""
    human_reconstruction = r2h(robot_pose)
    robot_reconstruction = h2r(human_reconstruction)
    return human_reconstruction, robot_reconstruction

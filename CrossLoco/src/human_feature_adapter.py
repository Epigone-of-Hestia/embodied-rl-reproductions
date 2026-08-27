"""Auditable 4x47 human-feature adapter for the CrossLoco module study.

The 47-dimensional block decomposition comes from an author response on the
public CrossLoco repository. Joint ordering, coordinates, units and
normalization remain experiment assumptions and are deliberately versioned.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import Tensor


FUTURE_OFFSETS = (1, 2, 10, 30)
BLOCK_DIM = 47
HUMAN_FEATURE_DIM = len(FUTURE_OFFSETS) * BLOCK_DIM
POSE_DIM = 23
JOINT_DIM = 18


class FeatureSchemaError(ValueError):
    """Raised when input data violates the declared experiment schema."""


@dataclass(frozen=True)
class FeatureSchema:
    version: str = "crossloco-author-issue-block-v1-experiment"
    source: str = "CrossLoco public issue block-level clarification"
    status: str = "experiment_assumption"
    frame_rate_hz: float = 30.0
    future_offsets: tuple[int, int, int, int] = FUTURE_OFFSETS
    joint_order: str = "experiment-defined-18dof"
    coordinate_frame: str = "experiment-defined"
    normalization: str = "none"


@dataclass(frozen=True)
class HumanMotionSequence:
    """Time-major human motion fields used by the module study.

    Shapes are `[T, 1]`, `[T, 4]`, `[T, 6]`, `[T, 18]`, and `[T, 18]`.
    Root orientation is a unit quaternion in an explicitly experiment-defined
    coordinate frame. Root velocity concatenates linear and angular velocity.
    """

    root_height: Tensor
    root_orientation: Tensor
    root_velocity: Tensor
    joint_position: Tensor
    joint_velocity: Tensor

    def validate(self, schema: FeatureSchema) -> int:
        tensors = (
            ("root_height", self.root_height, 1),
            ("root_orientation", self.root_orientation, 4),
            ("root_velocity", self.root_velocity, 6),
            ("joint_position", self.joint_position, JOINT_DIM),
            ("joint_velocity", self.joint_velocity, JOINT_DIM),
        )
        lengths = set()
        for name, tensor, width in tensors:
            if tensor.ndim != 2 or tensor.shape[-1] != width:
                raise FeatureSchemaError(f"{name} must have shape [T, {width}]")
            if not torch.isfinite(tensor).all():
                raise FeatureSchemaError(f"{name} contains NaN or Inf")
            lengths.add(tensor.shape[0])
        if len(lengths) != 1:
            raise FeatureSchemaError("all human motion fields must share a sequence length")
        quaternion_norm = self.root_orientation.norm(dim=-1)
        if not torch.allclose(quaternion_norm, torch.ones_like(quaternion_norm), atol=1e-4):
            raise FeatureSchemaError("root_orientation must contain unit quaternions")
        if self.root_orientation.shape[0] <= max(schema.future_offsets):
            raise FeatureSchemaError("sequence is shorter than the largest future offset")
        return lengths.pop()

    def pose(self) -> Tensor:
        return torch.cat([self.root_height, self.root_orientation, self.joint_position], dim=-1)

    def block(self) -> Tensor:
        return torch.cat(
            [
                self.root_height,
                self.root_orientation,
                self.root_velocity,
                self.joint_position,
                self.joint_velocity,
            ],
            dim=-1,
        )


def enforce_quaternion_continuity(quaternion: Tensor) -> Tensor:
    """Flip quaternion signs so adjacent samples stay on the same hemisphere."""
    if quaternion.ndim != 2 or quaternion.shape[-1] != 4:
        raise FeatureSchemaError("quaternion must have shape [T, 4]")
    result = torch.nn.functional.normalize(quaternion.clone(), dim=-1)
    for index in range(1, result.shape[0]):
        if torch.dot(result[index - 1], result[index]) < 0:
            result[index] = -result[index]
    return result


def finite_difference(values: Tensor, frame_rate_hz: float) -> Tensor:
    """Compute first-order velocity with a copied first frame boundary value."""
    if values.ndim != 2:
        raise FeatureSchemaError("values must have shape [T, D]")
    if values.shape[0] < 2:
        raise FeatureSchemaError("at least two frames are required for finite difference")
    velocity = torch.empty_like(values)
    velocity[1:] = (values[1:] - values[:-1]) * frame_rate_hz
    velocity[0] = velocity[1]
    return velocity


def build_feature_windows(sequence: HumanMotionSequence, schema: FeatureSchema) -> tuple[Tensor, Tensor]:
    """Return `[T-max_offset, 188]` features and matching `[T-max_offset, 23]` poses.

    No padding is used. Tail frames without all future references are rejected
    from the returned dataset so feature timing remains explicit.
    """
    length = sequence.validate(schema)
    block = sequence.block()
    if block.shape[-1] != BLOCK_DIM:
        raise AssertionError(f"unexpected block dimension: {block.shape[-1]}")
    valid_length = length - max(schema.future_offsets)
    feature = torch.cat([block[offset : offset + valid_length] for offset in schema.future_offsets], dim=-1)
    pose = sequence.pose()[:valid_length]
    if feature.shape != (valid_length, HUMAN_FEATURE_DIM):
        raise AssertionError(f"unexpected feature shape: {feature.shape}")
    if pose.shape[-1] != POSE_DIM:
        raise AssertionError(f"unexpected pose dimension: {pose.shape[-1]}")
    if not torch.isfinite(feature).all() or not torch.isfinite(pose).all():
        raise FeatureSchemaError("feature output contains NaN or Inf")
    return feature, pose


def make_synthetic_motion(
    frames: int = 96,
    frame_rate_hz: float = 30.0,
    device: torch.device | str = "cpu",
) -> HumanMotionSequence:
    """Generate deterministic smooth motion for adapter and mapper validation only."""
    if frames <= max(FUTURE_OFFSETS):
        raise FeatureSchemaError("synthetic sequence must exceed the largest future offset")
    time = torch.arange(frames, device=device, dtype=torch.float32) / frame_rate_hz
    root_height = (0.9 + 0.03 * torch.sin(2.0 * torch.pi * time)).unsqueeze(-1)
    yaw = 0.25 * torch.sin(0.6 * time)
    root_orientation = torch.stack(
        [torch.cos(yaw / 2), torch.zeros_like(yaw), torch.zeros_like(yaw), torch.sin(yaw / 2)], dim=-1
    )
    root_orientation = enforce_quaternion_continuity(root_orientation)
    joint_position = torch.stack(
        [0.35 * torch.sin((index + 1) * 0.17 * time) for index in range(JOINT_DIM)], dim=-1
    )
    linear_velocity = torch.stack(
        [0.4 * torch.cos(0.6 * time), 0.15 * torch.sin(0.4 * time), torch.zeros_like(time)], dim=-1
    )
    angular_velocity = torch.stack(
        [torch.zeros_like(time), torch.zeros_like(time), finite_difference(yaw.unsqueeze(-1), frame_rate_hz).squeeze(-1)],
        dim=-1,
    )
    root_velocity = torch.cat([linear_velocity, angular_velocity], dim=-1)
    joint_velocity = finite_difference(joint_position, frame_rate_hz)
    return HumanMotionSequence(root_height, root_orientation, root_velocity, joint_position, joint_velocity)

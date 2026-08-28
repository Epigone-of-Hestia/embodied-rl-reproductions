"""CPU-testable HIM estimator and HIO loss primitives.

The module follows the public HIMLoco interface at a fixed commit while
keeping simulator and Isaac Gym integration out of the local CPU stage.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
from torch import Tensor, nn
import torch.nn.functional as F


@dataclass(frozen=True)
class HIMSpec:
    one_step_obs_dim: int = 45
    history_frames: int = 6  # paper H=5 means o_{t-H:t}: six observations
    privileged_obs_dim: int = 238
    velocity_dim: int = 3
    latent_dim: int = 16
    action_dim: int = 12

    @property
    def actor_obs_dim(self) -> int:
        return self.one_step_obs_dim * self.history_frames

    @property
    def embedding_dim(self) -> int:
        return self.velocity_dim + self.latent_dim


SPEC = HIMSpec()


class MLP(nn.Module):
    def __init__(self, input_dim: int, hidden: tuple[int, ...], output_dim: int) -> None:
        super().__init__()
        layers: list[nn.Module] = []
        previous = input_dim
        for width in hidden:
            layers.extend([nn.Linear(previous, width), nn.ELU()])
            previous = width
        layers.append(nn.Linear(previous, output_dim))
        self.net = nn.Sequential(*layers)

    def forward(self, value: Tensor) -> Tensor:
        return self.net(value)


class HIMEstimator(nn.Module):
    """Estimate explicit velocity and implicit response latent from history."""

    def __init__(self, spec: HIMSpec = SPEC, prototype_count: int = 32) -> None:
        super().__init__()
        self.spec = spec
        self.prototype_count = prototype_count
        self.encoder = MLP(spec.actor_obs_dim, (128, 64), spec.velocity_dim + spec.latent_dim)
        self.target = MLP(spec.one_step_obs_dim, (128, 64), spec.latent_dim)
        self.prototypes = nn.Parameter(torch.randn(prototype_count, spec.latent_dim))

    def forward(self, actor_history: Tensor) -> tuple[Tensor, Tensor]:
        if actor_history.shape[-1] != self.spec.actor_obs_dim:
            raise ValueError(f"actor_history must end in {self.spec.actor_obs_dim}")
        output = self.encoder(actor_history)
        return output[..., : self.spec.velocity_dim], output[..., self.spec.velocity_dim :]

    def target_latent(self, successor_obs: Tensor) -> Tensor:
        if successor_obs.shape[-1] != self.spec.one_step_obs_dim:
            raise ValueError(f"successor_obs must end in {self.spec.one_step_obs_dim}")
        return self.target(successor_obs)

    def hio_loss(self, actor_history: Tensor, successor_obs: Tensor, target_velocity: Tensor) -> tuple[Tensor, Tensor, Tensor]:
        velocity, source_latent = self.forward(actor_history)
        target_latent = self.target_latent(successor_obs)
        if target_velocity.shape[-1] != self.spec.velocity_dim:
            raise ValueError(f"target_velocity must end in {self.spec.velocity_dim}")
        velocity_loss = F.mse_loss(velocity, target_velocity)
        source = F.normalize(source_latent, dim=-1)
        target = F.normalize(target_latent.detach(), dim=-1)
        prototypes = F.normalize(self.prototypes, dim=-1)
        source_logits = source @ prototypes.T
        target_logits = target @ prototypes.T
        source_assignment = target_logits.detach().softmax(dim=-1)
        target_assignment = source_logits.detach().softmax(dim=-1)
        swap_loss = -0.5 * (
            (source_assignment * source_logits.log_softmax(dim=-1)).sum(dim=-1).mean()
            + (target_assignment * target_logits.log_softmax(dim=-1)).sum(dim=-1).mean()
        )
        return velocity_loss + swap_loss, velocity_loss, swap_loss


def split_history(actor_obs: Tensor, spec: HIMSpec = SPEC) -> Tensor:
    """Return `[B, history_frames, one_step_obs_dim]` from flattened history."""
    if actor_obs.ndim != 2 or actor_obs.shape[-1] != spec.actor_obs_dim:
        raise ValueError(f"actor_obs must have shape [B, {spec.actor_obs_dim}]")
    return actor_obs.reshape(actor_obs.shape[0], spec.history_frames, spec.one_step_obs_dim)


def build_successor_target(next_critic_obs: Tensor, spec: HIMSpec = SPEC) -> tuple[Tensor, Tensor]:
    """Match the public code's successor target slices.

    The target combines successor actor-visible state indices 3:45 with the
    privileged successor base linear velocity at indices 45:48. Commands are
    intentionally excluded from the target, matching the current implementation.
    """
    if next_critic_obs.ndim != 2 or next_critic_obs.shape[-1] < 48:
        raise ValueError("next_critic_obs must have shape [B, >=48]")
    successor_obs = torch.cat([next_critic_obs[:, 3:45], next_critic_obs[:, 45:48]], dim=-1)
    velocity = next_critic_obs[:, 45:48]
    if successor_obs.shape[-1] != spec.one_step_obs_dim:
        raise AssertionError(f"unexpected successor target shape: {successor_obs.shape}")
    return successor_obs, velocity


def finite_and_shapes(*values: Tensor) -> bool:
    return all(torch.isfinite(value).all().item() for value in values)

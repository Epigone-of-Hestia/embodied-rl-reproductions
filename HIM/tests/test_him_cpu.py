from __future__ import annotations

import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from him_cpu import HIMEstimator, HIMSpec, SPEC, build_successor_target, finite_and_shapes, split_history


class HIMCpuTest(unittest.TestCase):
    def test_spec_dimensions_match_public_code_contract(self) -> None:
        self.assertEqual(SPEC.actor_obs_dim, 270)
        self.assertEqual(SPEC.embedding_dim, 19)
        self.assertEqual(SPEC.action_dim, 12)

    def test_history_split(self) -> None:
        actor_obs = torch.arange(2 * SPEC.actor_obs_dim, dtype=torch.float32).reshape(2, SPEC.actor_obs_dim)
        history = split_history(actor_obs)
        self.assertEqual(history.shape, (2, 6, 45))
        self.assertTrue(torch.equal(history.reshape(2, -1), actor_obs))

    def test_estimator_outputs_velocity_and_latent(self) -> None:
        estimator = HIMEstimator()
        velocity, latent = estimator(torch.randn(4, SPEC.actor_obs_dim))
        self.assertEqual(velocity.shape, (4, 3))
        self.assertEqual(latent.shape, (4, 16))
        self.assertTrue(finite_and_shapes(velocity, latent))

    def test_successor_target_matches_code_slices(self) -> None:
        next_critic_obs = torch.arange(2 * 238, dtype=torch.float32).reshape(2, 238)
        successor_obs, velocity = build_successor_target(next_critic_obs)
        expected = torch.cat([next_critic_obs[:, 3:45], next_critic_obs[:, 45:48]], dim=-1)
        self.assertTrue(torch.equal(successor_obs, expected))
        self.assertTrue(torch.equal(velocity, next_critic_obs[:, 45:48]))
        self.assertEqual(successor_obs.shape[-1], 45)

    def test_hio_loss_is_finite(self) -> None:
        estimator = HIMEstimator(prototype_count=16)
        loss, velocity_loss, swap_loss = estimator.hio_loss(
            torch.randn(8, SPEC.actor_obs_dim),
            torch.randn(8, SPEC.one_step_obs_dim),
            torch.randn(8, SPEC.velocity_dim),
        )
        self.assertTrue(finite_and_shapes(loss, velocity_loss, swap_loss))
        self.assertTrue(torch.isfinite(loss))

    def test_wrong_dimensions_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            split_history(torch.randn(2, 269))
        with self.assertRaises(ValueError):
            HIMEstimator()(torch.randn(2, 271))
        with self.assertRaises(ValueError):
            build_successor_target(torch.randn(2, 47))


if __name__ == "__main__":
    unittest.main()

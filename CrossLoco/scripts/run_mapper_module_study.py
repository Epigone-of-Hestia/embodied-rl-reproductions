"""Run an auditable CrossLoco mapper module study on deterministic synthetic motion.

This validates the feature adapter, R2H/H2R optimization loop and a future-frame
ablation. It is not a LaFAN1, Aliengo, or paper-equivalent training run.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
from pathlib import Path

import torch
from torch import nn

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from crossloco_cpu import HumanToRobotMapper, RobotPolicy, RobotToHumanMapper, correspondence_reward
from human_feature_adapter import FeatureSchema, build_feature_windows, make_synthetic_motion


class PoseToRobot(nn.Module):
    """Fixed synthetic teacher mapping used only to create a deterministic toy target."""

    def __init__(self) -> None:
        super().__init__()
        torch.manual_seed(17)
        self.linear = nn.Linear(23, 17, bias=False)
        for parameter in self.parameters():
            parameter.requires_grad_(False)

    def forward(self, pose: torch.Tensor) -> torch.Tensor:
        return torch.tanh(self.linear(pose))


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_study(use_future: bool, output_dir: Path, steps: int, seed: int) -> dict[str, object]:
    torch.manual_seed(seed)
    schema = FeatureSchema()
    sequence = make_synthetic_motion()
    feature, human_pose = build_feature_windows(sequence, schema)
    if not use_future:
        feature = feature[:, :47].repeat(1, 4)
    teacher = PoseToRobot()
    robot_pose = teacher(human_pose)
    r2h = RobotToHumanMapper()
    h2r = HumanToRobotMapper()
    policy = RobotPolicy()
    robot_state = torch.cat([robot_pose, torch.zeros(robot_pose.shape[0], 30)], dim=-1)
    action_target = torch.tanh(robot_state[:, :12])
    optimizer = torch.optim.Adam([*r2h.parameters(), *h2r.parameters(), *policy.parameters()], lr=1.0e-3)
    start = time.perf_counter()
    rows: list[dict[str, float | int]] = []
    initial_loss = None
    for step in range(steps):
        predicted_human = r2h(robot_pose)
        reconstructed_robot = h2r(predicted_human)
        r2h_loss = torch.mean((human_pose - predicted_human).pow(2))
        cycle_loss = torch.mean((robot_pose - reconstructed_robot).pow(2))
        raw_action = policy(torch.cat([robot_state, feature], dim=-1))
        action = raw_action.clamp(-1.0, 1.0)
        policy_loss = torch.mean((action - action_target).pow(2))
        loss = r2h_loss + cycle_loss + policy_loss
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_([*r2h.parameters(), *h2r.parameters(), *policy.parameters()], 1.0)
        optimizer.step()
        reward = correspondence_reward(human_pose, predicted_human, robot_pose, reconstructed_robot).mean()
        if initial_loss is None:
            initial_loss = float(loss.detach())
        if step in {0, steps - 1} or step % max(1, steps // 10) == 0:
            rows.append(
                {
                    "step": step,
                    "loss": float(loss.detach()),
                    "r2h_loss": float(r2h_loss.detach()),
                    "cycle_loss": float(cycle_loss.detach()),
                    "policy_loss": float(policy_loss.detach()),
                    "correspondence_reward": float(reward.detach()),
                    "action_clip_rate": float((raw_action.abs() > 1.0).float().mean().detach()),
                }
            )
    elapsed_s = time.perf_counter() - start
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "metrics.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    checkpoint_path = output_dir / "mapper_state.pt"
    torch.save(
        {"r2h": r2h.state_dict(), "h2r": h2r.state_dict(), "policy": policy.state_dict(), "seed": seed},
        checkpoint_path,
    )
    restored = torch.load(checkpoint_path, weights_only=True)
    restore_ok = set(restored) == {"r2h", "h2r", "policy", "seed"}
    summary = {
        "study_type": "synthetic_module_validation",
        "schema_version": schema.version,
        "schema_status": schema.status,
        "data_source": "deterministic_synthetic_motion_not_LaFAN1",
        "use_future_feature": use_future,
        "future_offsets": list(schema.future_offsets),
        "feature_shape": list(feature.shape),
        "human_pose_shape": list(human_pose.shape),
        "robot_pose_shape": list(robot_pose.shape),
        "policy_input_shape": [feature.shape[0], robot_state.shape[-1] + feature.shape[-1]],
        "policy_action_shape": [feature.shape[0], 12],
        "steps": steps,
        "seed": seed,
        "initial_loss": initial_loss,
        "final_loss": rows[-1]["loss"],
        "final_correspondence_reward": rows[-1]["correspondence_reward"],
        "loss_decreased": rows[-1]["loss"] < initial_loss,
        "finite": bool(torch.isfinite(feature).all() and torch.isfinite(robot_pose).all()),
        "checkpoint_restore_ok": restore_ok,
        "elapsed_s": elapsed_s,
        "metrics_csv": csv_path.name,
        "metrics_csv_sha256": file_sha256(csv_path),
        "checkpoint_in_git": False,
        "limitation": "Synthetic teacher and data validate the module loop only; they do not establish CrossLoco paper performance.",
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    checkpoint_path.unlink()
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--steps", type=int, default=120)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-future", action="store_true")
    args = parser.parse_args()
    result = run_study(not args.no_future, args.output_dir, args.steps, args.seed)
    print(json.dumps(result, indent=2))
    return 0 if result["loss_decreased"] and result["finite"] and result["checkpoint_restore_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

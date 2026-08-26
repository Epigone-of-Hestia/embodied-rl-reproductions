"""Generate the official Go2 smoke command and metadata.

The actual Isaac Lab command is environment-specific and must be supplied on
the server. This wrapper never pretends to run Isaac Lab on the local CPU.
"""
from __future__ import annotations

import argparse
import json
import shlex
from pathlib import Path


DEFAULTS = {
    "env_count": 16,
    "iterations": 1,
    "seed": 42,
    "headless": True,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    # Keep the remote Linux path verbatim when this generator runs on Windows.
    parser.add_argument("--isaac-root", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--task", default="Isaac-Velocity-Flat-Unitree-Go2-v0")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    command = [
        "python",
        "scripts/skrl/train.py",
        "--task",
        args.task,
        "--num_envs",
        str(DEFAULTS["env_count"]),
        "--max_iterations",
        str(DEFAULTS["iterations"]),
        "--seed",
        str(DEFAULTS["seed"]),
    ]
    if DEFAULTS["headless"]:
        command.append("--headless")
    metadata = {
        "status": "command_only",
        "task": args.task,
        "env_count": DEFAULTS["env_count"],
        "iterations": DEFAULTS["iterations"],
        "seed": DEFAULTS["seed"],
        "headless": DEFAULTS["headless"],
        "isaac_root": str(args.isaac_root),
        "command": "cd " + shlex.quote(str(args.isaac_root)) + " && " + " ".join(shlex.quote(x) for x in command),
        "note": "Run this command only on the configured Isaac Lab GPU server; local CPU is not sufficient.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metadata, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

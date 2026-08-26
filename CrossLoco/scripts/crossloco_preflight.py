"""CrossLoco preflight checks for local CPU or remote GPU runs."""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_OFFSETS = [1, 2, 10, 30]


def load_simple_yaml(path: Path) -> dict[str, object]:
    """Parse the flat scalar/list subset used by checked-in configs."""
    values: dict[str, object] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            values[key.strip()] = [int(x.strip()) for x in value[1:-1].split(",") if x.strip()]
        elif value.lower() in {"true", "false"}:
            values[key.strip()] = value.lower() == "true"
        else:
            try:
                values[key.strip()] = int(value)
            except ValueError:
                values[key.strip()] = value.strip("\"'")
    return values


def command_output(command: list[str]) -> str | None:
    try:
        return subprocess.check_output(command, text=True, stderr=subprocess.STDOUT).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def git_metadata() -> dict[str, object]:
    sha = command_output(["git", "rev-parse", "HEAD"])
    status = command_output(["git", "status", "--porcelain", "--", "CrossLoco"])
    return {"git_sha": sha, "git_dirty": bool(status)}


def validate_config(config: dict[str, object]) -> list[str]:
    errors: list[str] = []
    for key in ("name", "schema_version", "schema_status", "device", "seed", "expected_status"):
        if key not in config:
            errors.append(f"missing config key: {key}")
    if config.get("name") in {"C_crossloco_minimal", "D_no_future_ablation"}:
        if config.get("schema_status") != "verified":
            errors.append("CrossLoco training requires schema_status=verified")
        if config.get("fail_fast_if_schema_unverified") is not True:
            errors.append("CrossLoco training must enable fail-fast")
    if config.get("schema_status") == "verified" and config.get("future_offsets") not in (REQUIRED_OFFSETS, []):
        errors.append("verified future_offsets must be [1, 2, 10, 30] or []")
    return errors


def build_metadata(config_path: Path, config: dict[str, object]) -> dict[str, object]:
    metadata: dict[str, object] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "config": str(config_path.relative_to(ROOT)).replace("\\", "/"),
        "python": sys.version,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "executable": sys.executable,
        "torch": None,
        "cuda_available": False,
        "cuda_device_count": 0,
        "nvidia_smi": command_output(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"]),
        **git_metadata(),
    }
    try:
        import torch

        metadata["torch"] = torch.__version__
        metadata["cuda_available"] = torch.cuda.is_available()
        metadata["cuda_device_count"] = torch.cuda.device_count()
        if torch.cuda.is_available():
            metadata["cuda_device"] = torch.cuda.get_device_name(0)
    except Exception as exc:  # pragma: no cover - defensive diagnostics
        metadata["torch_error"] = repr(exc)
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    config_path = args.config if args.config.is_absolute() else ROOT / args.config
    config = load_simple_yaml(config_path)
    errors = validate_config(config)
    metadata = build_metadata(config_path, config)
    metadata["validation_errors"] = errors
    metadata["status"] = "blocked" if errors else "ready"
    print(json.dumps(metadata, indent=2, ensure_ascii=False))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.dry_run:
        return 0 if not errors else 2
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "crossloco_preflight.py"
spec = importlib.util.spec_from_file_location("crossloco_preflight", SCRIPT)
assert spec and spec.loader
preflight = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = preflight
spec.loader.exec_module(preflight)


class PreflightTest(unittest.TestCase):
    def test_cpu_contract_is_valid(self) -> None:
        config = preflight.load_simple_yaml(ROOT / "configs/crossloco/A_cpu_contract.yaml")
        self.assertEqual(preflight.validate_config(config), [])

    def test_official_smoke_is_valid_without_human_schema(self) -> None:
        config = preflight.load_simple_yaml(ROOT / "configs/crossloco/B_official_go2_smoke.yaml")
        self.assertEqual(preflight.validate_config(config), [])

    def test_crossloco_training_config_requires_verified_schema(self) -> None:
        config = preflight.load_simple_yaml(ROOT / "configs/crossloco/C_crossloco_minimal.yaml")
        config["schema_status"] = "unverified"
        self.assertTrue(preflight.validate_config(config))

    def test_verified_future_offsets_are_checked(self) -> None:
        config = preflight.load_simple_yaml(ROOT / "configs/crossloco/C_crossloco_minimal.yaml")
        config["schema_status"] = "verified"
        config["future_offsets"] = [1, 2, 3, 4]
        self.assertIn("verified future_offsets", preflight.validate_config(config)[0])


if __name__ == "__main__":
    unittest.main()

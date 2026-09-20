"""Generate the paper-informed simplified cycle-model results."""
from __future__ import annotations

import csv
from pathlib import Path

from pade_cycle_model import AttentionWorkload, Mode, PadeHardware, simulate


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results_cycle_model.csv"


def main() -> None:
    rows = []
    base = AttentionWorkload(q_tokens=512, kv_tokens=512, head_dim=128,
                             value_dim=128, keep_fraction=0.25,
                             bui_pair_plane_saving=0.0836, ista_tile_keep=0.50)
    for mode in Mode:
        rows.append(simulate(mode, base).to_dict())
    for kv_sram in (64 * 1024, 320 * 1024, 1024 * 1024):
        hw = PadeHardware(kv_sram_bytes=kv_sram)
        for mode in (Mode.DENSE, Mode.BUI_GF, Mode.BS_OOE):
            row = simulate(mode, base, hw).to_dict()
            row["sensitivity"] = f"kv_sram_bytes={kv_sram}"
            rows.append(row)
    for lanes in (64, 128, 256):
        hw = PadeHardware(qk_lanes=lanes)
        for mode in (Mode.DENSE, Mode.BUI_GF, Mode.BS_OOE):
            row = simulate(mode, base, hw).to_dict()
            row["sensitivity"] = f"qk_lanes={lanes}"
            rows.append(row)
    for rate in (1.0, 2.0, 4.0):
        hw = PadeHardware(hbm_rate_gbps=rate)
        for mode in (Mode.DENSE, Mode.BUI_GF, Mode.BS_OOE):
            row = simulate(mode, base, hw).to_dict()
            row["sensitivity"] = f"hbm_rate_gbps={rate}"
            rows.append(row)
    fields = sorted({key for row in rows for key in row})
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    for row in rows[:4]:
        print(row["mode"], "cycles=", row["total_cycles"],
              "memory=", row["memory_cycles"],
              "util=", f'{row["pe_utilization"]:.3f}')
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

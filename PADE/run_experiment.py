"""Deterministic mechanism-level PADE experiment; writes a compact CSV."""
import csv
from pathlib import Path
import numpy as np
from pade_reference import dense_int8_attention, bit_serial_dot, bui_gf_pruned_attention, threshold_for_top_fraction

OUT = Path(__file__).with_name("results_mechanism.csv")
rows = []
for keep in (1.0, 0.75, 0.5, 0.25):
    rng = np.random.default_rng(20260919)
    q = rng.integers(-32, 33, size=(32, 64), dtype=np.int8)
    k = rng.integers(-32, 33, size=(48, 64), dtype=np.int8)
    dense = dense_int8_attention(q, k)
    serial, planes = bit_serial_dot(q, k)
    assert np.array_equal(dense, serial)
    threshold = threshold_for_top_fraction(dense, keep)
    sparse, stats, mask = bui_gf_pruned_attention(q, k, threshold)
    assert np.array_equal(sparse[mask], dense[mask])
    rows.append({"keep_fraction": keep, "threshold": threshold,
                 "total_pairs": stats.total_pairs, "completed_pairs": stats.completed_pairs,
                 "pruned_pairs": stats.pruned_pairs, "prune_rate": stats.prune_rate,
                 "bit_planes": planes, "processed_plane_work": stats.bit_planes_processed,
                 "full_plane_work": stats.full_bit_planes,
                 "early_termination_rate": stats.early_termination_rate})
with OUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader(); writer.writerows(rows)
print(f"wrote {OUT}")
for row in rows: print(row)

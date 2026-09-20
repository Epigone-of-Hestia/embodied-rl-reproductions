"""Run PADE mechanism tests on real Q/K activations from local Qwen3-0.6B.

This is a CPU, pre-RoPE activation study, not an end-to-end accelerator result.
"""
import csv
from pathlib import Path
import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from pade_reference import quantize_int8, dense_int8_attention, bui_gf_pruned_attention, threshold_for_top_fraction

MODEL = Path(r"D:\无人机板卡\contest\pre-work\models\Qwen3-0.6B")
OUT = Path(__file__).with_name("results_qwen3_0.6b_activations.csv")
LAYERS = (0, 13, 27)
LENGTHS = (32, 64, 128, 256)
KEEP = (0.75, 0.5, 0.25)

torch.set_num_threads(max(1, min(8, torch.get_num_threads())))
tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
model = AutoModelForCausalLM.from_pretrained(
    MODEL, local_files_only=True, torch_dtype=torch.float32
).eval()

captured = {}
handles = []
for layer_id in LAYERS:
    attn = model.model.layers[layer_id].self_attn
    handles.append(attn.q_norm.register_forward_hook(
        lambda _m, _i, out, lid=layer_id: captured.__setitem__((lid, "q"), out.detach().cpu())))
    handles.append(attn.k_norm.register_forward_hook(
        lambda _m, _i, out, lid=layer_id: captured.__setitem__((lid, "k"), out.detach().cpu())))

text = ("PADE uses predictor-free sparse attention with bit-serial execution and conservative filtering. "
        "This local experiment studies whether real transformer activations terminate early. ") * 80
inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=max(LENGTHS))
with torch.no_grad():
    model(**inputs, use_cache=False)
for handle in handles:
    handle.remove()

rows = []
for layer_id in LAYERS:
    q_all = captured[(layer_id, "q")][0].numpy()  # [seq, q_heads, head_dim]
    k_all = captured[(layer_id, "k")][0].numpy()  # [seq, kv_heads, head_dim]
    q_heads, kv_heads = q_all.shape[1], k_all.shape[1]
    group = q_heads // kv_heads
    for length in LENGTHS:
        if length > q_all.shape[0]:
            continue
        for keep in KEEP:
            total = pruned = work = full_work = false_prunes = 0
            for qh in range(q_heads):
                kh = qh // group
                q8, _ = quantize_int8(q_all[:length, qh, :])
                k8, _ = quantize_int8(k_all[:length, kh, :])
                dense = dense_int8_attention(q8, k8)
                threshold = threshold_for_top_fraction(dense, keep)
                _, stats, mask = bui_gf_pruned_attention(q8, k8, threshold)
                total += stats.total_pairs
                pruned += stats.pruned_pairs
                work += stats.bit_planes_processed
                full_work += stats.full_bit_planes
                false_prunes += int(np.count_nonzero((~mask) & (dense >= threshold)))
            rows.append({
                "model": "Qwen3-0.6B", "activation": "pre-RoPE q_norm/k_norm",
                "layer": layer_id, "seq_len": length, "keep_fraction": keep,
                "total_pairs": total, "prune_rate": pruned / total,
                "early_termination_rate": 1.0 - work / full_work,
                "false_prunes": false_prunes,
            })

with OUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print(f"wrote {OUT}")
for row in rows:
    print(row)

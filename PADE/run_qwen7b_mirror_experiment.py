"""PADE mechanism study on Qwen2.5-7B activations fetched from a mirror.

This is an online-hook, post-RoPE, causal-mask proxy experiment. It is not an
ASIC or end-to-end latency measurement.
"""
import csv
import os
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from transformers.models.qwen2.modeling_qwen2 import apply_rotary_pos_emb

from pade_reference import (
    bui_gf_pruned_attention,
    dense_int8_attention,
    quantize_int8,
)


MODEL = Path(os.environ.get("PADE_MODEL", "/root/autodl-tmp/Qwen2.5-7B-Instruct"))
OUT = Path(os.environ.get("PADE_OUT", str(Path(__file__).with_name("results_qwen2.5_7b_activations.csv"))))
LAYERS = tuple(int(x) for x in os.environ.get("PADE_LAYERS", "0,15,27").split(","))
LENGTHS = tuple(int(x) for x in os.environ.get("PADE_LENGTHS", "128,256,512").split(","))
HEADS = tuple(int(x) for x in os.environ.get("PADE_HEADS", "0,7,14,21,27").split(","))
KEEP = (0.75, 0.5, 0.25)


def row_thresholds(scores: np.ndarray, valid: np.ndarray, keep: float) -> np.ndarray:
    out = np.zeros((scores.shape[0], 1), dtype=np.int32)
    for i in range(scores.shape[0]):
        vals = np.asarray(scores[i][valid[i]])
        index = max(0, int(np.ceil((1 - keep) * len(vals))) - 1)
        out[i, 0] = int(np.sort(vals)[index])
    return out


torch.set_grad_enabled(False)
tokenizer = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
model = AutoModelForCausalLM.from_pretrained(
    MODEL,
    local_files_only=True,
    torch_dtype=torch.bfloat16,
    device_map="cuda",
).eval()

text = ("PADE uses predictor-free sparse attention with bit-serial execution and "
        "conservative filtering. This experiment studies real transformer activations. ") * 200
max_length = max(LENGTHS)
inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=max_length)
input_ids = inputs["input_ids"].to(model.device)
position_ids = torch.arange(input_ids.shape[1], device=model.device).unsqueeze(0)

captured = {}
handles = []


def save_projection(key):
    def hook(_module, _inputs, output):
        captured[key] = output.detach().float().cpu()
    return hook


for layer_id in LAYERS:
    attn = model.model.layers[layer_id].self_attn
    handles.append(attn.q_proj.register_forward_hook(save_projection((layer_id, "q"))))
    handles.append(attn.k_proj.register_forward_hook(save_projection((layer_id, "k"))))

# Compute the exact RoPE tensors used by the model, then run one causal forward.
embeds = model.model.embed_tokens(input_ids)
cos, sin = model.model.rotary_emb(embeds, position_ids)
with torch.inference_mode():
    model(input_ids=input_ids, use_cache=False)
for handle in handles:
    handle.remove()
cos, sin = cos.cpu(), sin.cpu()

rows = []
for layer_id in LAYERS:
    q_raw = captured[(layer_id, "q")][0]
    k_raw = captured[(layer_id, "k")][0]
    seq = q_raw.shape[0]
    q_heads = model.config.num_attention_heads
    kv_heads = model.config.num_key_value_heads
    head_dim = model.config.hidden_size // q_heads
    q = q_raw.view(seq, q_heads, head_dim).permute(1, 0, 2)
    k = k_raw.view(seq, kv_heads, head_dim).permute(1, 0, 2)
    k = k.repeat_interleave(q_heads // kv_heads, dim=0)
    q, k = apply_rotary_pos_emb(q.unsqueeze(0), k.unsqueeze(0), cos, sin)
    q, k = q.squeeze(0), k.squeeze(0)
    for length in LENGTHS:
        if length > seq:
            continue
        valid = np.tril(np.ones((length, length), dtype=bool))
        for keep in KEEP:
            total = pruned = work = full_work = false_prunes = 0
            for qh in HEADS:
                q8, _ = quantize_int8(q[qh, :length].numpy())
                k8, _ = quantize_int8(k[qh, :length].numpy())
                dense = dense_int8_attention(q8, k8)
                threshold = row_thresholds(dense, valid, keep)
                _, stats, mask = bui_gf_pruned_attention(q8, k8, threshold, valid_mask=valid)
                total += stats.total_pairs
                pruned += stats.pruned_pairs
                work += stats.bit_planes_processed
                full_work += stats.full_bit_planes
                false_prunes += int(np.count_nonzero((~mask) & valid & (dense >= threshold)))
            rows.append({
                "model": "Qwen2.5-7B-Instruct",
                "activation": "post-RoPE q_proj/k_proj, causal mask",
                "layer": layer_id,
                "seq_len": length,
                "sampled_q_heads": ",".join(map(str, HEADS)),
                "keep_fraction": keep,
                "total_pairs": total,
                "prune_rate": pruned / total,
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

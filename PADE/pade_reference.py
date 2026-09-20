"""Mechanism-level PADE reference model.

This models INT8 Q/K dot products, two's-complement bit-plane execution and
conservative BUI-GF filtering. It is not an ASIC or cycle-accurate model.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np


@dataclass
class BitSerialStats:
    total_pairs: int
    completed_pairs: int
    pruned_pairs: int
    bit_planes_processed: int
    full_bit_planes: int

    @property
    def prune_rate(self) -> float:
        return self.pruned_pairs / self.total_pairs if self.total_pairs else 0.0

    @property
    def early_termination_rate(self) -> float:
        if not self.full_bit_planes:
            return 0.0
        return 1.0 - self.bit_planes_processed / self.full_bit_planes


def quantize_int8(x: np.ndarray, scale: float | None = None) -> tuple[np.ndarray, float]:
    x = np.asarray(x, dtype=np.float32)
    if scale is None:
        scale = max(float(np.max(np.abs(x))) / 127.0, 1e-12)
    return np.clip(np.rint(x / scale), -128, 127).astype(np.int8), float(scale)


def dense_int8_attention(q: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Exact integer Q K^T, returned as int32."""
    q = np.asarray(q, dtype=np.int8)
    k = np.asarray(k, dtype=np.int8)
    if q.ndim != 2 or k.ndim != 2 or q.shape[1] != k.shape[1]:
        raise ValueError("q and k must be [tokens, head_dim] with matching head_dim")
    return q.astype(np.int32) @ k.astype(np.int32).T


def _u8_planes(x: np.ndarray) -> np.ndarray:
    """Unsigned two's-complement representation, shape [8, ...]."""
    u = np.asarray(x, dtype=np.int8).view(np.uint8)
    return np.stack([(u >> b) & 1 for b in range(8)], axis=0)


def bit_serial_dot(q: np.ndarray, k: np.ndarray) -> tuple[np.ndarray, int]:
    """Compute exact QK^T by 8x8 bit-plane accumulation."""
    q, k = np.asarray(q, dtype=np.int8), np.asarray(k, dtype=np.int8)
    qp, kp = _u8_planes(q), _u8_planes(k)
    out = np.zeros((q.shape[0], k.shape[0]), dtype=np.int32)
    for qb in range(8):
        qv = qp[qb].astype(np.int32)
        qv = np.where(qb == 7, -qv, qv)
        for kb in range(8):
            kv = kp[kb].astype(np.int32)
            kv = np.where(kb == 7, -kv, kv)
            out += (qv @ kv.T) * (1 << (qb + kb))
    return out, 64


def bui_gf_pruned_attention(q: np.ndarray, k: np.ndarray, threshold: int | np.ndarray,
                            keep_equal: bool = True, valid_mask: np.ndarray | None = None
                            ) -> tuple[np.ndarray, BitSerialStats, np.ndarray]:
    """BUI-GF-style conservative filtering over K bit planes.

    The returned matrix contains exact scores for completed pairs and zero for
    pairs proven below ``threshold``. Bounds include every unprocessed bit
    contribution, so a pair is pruned only when its upper bound is below the
    threshold. The mask identifies completed (kept) pairs.
    """
    q, k = np.asarray(q, dtype=np.int8), np.asarray(k, dtype=np.int8)
    if q.ndim != 2 or k.ndim != 2 or q.shape[1] != k.shape[1]:
        raise ValueError("q and k must be [tokens, head_dim] with matching head_dim")
    n, m = q.shape[0], k.shape[0]
    # Process high significance planes first; signed MSB is included naturally.
    qv = q.astype(np.int32)
    kp = _u8_planes(k)
    partial = np.zeros((n, m), dtype=np.int32)
    alive = np.ones((n, m), dtype=bool) if valid_mask is None else np.asarray(valid_mask, dtype=bool).copy()
    if alive.shape != (n, m):
        raise ValueError("valid_mask must have shape [q_tokens, k_tokens]")
    total_pairs = int(np.count_nonzero(alive))
    processed_pair_planes = 0
    for kb in range(7, -1, -1):
        active_before = alive.copy()
        processed_pair_planes += int(np.count_nonzero(active_before))
        kval = kp[kb].astype(np.int32)
        if kb == 7:
            kval = -kval
        contribution = (qv @ kval.T) * (1 << kb)
        partial[active_before] += contribution[active_before]
        # Conservative residual bound: each remaining K bit contributes at most
        # |q|*2^bit per dimension, independent of its unknown value.
        # sum(abs(q)) already sums the head dimension. Remaining unsigned
        # K planes have total per-element weight 2**kb - 1.
        rem = np.sum(np.abs(qv), axis=1)[:, None] * ((1 << kb) - 1)
        ub = partial + rem
        decision = (ub < threshold) if keep_equal else (ub <= threshold)
        alive &= ~decision
        if not np.any(alive):
            break
    exact = dense_int8_attention(q, k)
    result = np.where(alive, exact, 0).astype(np.int32)
    completed = int(np.count_nonzero(alive))
    stats = BitSerialStats(total_pairs, completed, total_pairs - completed,
                           processed_pair_planes, 8 * total_pairs)
    return result, stats, alive


def threshold_for_top_fraction(dense_scores: np.ndarray, keep_fraction: float) -> int:
    if not 0 < keep_fraction <= 1:
        raise ValueError("keep_fraction must be in (0, 1]")
    flat = np.sort(np.asarray(dense_scores).ravel())
    index = max(0, int(np.ceil((1 - keep_fraction) * len(flat))) - 1)
    return int(flat[index])

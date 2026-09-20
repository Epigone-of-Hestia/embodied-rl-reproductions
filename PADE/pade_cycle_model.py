"""Paper-informed simplified PADE cycle model.

This is an auditable comparison model, not RTL or an ASIC estimator.  It uses
the public architectural dimensions from PADE and makes explicit assumptions
for missing scheduling, SRAM banking, and softmax details.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from enum import Enum
import math


class Mode(str, Enum):
    DENSE = "dense"
    BUI_GF = "bui_gf"
    BS_OOE = "bs_ooe"
    ISTA = "ista"


@dataclass(frozen=True)
class PadeHardware:
    qk_lanes: int = 128
    qk_dim_per_lane: int = 64
    k_bit_planes: int = 8
    scoreboard_entries: int = 32
    bui_modules: int = 8
    v_rows: int = 8
    v_cols: int = 16
    q_sram_bytes: int = 32 * 1024
    kv_sram_bytes: int = 320 * 1024
    hbm_channels: int = 16
    hbm_channel_bits: int = 64
    hbm_rate_gbps: float = 2.0
    hbm_t_rc_ns: float = 50.0
    clock_hz: float = 800e6

    @property
    def hbm_bytes_per_cycle(self) -> float:
        # hbm_rate_gbps is per-channel gigabits/s; convert to bytes/cycle.
        return (self.hbm_channels * self.hbm_channel_bits / 8
                * self.hbm_rate_gbps * 1e9 / self.clock_hz)

    @property
    def hbm_t_rc_cycles(self) -> int:
        return math.ceil(self.hbm_t_rc_ns * 1e-9 * self.clock_hz)


@dataclass(frozen=True)
class AttentionWorkload:
    q_tokens: int = 512
    kv_tokens: int = 512
    head_dim: int = 128
    value_dim: int = 128
    keep_fraction: float = 0.25
    # Observed mechanism-level Qwen2.5-7B layer-27, 512-token work saving.
    bui_pair_plane_saving: float = 0.0836
    ista_tile_keep: float = 0.50
    tile_size: int = 16

    def __post_init__(self) -> None:
        if min(self.q_tokens, self.kv_tokens, self.head_dim, self.value_dim) <= 0:
            raise ValueError("dimensions must be positive")
        if not 0 < self.keep_fraction <= 1:
            raise ValueError("keep_fraction must be in (0, 1]")
        if not 0 < self.ista_tile_keep <= 1:
            raise ValueError("ista_tile_keep must be in (0, 1]")


@dataclass
class CycleResult:
    mode: str
    q_tokens: int
    kv_tokens: int
    head_dim: int
    keep_fraction: float
    qk_cycles: int
    v_cycles: int
    softmax_cycles: int
    memory_cycles: int
    total_cycles: int
    qk_pair_planes: int
    selected_pairs: int
    hbm_bytes: int
    sram_access_bytes: int
    sram_bytes: int
    pe_utilization: float
    assumptions: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


def _utilization(work: int, cycles: int, capacity: int) -> float:
    if cycles <= 0 or capacity <= 0:
        return 0.0
    return min(1.0, work / (cycles * capacity))


def simulate(mode: Mode | str, workload: AttentionWorkload,
             hw: PadeHardware = PadeHardware()) -> CycleResult:
    mode = Mode(mode)
    pairs = workload.q_tokens * workload.kv_tokens
    dim_tiles = _ceil_div(workload.head_dim, hw.qk_dim_per_lane)
    dense_pair_planes = pairs * hw.k_bit_planes * dim_tiles

    if mode is Mode.DENSE:
        pair_planes = dense_pair_planes
        selected_pairs = pairs
        qk_cycles = _ceil_div(pair_planes, hw.qk_lanes)
        v_work = selected_pairs * workload.value_dim
        v_cycles = _ceil_div(v_work, hw.v_rows * hw.v_cols)
        softmax_cycles = pairs
        intermediate_bytes = pairs * 2
        overlap = False
        assumptions = "Dense 8 K planes; sequential QK, softmax, and V stages."
    elif mode is Mode.BUI_GF:
        pair_planes = round(dense_pair_planes * (1.0 - workload.bui_pair_plane_saving))
        selected_pairs = round(pairs * workload.keep_fraction)
        qk_cycles = _ceil_div(pair_planes, hw.qk_lanes)
        v_work = selected_pairs * workload.value_dim
        v_cycles = _ceil_div(v_work, hw.v_rows * hw.v_cols)
        softmax_cycles = selected_pairs
        intermediate_bytes = selected_pairs * 2
        overlap = False
        assumptions = "BUI-GF QK work uses the measured pair-plane saving; V/softmax use kept pairs."
    elif mode is Mode.BS_OOE:
        pair_planes = round(dense_pair_planes * (1.0 - workload.bui_pair_plane_saving))
        selected_pairs = round(pairs * workload.keep_fraction)
        qk_cycles = _ceil_div(pair_planes, hw.qk_lanes)
        v_work = selected_pairs * workload.value_dim
        v_cycles = _ceil_div(v_work, hw.v_rows * hw.v_cols)
        softmax_cycles = selected_pairs
        intermediate_bytes = 0
        overlap = True
        assumptions = "BS-OOE overlaps QK and V stage work and removes materialized score traffic."
    else:
        tiles = _ceil_div(workload.q_tokens, workload.tile_size) * _ceil_div(workload.kv_tokens, workload.tile_size)
        active_tiles = round(tiles * workload.ista_tile_keep)
        active_pairs = active_tiles * workload.tile_size * workload.tile_size
        pair_planes = min(dense_pair_planes, active_pairs * hw.k_bit_planes * dim_tiles)
        selected_pairs = min(pairs, round(active_pairs * workload.keep_fraction))
        qk_cycles = _ceil_div(pair_planes, hw.qk_lanes)
        v_work = selected_pairs * workload.value_dim
        v_cycles = _ceil_div(v_work, hw.v_rows * hw.v_cols)
        softmax_cycles = active_tiles * workload.tile_size + selected_pairs
        intermediate_bytes = active_tiles * workload.tile_size * 2
        overlap = True
        assumptions = "ISTA is modeled as active tile filtering plus tile-local softmax/update work."

    q_bytes = workload.q_tokens * workload.head_dim
    kv_bytes = workload.kv_tokens * (workload.head_dim + workload.value_dim)
    working_set = q_bytes + kv_bytes
    # One compulsory HBM refill when the modeled Q/K/V working set exceeds SRAM;
    # score traffic is counted separately as a stage-fusion-sensitive stream.
    sram_access_bytes = q_bytes + workload.kv_tokens * workload.head_dim
    sram_access_bytes += selected_pairs * workload.value_dim + intermediate_bytes
    hbm_bytes = max(0, working_set - hw.q_sram_bytes - hw.kv_sram_bytes) + intermediate_bytes
    transfer_cycles = math.ceil(hbm_bytes / hw.hbm_bytes_per_cycle) if hbm_bytes else 0
    latency_events = _ceil_div(hbm_bytes, max(1, hw.kv_sram_bytes)) if hbm_bytes else 0
    memory_cycles = transfer_cycles + latency_events * hw.hbm_t_rc_cycles

    if overlap:
        compute_cycles = max(qk_cycles, v_cycles + softmax_cycles)
    else:
        compute_cycles = qk_cycles + v_cycles + softmax_cycles
    total_cycles = compute_cycles + memory_cycles
    qk_util = _utilization(pair_planes, qk_cycles, hw.qk_lanes)
    v_util = _utilization(v_work, v_cycles, hw.v_rows * hw.v_cols)
    pe_utilization = (qk_util + v_util) / 2.0
    return CycleResult(mode.value, workload.q_tokens, workload.kv_tokens,
                       workload.head_dim, workload.keep_fraction, qk_cycles,
                       v_cycles, softmax_cycles, memory_cycles, total_cycles,
                       pair_planes, selected_pairs, int(hbm_bytes),
                       int(sram_access_bytes), int(working_set),
                       pe_utilization, assumptions)


def sweep(workload: AttentionWorkload, modes=(Mode.DENSE, Mode.BUI_GF, Mode.BS_OOE, Mode.ISTA),
          hardware_values: dict[str, list[object]] | None = None) -> list[CycleResult]:
    """Run a small parameter sensitivity sweep over hardware fields."""
    results: list[CycleResult] = []
    for mode in modes:
        results.append(simulate(mode, workload))
    if hardware_values:
        for field, values in hardware_values.items():
            for value in values:
                hw = PadeHardware(**{field: value})
                for mode in modes:
                    result = simulate(mode, workload, hw)
                    result.assumptions += f" Sensitivity: {field}={value}."
                    results.append(result)
    return results

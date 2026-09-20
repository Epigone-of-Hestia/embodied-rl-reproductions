from pade_cycle_model import AttentionWorkload, Mode, PadeHardware, simulate


def test_dense_is_reference_and_modes_are_finite():
    w = AttentionWorkload(q_tokens=32, kv_tokens=64, head_dim=128, value_dim=128)
    dense = simulate(Mode.DENSE, w)
    for mode in Mode:
        result = simulate(mode, w)
        assert result.total_cycles > 0
        assert result.qk_pair_planes > 0
        assert 0.0 <= result.pe_utilization <= 1.0
    assert dense.selected_pairs == 32 * 64


def test_bui_and_stage_fusion_reduce_model_cycles():
    w = AttentionWorkload(q_tokens=128, kv_tokens=128, keep_fraction=0.25,
                          bui_pair_plane_saving=0.08)
    dense = simulate(Mode.DENSE, w)
    bui = simulate(Mode.BUI_GF, w)
    bs_ooe = simulate(Mode.BS_OOE, w)
    assert bui.selected_pairs < dense.selected_pairs
    assert bui.total_cycles < dense.total_cycles
    assert bs_ooe.total_cycles <= bui.total_cycles


def test_hardware_sensitivity_changes_memory_cycles():
    w = AttentionWorkload(q_tokens=512, kv_tokens=512)
    small = simulate(Mode.DENSE, w, PadeHardware(kv_sram_bytes=32 * 1024))
    large = simulate(Mode.DENSE, w, PadeHardware(kv_sram_bytes=1024 * 1024))
    assert small.memory_cycles >= large.memory_cycles


if __name__ == "__main__":
    for fn in (test_dense_is_reference_and_modes_are_finite,
               test_bui_and_stage_fusion_reduce_model_cycles,
               test_hardware_sensitivity_changes_memory_cycles):
        fn()
    print("3 cycle-model tests passed")

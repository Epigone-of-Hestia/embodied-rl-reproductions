import numpy as np
import unittest
from pade_reference import (bit_serial_dot, dense_int8_attention,
                            bui_gf_pruned_attention, threshold_for_top_fraction)


def test_bit_serial_matches_dense():
    rng = np.random.default_rng(7)
    q = rng.integers(-128, 128, size=(9, 13), dtype=np.int8)
    k = rng.integers(-128, 128, size=(11, 13), dtype=np.int8)
    got, planes = bit_serial_dot(q, k)
    np.testing.assert_array_equal(got, dense_int8_attention(q, k))
    assert planes == 64


def test_bui_never_prunes_score_above_threshold():
    rng = np.random.default_rng(11)
    q = rng.integers(-20, 21, size=(8, 16), dtype=np.int8)
    k = rng.integers(-20, 21, size=(10, 16), dtype=np.int8)
    dense = dense_int8_attention(q, k)
    threshold = int(np.quantile(dense, 0.65))
    sparse, stats, mask = bui_gf_pruned_attention(q, k, threshold)
    assert np.all(mask | (dense < threshold))
    np.testing.assert_array_equal(sparse[mask], dense[mask])
    assert stats.pruned_pairs > 0
    assert stats.bit_planes_processed < stats.full_bit_planes
    assert 0 < stats.early_termination_rate < 1


def test_top_fraction_threshold_and_stats():
    q = np.array([[1, 2], [3, 4]], dtype=np.int8)
    k = np.array([[1, 0], [0, 1], [-1, -1]], dtype=np.int8)
    dense = dense_int8_attention(q, k)
    t = threshold_for_top_fraction(dense, 0.5)
    _, stats, _ = bui_gf_pruned_attention(q, k, t)
    assert 0 <= stats.prune_rate <= 1


def test_row_threshold_and_valid_mask():
    q = np.array([[2, -1], [1, 3]], dtype=np.int8)
    k = np.array([[1, 1], [-2, 1], [3, 0]], dtype=np.int8)
    dense = dense_int8_attention(q, k)
    valid = np.array([[True, False, False], [True, True, False]])
    thresholds = np.array([[dense[0, 0]], [min(dense[1, 0], dense[1, 1])]])
    _, stats, mask = bui_gf_pruned_attention(q, k, thresholds, valid_mask=valid)
    assert stats.total_pairs == 3
    assert not np.any(mask & ~valid)


if __name__ == "__main__":
    test_bit_serial_matches_dense()
    test_bui_never_prunes_score_above_threshold()
    test_top_fraction_threshold_and_stats()
    test_row_threshold_and_valid_mask()
    print("4 mechanism tests passed")

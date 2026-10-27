"""CPU-only diagnostics; never clips masses or changes acceptance gates."""
import numpy as np

MASS_CUTOFF = 1e-15  # pinned official grid_normalization_and_gravity


def distance(actual, reference):
    a, b = np.asarray(actual, dtype=np.float64), np.asarray(reference, dtype=np.float64)
    if a.shape != b.shape:
        raise ValueError('shape mismatch')
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('nonfinite state')
    d = a - b
    norm = float(np.linalg.norm(b.ravel()))
    return dict(max_abs=float(np.max(np.abs(d))) if d.size else 0.,
                rmse=float(np.sqrt(np.mean(d*d))) if d.size else 0.,
                relative_l2=float(np.linalg.norm(d.ravel())/norm) if norm else None,
                reference_l2=norm, differing_elements=int(np.count_nonzero(d)))


def grid_diagnosis(mass, momentum, ref_mass, ref_momentum, prescribed=None):
    m, r = np.asarray(mass, dtype=np.float64).ravel(), np.asarray(ref_mass, dtype=np.float64).ravel()
    q, p = np.asarray(momentum, dtype=np.float64).reshape(-1, 3), np.asarray(ref_momentum, dtype=np.float64).reshape(-1, 3)
    if m.shape != r.shape or q.shape != p.shape or len(q) != len(m):
        raise ValueError('grid shape mismatch')
    if not all(np.isfinite(v).all() for v in [m, r, q, p]):
        raise ValueError('nonfinite grid')
    active, ref_active = m > MASS_CUTOFF, r > MASS_CUTOFF
    both = active & ref_active
    u, v = np.zeros_like(q), np.zeros_like(p)
    u[active], v[ref_active] = q[active]/m[active, None], p[ref_active]/r[ref_active, None]
    # Exact real-arithmetic identity for the *saved FP32* q,m values, evaluated in FP64.
    # This is explanatory q/m, not a simulation replacement for Warp's FP32 reciprocal.
    dq_term, dm_term = np.zeros_like(q), np.zeros_like(q)
    dq_term[both] = (q[both]-p[both])/m[both, None]
    dm_term[both] = -p[both]*(m[both]-r[both])[:, None]/(m[both]*r[both])[:, None]
    result = dict(mass=distance(m, r), momentum=distance(q, p),
                  velocity_fp64_quotient=distance(u, v), cutoff=MASS_CUTOFF,
                  active_topology_changes=int(np.count_nonzero(active != ref_active)),
                  reference_active_nodes=int(ref_active.sum()), negative_mass_nodes=int((m < 0).sum()),
                  total_mass_difference=float(m.sum()-r.sum()),
                  total_momentum_difference=(q.sum(0)-p.sum(0)).tolist(),
                  quotient_identity_residual=distance(dq_term[both]+dm_term[both], (u-v)[both]),
                  mass_bins=[])
    for lo, hi in [(MASS_CUTOFF, 1e-12), (1e-12, 1e-9), (1e-9, 1e-6), (1e-6, 1e-3), (1e-3, float('inf'))]:
        mask = both & (r > lo) & (r <= hi)
        result['mass_bins'].append(dict(lower_exclusive=lo, upper_inclusive=None if np.isinf(hi) else hi,
            nodes=int(mask.sum()), velocity=distance(u[mask], v[mask]),
            momentum_term_l2=float(np.linalg.norm(dq_term[mask])),
            mass_term_l2=float(np.linalg.norm(dm_term[mask]))))
    errors = np.linalg.norm(u-v, axis=1)
    worst = np.argsort(errors)[-8:][::-1]
    result['worst_nodes'] = [dict(node=int(i), mass=float(m[i]), reference_mass=float(r[i]),
        velocity_error=float(errors[i]), momentum_term=dq_term[i].tolist(), mass_term=dm_term[i].tolist()) for i in worst]
    if prescribed is not None:
        expected = np.broadcast_to(np.asarray(prescribed, dtype=np.float64), u[active].shape)
        result['constant_velocity_residual'] = distance(u[active], expected)
    return result


def first_observed_phase(rows, key='rmse'):
    """Report exact/above-self-control separately. Missing controls are unknown."""
    first_bit, first_excess = None, None
    for row in rows:
        diff, control = row['difference'], row.get('self_control')
        if first_bit is None and diff['differing_elements']:
            first_bit = row['phase']
        if first_excess is None and control is not None and diff[key] > control[key]:
            first_excess = row['phase']
    return dict(first_observed_bit_difference=first_bit, first_observed_above_self_control=first_excess,
                scope='only observed checkpoints; descriptive screen, not formal noninferiority')

"""Small, stdlib-only teaching oracles; NOT a PhysGaussian implementation."""
import itertools
import math


def quadratic_weights(fraction):
    return (0.5 * (1.5 - fraction)**2, 0.75 - (fraction - 1)**2, 0.5 * (fraction - 0.5)**2)


def stencil(position, dx):
    if not math.isfinite(dx) or dx <= 0 or len(position) != 3 or not all(math.isfinite(v) for v in position):
        raise ValueError('Need finite 3D position and positive grid spacing')
    base = [math.floor(x / dx - 0.5) for x in position]
    weights = [quadratic_weights(position[d] / dx - base[d]) for d in range(3)]
    return [(tuple(base[d] + offset[d] for d in range(3)), math.prod(weights[d][offset[d]] for d in range(3)))
            for offset in itertools.product(range(3), repeat=3)]


def p2g_pic(particles, dx):
    grid = {}
    for position, mass, velocity in particles:
        if mass <= 0 or not math.isfinite(mass) or len(velocity) != 3 or not all(math.isfinite(v) for v in velocity):
            raise ValueError('Invalid mass or velocity')
        for node, weight in stencil(position, dx):
            cell = grid.setdefault(node, [0., [0., 0., 0.]])
            cell[0] += mass * weight
            for d in range(3):
                cell[1][d] += mass * velocity[d] * weight
    return grid


def g2p_pic(position, grid, dx):
    return [sum(w * grid[node][1][d] / grid[node][0] for node, w in stencil(position, dx)
                if node in grid and grid[node][0] > 0) for d in range(3)]


def deform_covariance(F, covariance):
    return [[sum(F[i][a] * covariance[a][b] * F[j][b] for a in range(3) for b in range(3))
             for j in range(3)] for i in range(3)]


def composite(samples, background):
    """Front-to-back alpha blend; samples are already depth-sorted."""
    transmittance, color = 1., [0., 0., 0.]
    for alpha, rgb in samples:
        if not 0 <= alpha <= 1:
            raise ValueError('Alpha outside [0,1]')
        for d in range(3):
            color[d] += transmittance * alpha * rgb[d]
        transmittance *= 1 - alpha
    return [color[d] + transmittance * background[d] for d in range(3)]


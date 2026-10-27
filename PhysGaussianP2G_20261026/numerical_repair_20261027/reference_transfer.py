"""Small FP64 CPU mathematical oracle for interior quadratic MPM transfers.
Not a bitwise Warp emulator and not a replacement physical ground truth.
"""
import itertools
import math
import numpy as np


def stencil(position, dx, grid):
    z = np.asarray(position, dtype=np.float64)/dx
    base = np.trunc(z-.5).astype(np.int64)  # official code truncates, does not floor
    if (base < 0).any() or (base+2 >= grid).any():
        raise ValueError('out-of-bounds interpolation stencil')
    f = z-base
    w = np.stack([.5*(1.5-f)**2, .75-(f-1)**2, .5*(f-.5)**2], axis=1)
    dw = np.stack([f-1.5, -2*(f-1), f-.5], axis=1)/dx
    for offsets in itertools.product(range(3), repeat=3):
        weight = math.prod(w[a, offsets[a]] for a in range(3))
        grad = np.array([dw[a, offsets[a]]*math.prod(w[b, offsets[b]] for b in range(3) if b != a) for a in range(3)])
        yield tuple(base+offsets), weight, (np.array(offsets)-f)*dx, grad


def transfer(x, v, mass, C, stress, vol, dx, grid, dt, damping=0):
    gm, q = np.zeros((grid,)*3), np.zeros((grid,)*3+(3,))
    for p in range(len(x)):
        ce = (1-damping)*C[p]+damping/2*(C[p]-C[p].T) if damping >= -.001 else np.zeros((3,3))
        for node, w, dp, grad in stencil(x[p], dx, grid):
            gm[node] += w*mass[p]
            q[node] += w*mass[p]*(v[p]+ce@dp)-dt*vol[p]*(stress[p]@grad)
    return gm, q


def gather(x, velocity_grid, dx, grid):
    v, C, grad = np.zeros((len(x),3)), np.zeros((len(x),3,3)), np.zeros((len(x),3,3))
    for p in range(len(x)):
        for node, w, dp, dw in stencil(x[p], dx, grid):
            u = velocity_grid[node]
            v[p] += w*u
            C[p] += 4*w/dx**2*np.outer(u, dp)
            grad[p] += np.outer(u, dw)
    return v, C, grad


def local_sum(values, mode):
    values = np.asarray(values, dtype=np.float32)
    if mode == 'fp64':
        return np.float32(sum(float(x) for x in values))
    if mode == 'compensated':
        total, correction = np.float32(0), np.float32(0)
        for x in values:
            t = np.float32(total+x)
            correction = np.float32(correction+((total-t)+x if abs(total)>=abs(x) else (x-t)+total))
            total = t
        return np.float32(total+correction)
    if mode == 'tree':
        a = values.copy()
        for offset in [16,8,4,2,1]:
            old=a.copy()
            for i in range(len(a)-offset):a[i]=np.float32(old[i]+old[i+offset])
        return a[0]
    raise ValueError(mode)

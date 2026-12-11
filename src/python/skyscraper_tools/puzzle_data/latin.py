"""Uniform Latin squares with the Jacobson-Matthews Markov chain.

The chain walks over proper and improper Latin squares (incidence cubes with
at most one -1 entry). It is ergodic for every order and its stationary
distribution is uniform on the proper squares (Jacobson and Matthews,
J. Combin. Des. 4 (1996)). Samples are taken at fixed checkpoints, and a
checkpoint that falls on an improper square is skipped. Waiting for the next
proper square instead would favour squares with few intercalates (2x2
subsquares): for order 5 it gave 13.7% instead of 10.7% cyclic-type squares.
The cycle-switch chain of skyscraper_tools/generation/generator.py is not ergodic: for
order 5 it never reaches the squares isotopic to the cyclic group (10.7% of
all order-5 squares), whose symbol pairs all form single cycles.

Randomness comes from NumPy Generators as uint32 triples, one triple per
step, so the output depends only on the seed. Numba, when installed, only
compiles the same kernel; results are identical with and without it.
"""

import numpy as np

try:
    from numba import njit
    HAVE_NUMBA = True
except ImportError:  # pragma: no cover - depends on the environment
    HAVE_NUMBA = False

    def njit(*args, **kwargs):
        if args and callable(args[0]):
            return args[0]
        return lambda function: function

# Steps per chain, in units of n**3, the size of the incidence cube.
BURN_IN_CUBES = 20
GAP_CUBES = 2
CHAIN_LENGTH = 100
_RANDOM_BLOCK = 1 << 16


@njit(cache=False)
def _second(cube, a, b, c, axis, bit):
    """Index of the first (bit 0) or second (bit 1) +1 entry on a cube line."""
    n = cube.shape[0]
    seen = 0
    for i in range(n):
        if axis == 0:
            value = cube[i, b, c]
        elif axis == 1:
            value = cube[a, i, c]
        else:
            value = cube[a, b, i]
        if value == 1:
            if seen == bit:
                return i
            seen += 1
    return -1


@njit(cache=False)
def _walk(cube, state, rand, out, burn_in, gap):
    """Advance one chain; returns the number of random triples consumed.

    state = [improper, r, c, s, steps_left, samples_done]. When steps_left
    reaches 0 the state is a checkpoint: a proper square is written as values
    1..n into out[samples_done], an improper one is skipped, and steps_left
    restarts at gap.
    """
    n = cube.shape[0]
    count = out.shape[0]
    used = 0
    while state[5] < count:
        if state[4] == 0:
            if state[0] == 0:
                k = state[5]
                for r in range(n):
                    for c in range(n):
                        for s in range(n):
                            if cube[r, c, s] == 1:
                                out[k, r * n + c] = s + 1
                state[5] = k + 1
            state[4] = gap
            continue
        if used == rand.shape[0]:
            break
        u0 = np.int64(rand[used, 0])
        u1 = np.int64(rand[used, 1])
        u2 = np.int64(rand[used, 2])
        used += 1
        if state[0] == 0:
            r = (u0 * n) >> 32
            c = (u1 * n) >> 32
            current = _second(cube, r, c, 0, 2, 0)
            s = (u2 * (n - 1)) >> 32
            if s >= current:
                s += 1
            r1 = _second(cube, 0, c, s, 0, 0)
            c1 = _second(cube, r, 0, s, 1, 0)
            s1 = current
        else:
            r = state[1]
            c = state[2]
            s = state[3]
            r1 = _second(cube, 0, c, s, 0, u0 & 1)
            c1 = _second(cube, r, 0, s, 1, u1 & 1)
            s1 = _second(cube, r, c, 0, 2, u2 & 1)
        cube[r, c, s] += 1
        cube[r, c1, s1] += 1
        cube[r1, c, s1] += 1
        cube[r1, c1, s] += 1
        cube[r, c, s1] -= 1
        cube[r, c1, s] -= 1
        cube[r1, c, s] -= 1
        cube[r1, c1, s1] -= 1
        if cube[r1, c1, s1] < 0:
            state[0] = 1
            state[1] = r1
            state[2] = c1
            state[3] = s1
        else:
            state[0] = 0
        if state[4] > 0:
            state[4] -= 1
    return used


def sample_chain(size, count, rng, *, burn_in=None, gap=None):
    """Return (count, size*size) uint8 Latin squares from one fresh chain.

    The chain starts at the cyclic square, runs burn_in steps and then visits
    a checkpoint every gap steps, keeping the checkpoints that are proper.
    Defaults scale with size**3.
    """
    if not 1 <= size <= 9 or count < 0:
        raise ValueError("size must be in 1..9 and count non-negative")
    burn_in = BURN_IN_CUBES * size ** 3 if burn_in is None else burn_in
    gap = GAP_CUBES * size ** 3 if gap is None else gap
    if burn_in < 0 or gap < 1:
        raise ValueError("burn_in must be >= 0 and gap >= 1")
    out = np.zeros((count, size * size), dtype=np.uint8)
    if size == 1:
        out[:] = 1
        return out
    index = np.arange(size)
    cube = np.zeros((size, size, size), dtype=np.int8)
    cube[index[:, None], index[None, :], (index[:, None] + index[None, :]) % size] = 1
    state = np.array([0, 0, 0, 0, burn_in, 0], dtype=np.int64)
    while state[5] < count:
        rand = rng.integers(0, 1 << 32, size=(_RANDOM_BLOCK, 3), dtype=np.uint32)
        _walk(cube, state, rand, out, burn_in, gap)
    return out

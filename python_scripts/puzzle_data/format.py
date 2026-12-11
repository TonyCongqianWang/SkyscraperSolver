"""Binary layout shared by the generator, the reader and `verify`.

Everything here is pure NumPy. A puzzle of size n is described by a vector
of length 4n + n*n: first the 4n visibility clues in CLI order (top, bottom,
left, right; top/bottom listed from column 0, left/right from row 0), then the
n*n cells in row-major order. Hidden entries are 0.
"""

import numpy as np

FORMAT_VERSION = 1
GROUPS = {"le7": (5, 6, 7), "s8": (8,), "s9": (9,)}
SPLITS = ("train", "val", "benchmark")
MAX_SIZE = 9


def bits_for(size):
    """Bits needed for a value in 0..size: 3 for sizes 4-7, 4 for 8-9."""
    return max(1, int(size).bit_length())


def group_bits(group):
    return max(bits_for(size) for size in GROUPS[group])


def packed_length(count, bits):
    return (count * bits + 7) // 8


def mask_bytes(size):
    return packed_length(4 * size + size * size, 1)


def pack_values(values, bits):
    """Pack rows of small unsigned integers into a little-endian bit stream.

    `values` has shape (rows, count) (or (count,)) with every entry below
    2**bits. Value i of a row occupies bits [i*bits, (i+1)*bits) of the row's
    stream, least significant bit first, and bit k of the stream is bit
    k % 8 of byte k // 8. Unused high bits of the last byte are zero. The
    result has shape (rows, ceil(count*bits/8)) and dtype uint8.
    """
    values = np.asarray(values)
    if not 1 <= bits <= 8:
        raise ValueError("bits must be in 1..8")
    if values.size and (values.min() < 0 or values.max() >= 1 << bits):
        raise ValueError(f"values do not fit in {bits} bits")
    flat = values.ndim == 1
    values = np.atleast_2d(values).astype(np.uint8, copy=False)
    shifts = np.arange(bits, dtype=np.uint8)
    stream = ((values[:, :, None] >> shifts) & 1).reshape(values.shape[0], -1)
    packed = np.packbits(stream, axis=1, bitorder="little")
    return packed[0] if flat else packed


def unpack_values(packed, bits, count):
    """Inverse of pack_values: (rows, nbytes) uint8 -> (rows, count) uint8."""
    packed = np.asarray(packed, dtype=np.uint8)
    flat = packed.ndim == 1
    packed = np.atleast_2d(packed)
    if packed.shape[1] != packed_length(count, bits):
        raise ValueError("packed width does not match count and bits")
    stream = np.unpackbits(packed, axis=1, count=count * bits, bitorder="little")
    weights = (1 << np.arange(bits, dtype=np.uint8)).astype(np.uint8)
    values = (stream.reshape(packed.shape[0], count, bits) * weights).sum(
        axis=2, dtype=np.uint8)
    return values[0] if flat else values


def clue_lines(size):
    """(4n, n) cell indices of every clue's line, in viewing order."""
    grid = np.arange(size * size).reshape(size, size)
    return np.concatenate([grid.T, grid.T[:, ::-1], grid, grid[:, ::-1]])


def visibility_clues(squares):
    """Full clues (rows, 4n) uint8 of squares given as (rows, n*n) values 1..n."""
    squares = np.asarray(squares)
    size = int(round(squares.shape[1] ** 0.5))
    lines = squares[:, clue_lines(size)]
    peaks = lines == np.maximum.accumulate(lines, axis=2)
    return peaks.sum(axis=2, dtype=np.uint8)


def is_latin(squares, size):
    """Boolean per row: every row and column is a permutation of 1..n."""
    grid = np.asarray(squares).reshape(-1, size, size)
    target = np.arange(1, size + 1)
    rows = np.sort(grid, axis=2)
    cols = np.sort(grid, axis=1)
    return ((rows == target).all(axis=(1, 2))
            & (cols == target[:, None]).all(axis=(1, 2)))


def _grid_transforms(size):
    grid = np.arange(size * size).reshape(size, size)
    out = []
    for flipped in (grid, grid.T):
        for turns in range(4):
            out.append(np.rot90(flipped, turns).ravel())
    return out


def symmetry_permutations(size):
    """(8, 4n + n*n) index arrays for the dihedral symmetries of a puzzle.

    Row g maps a puzzle vector v to its transform v[perm[g]]: cell (r, c) of
    the transformed grid comes from the original cell the symmetry moves
    there, and every clue follows its line. Row 0 is the identity. Values
    are not relabelled: visibility depends on their order.
    """
    lines = clue_lines(size)
    index = {tuple(line): i for i, line in enumerate(lines)}
    perms = []
    for cells in _grid_transforms(size):
        clues = [index[tuple(cells[line])] for line in lines]
        perms.append(np.concatenate([clues, 4 * size + cells]))
    return np.array(perms, dtype=np.intp)


def _lexicographic_min(words):
    """Row-wise lexicographic minimum of (rows, k, w) uint64 -> (rows, w)."""
    alive = np.ones(words.shape[:2], dtype=bool)
    sentinel = np.uint64(np.iinfo(np.uint64).max)
    for column in range(words.shape[2]):
        values = np.where(alive, words[:, :, column], sentinel)
        alive &= values == values.min(axis=1, keepdims=True)
    return words[np.arange(words.shape[0]), alive.argmax(axis=1)]


def _words(values):
    """Pack (..., L) uint8 values below 16 into big-endian 4-bit uint64 words.

    Comparing the word tuples compares the value vectors lexicographically.
    """
    length = values.shape[-1]
    width = -(-length // 16)
    padded = np.zeros(values.shape[:-1] + (width * 16,), dtype=np.uint8)
    padded[..., :length] = values
    nibbles = (padded[..., 0::2] << 4) | padded[..., 1::2]
    return nibbles.view(">u8").astype(np.uint64)


def canonical_words(vectors, perms, chunk=1 << 15):
    """Canonical form of (rows, L) vectors under the given index permutations.

    Returns (rows, ceil(L/16)) uint64 words of the lexicographically smallest
    transform, so equal outputs mean equal orbits. Works in chunks of rows to
    bound memory.
    """
    vectors = np.asarray(vectors, dtype=np.uint8)
    width = -(-vectors.shape[1] // 16)
    out = np.empty((vectors.shape[0], width), dtype=np.uint64)
    for start in range(0, vectors.shape[0], chunk):
        part = vectors[start:start + chunk]
        out[start:start + chunk] = _lexicographic_min(_words(part[:, perms]))
    return out


_MIX1 = np.uint64(0xBF58476D1CE4E5B9)
_MIX2 = np.uint64(0x94D049BB133111EB)
_GOLDEN = np.uint64(0x9E3779B97F4A7C15)


def _splitmix(x):
    x = x ^ (x >> np.uint64(30))
    x = x * _MIX1
    x = x ^ (x >> np.uint64(27))
    x = x * _MIX2
    return x ^ (x >> np.uint64(31))


def hash_words(words, salt):
    """64-bit hash of each row of uint64 words, salted (e.g. by size)."""
    with np.errstate(over="ignore"):
        state = np.full(words.shape[0], np.uint64(salt) * _GOLDEN, dtype=np.uint64)
        for column in range(words.shape[1]):
            state = _splitmix(state ^ words[:, column]) + _GOLDEN
        return _splitmix(state)


def puzzle_vectors(squares, clues, masks, size):
    """Shown puzzle vectors from full squares/clues and (rows, L) bool masks."""
    full = np.concatenate([clues, squares], axis=1)
    return np.where(masks, full, 0).astype(np.uint8)

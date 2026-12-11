"""Masks as a pure function of (seed, square_id, attempt): mask RNG splitmix64-v1.

Only unsigned 64-bit integer arithmetic (wrapping), shifts and comparisons
are used, so the stream is the same on every platform and NumPy version.
SPEC and SELECTION below define the algorithm exactly; they are also stored
in every database's meta table. reference_mask is a scalar reimplementation.
"""

import numpy as np

MASK_RNG = "splitmix64-v1"
SPEC = """\
Algorithm, for a square of size n with C = 4n clues and G = n*n cells:

  mix64(z):  z ^= z >> 30; z *= 0xBF58476D1CE4E5B9
             z ^= z >> 27; z *= 0x94D049BB133111EB; z ^= z >> 31
  key      = mix64(mix64(mix64(seed mod 2**64) ^ square_id) ^ attempt)
  word(c)  = mix64(key + (c + 1) * 0x9E3779B97F4A7C15),  c = 0, 1, 2, ...

  Words are consumed in order. word(0) gives k_removed = min(ctz(word), C)
  and word(1) gives k_shown = min(ctz(word), G), where ctz is the number of
  trailing zero bits (64 for a zero word), so P(k) = 2**-(k+1) before the
  cap. Then a partial Fisher-Yates shuffle of [0, 1, ..., C-1] picks the
  hidden clues: for j in 0..k_removed-1, swap entries j and j + r with
  r = bounded(C - j), and entry j is the j-th hidden clue. The same with
  [0, ..., G-1] and k_shown picks the shown cells. bounded(m) takes
  x = next word >> 32 and returns x mod m if x < floor(2**32 / m) * m;
  otherwise it rejects x and takes the next word.

  The mask has L = C + G bits: bit i < C is set when clue i is shown and
  bit C + p is set when cell p is shown as a given. In memory bit i is bit
  i % 64 of uint64 word i // 64.
"""
SELECTION = """\
Mask selection for one square (shared by the generator and the reader):
try attempt = 0, 1, 2, ... in order. Skip an attempt listed in mask_skips.
Skip an attempt whose mask is the image of the mask of an already accepted
attempt under a symmetry that maps the square (as a grid) onto itself; the
identity always does, so repeated masks are skipped. Otherwise accept it.
Accepted attempts get mask indices 0, 1, 2, ... in order, up to
masks_per_square. The generator lists in mask_skips every other attempt
before the last accepted one whose puzzle equals, under the 8 symmetries, a
puzzle accepted earlier in (square_id, attempt) order: usually a puzzle of
another square, rarely one of the same square under a symmetry that does
not fix the square.
"""
_U64 = (1 << 64) - 1
_GAMMA = 0x9E3779B97F4A7C15
_MIX1 = 0xBF58476D1CE4E5B9
_MIX2 = 0x94D049BB133111EB
_DEBRUIJN = 0x03F79D71B4CB0A89
_CTZ = np.zeros(64, dtype=np.int64)
for _bit in range(64):
    _CTZ[((_DEBRUIJN << _bit) & _U64) >> 58] = _bit
_S30, _S27, _S31, _S32, _S58 = (np.uint64(s) for s in (30, 27, 31, 32, 58))


def mix64(z):
    """SplitMix64 finalizer on a uint64 array (wrapping arithmetic)."""
    with np.errstate(over="ignore"):
        z = z ^ (z >> _S30)
        z = z * np.uint64(_MIX1)
        z = z ^ (z >> _S27)
        z = z * np.uint64(_MIX2)
        return z ^ (z >> _S31)


def stream_keys(seed, square_ids, attempts):
    ids = np.asarray(square_ids, dtype=np.int64).astype(np.uint64)
    tries = np.asarray(attempts, dtype=np.int64).astype(np.uint64)
    base = mix64(np.full(ids.shape, int(seed) & _U64, dtype=np.uint64))
    return mix64(mix64(base ^ ids) ^ tries)


def _word(keys, counters):
    with np.errstate(over="ignore"):
        return mix64(keys + (counters.astype(np.uint64) + np.uint64(1)) * np.uint64(_GAMMA))


def _ctz(words):
    with np.errstate(over="ignore"):
        low = words & (~words + np.uint64(1))
        out = _CTZ[((low * np.uint64(_DEBRUIJN)) >> _S58).astype(np.int64)]
    out[words == 0] = 64
    return out


def _bounded(keys, counters, rows, m):
    """Unbiased draws in [0, m) for rows; advances counters[rows]."""
    limit = ((1 << 32) // m) * m
    out = np.empty(rows.size, dtype=np.int64)
    pending = np.arange(rows.size)
    while pending.size:
        target = rows[pending]
        x = (_word(keys[target], counters[target]) >> _S32).astype(np.int64)
        counters[target] += 1
        good = x < limit
        out[pending[good]] = x[good] % m
        pending = pending[~good]
    return out


def _fisher_yates(keys, counters, counts, m):
    """Yield (rows, positions) for step j of a partial Fisher-Yates over range(m).

    The deck starts as the identity, so step 0 picks r directly; a deck is
    kept only for the rows that need a second step.
    """
    rows = np.flatnonzero(counts > 0)
    if not rows.size:
        return
    first = _bounded(keys, counters, rows, m)
    yield rows, first
    later = np.flatnonzero(counts[rows] > 1)
    if not later.size:
        return
    deck = np.tile(np.arange(m, dtype=np.uint8), (later.size, 1))
    index = np.arange(later.size)
    deck[index, first[later]] = 0
    deck[index, 0] = first[later]
    need = counts[rows[later]]
    rows = rows[later]
    active = index
    for j in range(1, int(need.max())):
        active = active[need[active] > j]
        swap = j + _bounded(keys, counters, rows[active], m - j)
        chosen = deck[active, swap]
        deck[active, swap] = deck[active, j]
        deck[active, j] = chosen
        yield rows[active], chosen.astype(np.int64)


def draw_words(seed, square_ids, attempts, size):
    """Mask words (M, ceil(L/64)) uint64 for each (square_id, attempt)."""
    clues, cells = 4 * size, size * size
    width = -(-(clues + cells) // 64)
    keys = stream_keys(seed, square_ids, attempts)
    count = keys.size
    removed = np.minimum(_ctz(_word(keys, np.zeros(count, np.int64))), clues)
    shown = np.minimum(_ctz(_word(keys, np.ones(count, np.int64))), cells)
    counters = np.full(count, 2, dtype=np.int64)
    words = np.repeat(full_clue_words(size)[None, :], count, axis=0)
    for rows, position in _fisher_yates(keys, counters, removed, clues):
        words[rows, position >> 6] &= ~(np.uint64(1) << (position & 63).astype(np.uint64))
    for rows, position in _fisher_yates(keys, counters, shown, cells):
        position = position + clues
        words[rows, position >> 6] |= np.uint64(1) << (position & 63).astype(np.uint64)
    return words


def words_to_bits(words, length):
    """(M, W) uint64 mask words -> (M, length) bool."""
    raw = np.ascontiguousarray(words.astype("<u8")).view(np.uint8)
    return np.unpackbits(raw, axis=1, count=length, bitorder="little").astype(bool)


def bits_to_words(bits):
    bits = np.asarray(bits, dtype=bool)
    width = -(-bits.shape[1] // 64)
    padded = np.zeros((bits.shape[0], width * 64), dtype=bool)
    padded[:, :bits.shape[1]] = bits
    packed = np.packbits(padded, axis=1, bitorder="little")
    return packed.view("<u8").astype(np.uint64)


def reference_mask(seed, square_id, attempt, size):
    """Scalar pure-Python reimplementation of draw_words, for tests and docs.

    Returns (k_removed, k_shown, hidden clue list, shown cell list) in draw order.
    """
    def mix(z):
        z ^= z >> 30
        z = (z * _MIX1) & _U64
        z ^= z >> 27
        z = (z * _MIX2) & _U64
        return z ^ (z >> 31)

    key = mix(mix(mix(seed & _U64) ^ square_id) ^ attempt)
    counter = 0

    def word():
        nonlocal counter
        counter += 1
        return mix((key + counter * _GAMMA) & _U64)

    def ctz(z):
        return 64 if z == 0 else (z & -z).bit_length() - 1

    def bounded(m):
        limit = ((1 << 32) // m) * m
        while True:
            x = word() >> 32
            if x < limit:
                return x % m

    def pick(k, m):
        deck = list(range(m))
        for j in range(k):
            r = j + bounded(m - j)
            deck[j], deck[r] = deck[r], deck[j]
        return deck[:k]

    clues, cells = 4 * size, size * size
    removed = min(ctz(word()), clues)
    shown = min(ctz(word()), cells)
    return removed, shown, pick(removed, clues), pick(shown, cells)


def stabilizers(squares, perms, size):
    """(S, 8) bool: symmetry g maps square s onto itself (row 0 is identity)."""
    cells = perms[:, 4 * size:] - 4 * size
    squares = np.asarray(squares)
    return (squares[:, None, :] == squares[:, cells]).all(axis=2)


def local_keys(words, owner, stabilizer, perms, size):
    """Per-mask key that is equal exactly for masks of one square that some
    self-symmetry of that square maps onto each other.

    owner (M,) indexes rows of stabilizer (S, 8). For a square whose only
    self-symmetry is the identity the key is the mask words themselves;
    otherwise it is the smallest word tuple over the self-symmetries.
    """
    keys = words.copy()
    codes = np.packbits(stabilizer, axis=1, bitorder="little")[:, 0]
    length = 4 * size + size * size
    for code in np.unique(codes[owner]):
        if code == 1:
            continue
        rows = np.flatnonzero(codes[owner] == code)
        group = perms[np.flatnonzero(stabilizer[np.flatnonzero(codes == code)[0]])]
        bits = words_to_bits(words[rows], length)
        moved = np.stack([bits_to_words(bits[:, perm]) for perm in group], axis=1)
        keys[rows] = _lexicographic_min_rows(moved)
    return keys


def _lexicographic_min_rows(words):
    alive = np.ones(words.shape[:2], dtype=bool)
    sentinel = np.uint64(np.iinfo(np.uint64).max)
    for column in range(words.shape[2]):
        values = np.where(alive, words[:, :, column], sentinel)
        alive &= values == values.min(axis=1, keepdims=True)
    return words[np.arange(words.shape[0]), alive.argmax(axis=1)]


def first_occurrences(groups, keys):
    """Bool per row: no earlier row has the same group and key words.

    Rows are taken in their given order. Exact: hash ties are re-checked.
    """
    from .format import hash_words
    if not groups.size:
        return np.zeros(0, dtype=bool)
    combined = np.concatenate([groups.astype(np.uint64)[:, None], keys], axis=1)
    hashes = hash_words(combined, 0x5eed)
    order = np.argsort(hashes, kind="stable")
    ranked = hashes[order]
    first = np.ones(groups.size, dtype=bool)
    same = np.flatnonzero(ranked[1:] == ranked[:-1])
    if not same.size:
        return first
    exact = (combined[order[same + 1]] == combined[order[same]]).all(axis=1)
    if exact.all():
        first[order[same + 1]] = False
        return first
    # A 64-bit hash collision between different keys: resolve exactly.
    seen = set()
    for row in range(groups.size):
        token = combined[row].tobytes()
        first[row] = token not in seen
        seen.add(token)
    return first


def select(owner, attempts, keys, skipped, quota, size):
    """Apply the mask selection rule to candidate attempts.

    Rows must be ordered by (owner, attempt) and cover each owner's attempts
    0..A-1 without gaps. Returns (accepted bool, mask_index int64, -1 if
    not accepted).
    """
    valid = ~skipped
    first = np.zeros(owner.size, dtype=bool)
    # The full-clue, no-given mask is the most frequent repeat and maps to
    # itself under every symmetry: keep only its first valid attempt per owner.
    full = (keys == full_clue_words(size)).all(axis=1) & valid
    rows = np.flatnonzero(full)
    if rows.size:
        first[rows] = np.r_[True, owner[rows][1:] != owner[rows][:-1]]
    rows = np.flatnonzero(valid & ~full)
    first[rows] = first_occurrences(owner[rows], keys[rows])
    ok = valid & first
    rank = _rank_within(owner, ok)
    accepted = ok & (rank < quota)
    return accepted, np.where(accepted, rank, -1)


def full_clue_words(size):
    """Mask words of the mask that shows every clue and no cell."""
    full = np.zeros(-(-(4 * size + size * size) // 64), dtype=np.uint64)
    for bit in range(4 * size):
        full[bit >> 6] |= np.uint64(1 << (bit & 63))
    return full


def _rank_within(owner, flags):
    """0-based running count of flags within each owner (rows grouped by owner)."""
    total = np.cumsum(flags) - flags
    starts = np.flatnonzero(np.r_[True, owner[1:] != owner[:-1]])
    lengths = np.diff(np.r_[starts, owner.size])
    return total - np.repeat(total[starts], lengths)


def skip_codes(square_ids, attempts):
    """Sortable uint64 code of (square_id, attempt) pairs for skip lookups."""
    return ((np.asarray(square_ids, dtype=np.int64).astype(np.uint64) << np.uint64(24))
            | np.asarray(attempts, dtype=np.int64).astype(np.uint64))


def in_sorted(values, sorted_values):
    if not sorted_values.size:
        return np.zeros(values.shape, dtype=bool)
    where = np.minimum(np.searchsorted(sorted_values, values), sorted_values.size - 1)
    return sorted_values[where] == values


def candidates(budget):
    """owner and attempt arrays for attempts 0..budget[i]-1 of every owner i."""
    owner = np.repeat(np.arange(budget.size), budget)
    starts = np.cumsum(budget) - budget
    return owner, np.arange(owner.size) - np.repeat(starts, budget)


def initial_budget(needed):
    """Attempts to try first: about 1.4 attempts per mask are needed on average."""
    return np.asarray(needed, dtype=np.int64) * 7 // 5 + 12


def accepted_masks(seed, ids, squares, size, needed, skips, quota, perms):
    """Run the selection rule for each square until it has needed[i] masks.

    ids (S,) square ids, squares (S, n*n), needed (S,) in 1..quota, skips a
    sorted array of skip_codes. Returns (owner, mask_index, attempt, words)
    for the first needed[i] masks of every square i, ordered by owner and
    mask index.
    """
    ids = np.asarray(ids, dtype=np.int64)
    needed = np.asarray(needed, dtype=np.int64)
    stabilizer = stabilizers(squares, perms, size)
    budget = initial_budget(needed)
    pending = np.arange(ids.size)
    parts = []
    while pending.size:
        owner, attempt = candidates(budget[pending])
        sids = ids[pending][owner]
        words = draw_words(seed, sids, attempt, size)
        keys = local_keys(words, owner, stabilizer[pending], perms, size)
        skipped = in_sorted(skip_codes(sids, attempt), skips)
        accepted, index = select(owner, attempt, keys, skipped, quota, size)
        count = np.bincount(owner[accepted], minlength=pending.size)
        enough = count >= needed[pending]
        keep = np.flatnonzero(accepted & enough[owner] & (index < needed[pending][owner]))
        parts.append((pending[owner[keep]], index[keep], attempt[keep], words[keep]))
        pending = pending[~enough]
        budget[pending] *= 2
        if pending.size and budget[pending].max() > 1 << 20:
            raise RuntimeError("could not find enough distinct masks")
    if len(parts) == 1:
        return parts[0]
    owner = np.concatenate([part[0] for part in parts])
    index = np.concatenate([part[1] for part in parts])
    order = np.lexsort((index, owner))
    return (owner[order], index[order], np.concatenate([p[2] for p in parts])[order],
            np.concatenate([p[3] for p in parts])[order])

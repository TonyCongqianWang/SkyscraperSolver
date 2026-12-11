"""Masks as a pure function of (seed, square_id, attempt): mask RNG splitmix64-v2.

Only unsigned 64-bit integer arithmetic (wrapping), shifts and comparisons
are used, so the stream is the same on every platform and NumPy version.
SPEC and SELECTION below define the algorithm exactly; they are also stored
in every database's meta table. reference_mask is a scalar reimplementation.
"""

import numpy as np

MASK_RNG = "splitmix64-v2"
MASK_COUNT = "geometric pool/20"
# Count distribution: failures before the first success, success iff a
# uniform u in [0, COUNT_SCALE + pool) is below COUNT_SCALE.
COUNT_SCALE = 20
SPEC = """\
Algorithm, for a square of size n with C = 4n clues and G = n*n cells:

  mix64(z):  z ^= z >> 30; z *= 0xBF58476D1CE4E5B9
             z ^= z >> 27; z *= 0x94D049BB133111EB; z ^= z >> 31
  key      = mix64(mix64(mix64(seed mod 2**64) ^ square_id) ^ attempt)
  word(c)  = mix64(key + (c + 1) * 0x9E3779B97F4A7C15),  c = 0, 1, 2, ...

  Words are consumed in order by bounded(M), for 1 <= M <= 2**56: it takes
  x = next word and returns x mod M if x < 2**64 - (2**64 mod M); otherwise
  it rejects x and takes the next word. A draw u = bounded(b0 * b1 * ...)
  yields independent uniform digits d_i in [0, b_i) by mixed radix:
  d_0 = u mod b0, u = u div b0, d_1 = u mod b1, and so on. block(b0, b1, ...)
  takes the longest prefix of the bases whose product is <= 2**56.

  count(pool): b = 20 + pool, k = 0. Repeat: draw digits for the block
  (b, b, b, ...); for each digit in turn, return k if it is < 20 (a
  success), else k += 1 and return pool if k == pool. Before the cap this
  is geometric on {0, 1, 2, ...} with success probability p = 20 / (20 +
  pool), so P(k) = p * (1 - p)**k and the mean is pool / 20; the cap gives
  min(K, pool). Trials are exact rational coin flips; unused digits of the
  last draw are discarded. count(0) = 0 draws nothing.

  pick(k, m): a partial Fisher-Yates shuffle of deck = [0, 1, ..., m-1]
  with j = 0. While j < k: draw digits for the block (m - j, m - j - 1,
  ..., m - k + 1); for each digit r in turn: swap deck[j] and deck[j + r],
  j += 1. The picked items are deck[0..k-1] in order.

  k_removed = count(C), then k_shown = count(G), then the hidden clues are
  pick(k_removed, C) and the shown cells are pick(k_shown, G).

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
_S30, _S27, _S31, _S32 = (np.uint64(s) for s in (30, 27, 31, 32))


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


_BLOCK_LIMIT = 1 << 56
_U64_RANGE = 1 << 64


def _block(bases):
    """Length and product of the longest prefix of bases with product <= 2**56."""
    product, length = 1, 0
    for base in bases:
        if product * base > _BLOCK_LIMIT:
            break
        product *= base
        length += 1
    return length, product


def _last_accepted(m):
    """Largest accepted word for bounded(m): 2**64 - 1 - (2**64 mod m)."""
    return _U64 - (_U64_RANGE % m)


def _bounded64(keys, counters, rows, ranges, last):
    """Unbiased draws in [0, ranges[i]) for rows; ranges and last are uint64 arrays."""
    x = _word(keys[rows], counters[rows])
    counters[rows] += 1
    out = x % ranges
    pending = np.flatnonzero(x > last)  # probability below 2**-8 per word
    while pending.size:
        target = rows[pending]
        x = _word(keys[target], counters[target])
        counters[target] += 1
        good = x <= last[pending]
        out[pending[good]] = x[good] % ranges[pending[good]]
        pending = pending[~good]
    return out


def _count(keys, counters, pool):
    """Capped geometric counts with mean pool/20, exactly (see SPEC)."""
    count = np.zeros(keys.size, dtype=np.int64)
    if pool == 0:
        return count
    base = np.uint64(COUNT_SCALE + pool)
    length, product = _block([COUNT_SCALE + pool] * 64)
    ranges = np.full(keys.size, product, dtype=np.uint64)
    last = np.full(keys.size, _last_accepted(product), dtype=np.uint64)
    active = np.arange(keys.size)
    while active.size:
        draws = _bounded64(keys, counters, active, ranges[:active.size], last[:active.size])
        # index into active, remaining digits and the count so far, for rows still failing
        index, k = np.arange(active.size), count[active]
        for _ in range(length):
            fail = draws % base >= COUNT_SCALE
            index, draws, k = index[fail], draws[fail] // base, k[fail] + 1
            count[active[index]] = k
            going = k < pool
            index, draws, k = index[going], draws[going], k[going]
            if not index.size:
                break
        active = active[index]
    return count


def _fisher_yates(keys, counters, counts, m):
    """Yield (rows, positions) for each step j of the partial Fisher-Yates over range(m).

    Rows are ordered by decreasing count, so the rows still drawing at step j
    are a prefix. The deck is kept sparse: column i records the position
    written at step i and its new value; a later column overrides an
    earlier one, and an unrecorded position holds its own index.
    """
    rows = np.flatnonzero(counts > 0)
    if not rows.size:
        return
    order = -counts[rows]
    # Counts are at most 81 here; a stable sort of int8 keys is a fast radix sort.
    rows = rows[np.argsort(order.astype(np.int8) if m < 128 else order, kind="stable")]
    need = counts[rows]
    descending = -need
    written, values = [], []

    def lookup(position, live):
        value = np.broadcast_to(position, (live,)).copy()
        for where, what in zip(written, values):
            hit = where[:live] == position
            value[hit] = what[:live][hit]
        return value

    j = 0
    while j < need[0]:
        active = int(np.searchsorted(descending, -j, side="left"))
        full, _ = _block(range(m - j, 0, -1))
        # Block for a row that needs t more items: the first min(t, full) bases.
        blocks = [_block(range(m - j, m - j - t, -1)) for t in range(1, full + 1)]
        range_table = np.array([product for _, product in blocks], dtype=np.uint64)
        last_table = np.array([_last_accepted(product) for _, product in blocks], dtype=np.uint64)
        index = np.minimum(need[:active] - j, full) - 1
        draws = _bounded64(keys, counters, rows[:active], range_table[index], last_table[index])
        for step in range(j, min(j + full, int(need[0]))):
            live = int(np.searchsorted(descending, -step, side="left"))
            radix = np.uint64(m - step)
            swap = (draws[:live] % radix).astype(np.int64) + step
            draws[:live] //= radix
            here = lookup(step, live)
            chosen = lookup(swap, live)
            written.append(swap)
            values.append(here)
            yield rows[:live], chosen
        j += full


def draw_words(seed, square_ids, attempts, size):
    """Mask words (M, ceil(L/64)) uint64 for each (square_id, attempt)."""
    clues, cells = 4 * size, size * size
    width = -(-(clues + cells) // 64)
    keys = stream_keys(seed, square_ids, attempts)
    count = keys.size
    counters = np.zeros(count, dtype=np.int64)
    removed = _count(keys, counters, clues)
    shown = _count(keys, counters, cells)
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

    def bounded(m):
        while True:
            x = word()
            if x <= _last_accepted(m):
                return x % m

    def digits(bases):
        length, product = _block(bases)
        u = bounded(product)
        out = []
        for base in bases[:length]:
            out.append(u % base)
            u //= base
        return out

    def geometric(pool):
        k = 0
        while k < pool:
            for digit in digits([COUNT_SCALE + pool] * 64):
                if digit < COUNT_SCALE:
                    return k
                k += 1
                if k == pool:
                    return k
        return k

    def pick(k, m):
        deck = list(range(m))
        j = 0
        while j < k:
            for r in digits(list(range(m - j, m - k, -1))):
                deck[j], deck[j + r] = deck[j + r], deck[j]
                j += 1
        return deck[:k]

    clues, cells = 4 * size, size * size
    removed = geometric(clues)
    shown = geometric(cells)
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
    """Attempts to try first; squares that need more are extended.

    About 1.07 attempts per mask are needed for size 9 and more for small sizes.
    """
    return np.asarray(needed, dtype=np.int64) * 5 // 4 + 8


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

"""0/1 Knapsack Blitz: fastest exact solver.

Reads a batch of cases from /input/<id>.in (the only file in /input) and
writes one answer line per case to /output/<id>.out.  Falls back to
argv/stdin/stdout when /input is absent, so it can be tested locally.

Method per case (exact, never heuristic):
  * drop items heavier than W and items of value 0 (they can never help);
  * if every usable item fits, the answer is the sum of values;
  * n <= 30 with huge W and huge total value: meet in the middle;
  * n * W <= 2,000,000: SWAR DP over capacities (packed big-int fields);
  * n * total_value <= 2,000,000: SWAR DP over values (min weight per value).

The SWAR DP packs one DP row into a single Python int, one field per
capacity (or per value), and updates a whole row with a handful of C-speed
big-int ops per item instead of a Python loop per cell.  A field holds the
best value (capacity DP) or the least weight (value DP); each field carries
one spare guard bit so a per-field max/min can be computed with the classic
add-guard-bits-and-subtract trick without borrows leaking between fields.
"""

import os
import sys
from bisect import bisect_right

# ---------------------------------------------------------------- I/O

def _find_io(argv):
    """Return (in_path, out_path) or (None, None) for stdin/stdout."""
    if len(argv) >= 3:
        return argv[1], argv[2]
    try:
        names = os.listdir("/input")
    except OSError:
        names = []
    ins = [n for n in names if n.endswith(".in")]
    if ins:
        name = sorted(ins)[0]
        stem = name[:-3]
        try:
            os.makedirs("/output", exist_ok=True)
        except OSError:
            pass
        return "/input/" + name, "/output/" + stem + ".out"
    if len(argv) >= 2:
        return argv[1], None
    return None, None


def main():
    in_path, out_path = _find_io(sys.argv)
    if in_path is not None:
        with open(in_path, "rb") as fh:
            data = fh.read()
    else:
        data = sys.stdin.buffer.read()
    nums = list(map(int, data.split()))
    pos = 0
    t = nums[pos] if nums else 0
    pos += 1
    out_lines = []
    for _ in range(t):
        n = nums[pos]
        w_cap = nums[pos + 1]
        pos += 2
        items = []
        for _ in range(n):
            w = nums[pos]
            v = nums[pos + 1]
            pos += 2
            if w <= w_cap and v > 0:
                items.append((w, v))
        out_lines.append(str(_solve_case(items, w_cap)))
    text = "\n".join(out_lines)
    if out_lines:
        text += "\n"
    if out_path is not None:
        with open(out_path, "w") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


# ---------------------------------------------------------------- solver

def _solve_case(items, w_cap):
    """Exact max value for one case; items already filtered usable, v > 0."""
    if not items or w_cap <= 0:
        return 0
    total_w = 0
    total_v = 0
    for w, v in items:
        total_w += w
        total_v += v
    if total_w <= w_cap:
        return total_v
    n = len(items)
    if n <= 30 and n * w_cap > 2000000 and n * total_v > 2000000:
        return _mitm(items, w_cap)
    if w_cap <= 2000 and n >= 500:
        # Many items sharing few distinct weights: group by weight and
        # take the best t of each group.  Estimated Python work is
        # sum_w W * min(count_w, W // w); use it only when that is small.
        counts_w = {}
        for w, _ in items:
            counts_w[w] = counts_w.get(w, 0) + 1
        est = 0
        for w, k in counts_w.items():
            t = w_cap // w
            est += w_cap * (k if k < t else t)
            if est > 100000:
                break
        if est <= 100000:
            return _dp_grouped(items, w_cap)
    cap_ok = n * w_cap <= 2000000
    val_ok = n * total_v <= 2000000
    if cap_ok and val_ok:
        # cheaper SWAR: fewer field-bits per item wins
        if w_cap * (total_v.bit_length() + 1) <= total_v * 62:
            return _dp_cap(items, w_cap, total_v)
        return _dp_val(items, w_cap, total_v)
    if cap_ok:
        return _dp_cap(items, w_cap, total_v)
    if val_ok:
        return _dp_val(items, w_cap, total_v)
    if n <= 30:
        return _mitm(items, w_cap)
    # Outside the promised bounds: still exact, pick the cheaper SWAR.
    if w_cap * (total_v.bit_length() + 1) <= total_v * 62:
        return _dp_cap(items, w_cap, total_v)
    return _dp_val(items, w_cap, total_v)


def _expand_counts(items):
    """Binary-split identical (w, v) items into 1/2/4/... bundles.

    k identical items are exactly equivalent to bundles of sizes
    1, 2, 4, ..., remainder, so a 20,000-item case with few distinct
    weights collapses to a few hundred bundles.  Only worth it for
    large cases; small ones pass their items through untouched.
    """
    if len(items) <= 64:
        return items
    counts = {}
    for w, v in items:
        key = (w, v)
        counts[key] = counts.get(key, 0) + 1
    if len(counts) == len(items):
        return items
    bundles = []
    for (w, v), k in counts.items():
        take = 1
        while k > 0:
            cur = take if take < k else k
            bundles.append((w * cur, v * cur))
            k -= cur
            take <<= 1
    return bundles


def _packed_ones(nfields, f):
    """Int with a 1 bit at the start of each of nfields f-bit fields."""
    return ((1 << (nfields * f)) - 1) // ((1 << f) - 1)


def _swar_max(a, b, f, h, width_mask):
    """Per-field max of packed ints a, b.

    Fields are f bits wide; the top bit of each field is a guard bit and
    every value fits in the f-1 bits below it.  h has every guard bit set.
    """
    d = (a + h) - b
    m = d & h
    m = ((m >> (f - 1)) * ((1 << f) - 1)) & width_mask
    return (a & m) | (b & ~m)


def _swar_min(a, b, f, h, width_mask):
    """Per-field min of packed ints a, b (same field layout as _swar_max)."""
    d = (a + h) - b
    m = d & h
    m = ((m >> (f - 1)) * ((1 << f) - 1)) & width_mask
    return (a & ~m) | (b & m)


def _dp_grouped(items, w_cap):
    """Bounded knapsack grouped by weight.

    Items of the same weight w are interchangeable except for value, so
    taking t of them means taking the t most valuable; prefix sums of the
    values sorted descending give every t exactly.  One pass per group.
    """
    groups = {}
    for w, v in items:
        if w in groups:
            groups[w].append(v)
        else:
            groups[w] = [v]
    dp = [0] * (w_cap + 1)
    for w, vals in groups.items():
        vals.sort(reverse=True)
        pref = [0]
        s = 0
        for v in vals:
            s += v
            pref.append(s)
        max_t = len(vals)
        lim_w = w_cap // w
        if max_t > lim_w:
            max_t = lim_w
        ndp = dp[:]
        for c in range(w_cap + 1):
            lim = c // w
            if lim > max_t:
                lim = max_t
            best = dp[c]
            for t in range(1, lim + 1):
                nv = dp[c - t * w] + pref[t]
                if nv > best:
                    best = nv
            ndp[c] = best
        dp = ndp
    return dp[w_cap]


def _dp_cap(items, w_cap, total_v):
    """DP over capacities with SWAR-packed rows.

    Field c holds the best value achievable with total weight <= c.
    """
    f = total_v.bit_length() + 1  # value bits + 1 guard bit
    width = (w_cap + 1) * f
    width_mask = (1 << width) - 1
    ones = _packed_ones(w_cap + 1, f)
    h = ones << (f - 1)  # every field's guard bit set
    x = 0
    mh_cache = {}
    for w, v in _expand_counts(items):
        mh = mh_cache.get(w)
        if mh is None:
            # ones with the fields below w zeroed: adding v then only
            # touches capacities that can actually hold this item.
            mh = (ones >> (w * f)) << (w * f)
            mh_cache[w] = mh
        y = ((x << (w * f)) + v * mh) & width_mask
        x = _swar_max(x, y, f, h, width_mask)
    return (x >> (w_cap * f)) & ((1 << f) - 1)


def _dp_val(items, w_cap, total_v):
    """DP over values with SWAR-packed rows.

    Field s holds the least weight achieving total value s (W+1 = unreached).
    Field values stay below 2**61: a reachable field is at most the sum of
    all weights, an unreached one at most (W+1) + n * 1e12, both < 2**61
    for the promised bounds, so no field ever carries into its guard bit.
    """
    f = 62
    width = (total_v + 1) * f
    width_mask = (1 << width) - 1
    ones = _packed_ones(total_v + 1, f)
    h = ones << (f - 1)  # every field's guard bit set
    inf = w_cap + 1
    x = inf * ones - inf  # every field inf, except field 0 = 0
    mh_cache = {}
    for w, v in _expand_counts(items):
        ent = mh_cache.get(v)
        if ent is None:
            mh = (ones >> (v * f)) << (v * f)
            # Fields below v hold no candidate for this item: they must
            # stay inf, never 0, or the min would read a zero-weight win.
            low_inf = inf * (ones & ((1 << (v * f)) - 1))
            ent = (mh, low_inf)
            mh_cache[v] = ent
        mh, low_inf = ent
        y = (((x << (v * f)) + w * mh) | low_inf) & width_mask
        x = _swar_min(x, y, f, h, width_mask)
    # Highest value s whose least weight is <= W: compare every field with
    # inf; the guard bit of (x + h) - inf*ones is set exactly where x >= inf.
    d = (x + h) - inf * ones
    ok = (~d) & h & width_mask
    return (ok.bit_length() - 1) // f if ok else 0


def _mitm(items, w_cap):
    """Meet in the middle for n <= 30."""
    half = len(items) // 2
    left = _pareto_subsets(items[:half], w_cap)
    right = _pareto_subsets(items[half:], w_cap)
    right_w = [w for w, _ in right]
    best = 0
    for w, v in left:
        i = bisect_right(right_w, w_cap - w) - 1
        if i >= 0:
            tot = v + right[i][1]
            if tot > best:
                best = tot
    return best


def _pareto_subsets(items, w_cap):
    """All subset (weight, value) pairs, pruned to the Pareto frontier.

    The frontier is pruned after every item, so it stays tiny (a few dozen
    pairs for the random weights/values this bounty uses) instead of
    growing to 2**(n/2) pairs that then need a full sort.
    """
    frontier = [(0, 0)]
    for w, v in items:
        cands = [(pw + w, pv + v) for pw, pv in frontier if pw + w <= w_cap]
        merged = sorted(frontier + cands)
        frontier = []
        best = -1
        for pw, pv in merged:
            if pv > best:
                frontier.append((pw, pv))
                best = pv
    return frontier


if __name__ == "__main__":
    main()

"""Rank an expanded pool for evaluation, using the installed evidence reader."""

import heapq
from collections import defaultdict

from axiom.hints import Evidence, Vocabulary

__all__ = ["Evidence", "Vocabulary", "ranked"]


def ranked(rows, hint, method, count):
    """Stable top-k over (expression, evidence) pairs. Empty evidence retains order."""
    if method not in ("names", "links", "order"):
        raise ValueError("ranking method")
    if not hint.order:
        return rows[:count]
    features = getattr(hint, method)
    positions = defaultdict(int)
    if method == "order":
        for i, t in enumerate(features):
            positions[t] |= 1 << i

    def score(row):
        wanted = getattr(row[1], method)
        if method == "order":
            # Bit i marks an increase in LCS length at column i.
            bits = 0
            for t in wanted:
                both = positions.get(t, 0) | bits
                bits = both & ~(both - ((bits << 1) | 1))
            same = bits.bit_count()
        else:
            same = len(features.intersection(wanted))
        return 2 * same / (len(features) + len(wanted))

    return heapq.nlargest(count, rows, key=score)

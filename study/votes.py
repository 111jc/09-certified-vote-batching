import math
import re
from collections import Counter

INVALID = "<invalid>"
INTEGER = re.compile(r"(?:####\s*)?([+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+))(?:\.0+)?", re.ASCII)

def normalize(text):
    match = INTEGER.fullmatch(text.strip())
    return str(int(match[1].replace(",", ""))) if match else INVALID

def priority(answer):
    return (1, 0) if answer == INVALID else (0, int(answer))

def ranked(counts):
    return sorted(counts, key=lambda a: (-counts[a], priority(a)))

def top(counts):
    keys = ranked(counts)
    return ((keys[0], counts[keys[0]], counts[keys[1]] if len(keys) > 1 else 0)
            if keys else (None, 0, 0))

def safe_width(remaining, margin):
    assert remaining > 0 and 0 <= margin <= remaining
    return min(remaining, 1 + (remaining - margin) // 2)

def certified(counts, remaining, rule):
    leader, a, b = top(counts)
    if leader is None:
        return False
    if remaining == 0:
        return True
    if rule == "strict":
        return a - b > remaining
    if rule == "li":
        # Unbounded integer alphabet: an unseen integer can tie with higher priority.
        if a <= remaining:
            return False
        return all(n + remaining < a or (n + remaining == a and priority(leader) < priority(x))
                   for x, n in counts.items() if x != leader)
    if rule == "asc":
        n = a + b + 1
        mass = sum(math.comb(n, i) for i in range(a + 1))
        return 20 * mass >= 19 * (1 << n)
    raise ValueError(rule)

def first_stop(answers, rule):
    counts = Counter()
    for t, answer in enumerate(answers, 1):
        counts[answer] += 1
        if certified(counts, len(answers) - t, rule):
            return t, top(counts)[0]
    raise ValueError("K must be positive")

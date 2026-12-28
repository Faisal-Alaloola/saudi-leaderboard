"""Estimate steady automated activity as a floor under a person's daily counts. The public page explains it.

A script adds about the same amount every day, so the count keeps coming back to one level and rarely drops
under it, whatever real work sits on top. We try every level that occurs, score each stretch of days, and
subtract the level where the score is high enough.
"""
from bisect import bisect_right
from itertools import groupby
from statistics import median

BAND = 0.1      # a day is "at" a level when it is no more than 10% above it; scripts we saw vary by about 5%
EVIDENCE = 10   # days at the level must outnumber days under it by this many
WEEK = 7        # the count must return to the level at least once a week, as a weekend would show
MIN_DAILY = 10  # smaller daily habits are too small to judge


def runs(rows, level):
    """(first, last) of each stretch where the counts keep returning to `level` and rarely fall under it."""
    i = 0
    while i < len(rows):
        first = last = seen = i
        score = best = 0
        for i in range(first, len(rows)):
            at = level <= rows[i] <= level * (1 + BAND)
            score += at - (rows[i] < level)  # +1 at the level, -1 under it, 0 above it: work on top is free
            if at:
                seen = i
                if score >= best:
                    best, last = score, i
            if not best or score < 0 or i - seen >= WEEK:  # a run starts on a day at the level
                break
        if best >= EVIDENCE:
            yield first, last
            i = last  # days after the best one were not part of this run, so they may start another
        i += 1


def split(days):
    """[(count, amount to subtract)] by date: the floor on each day of a run, never more than the day."""
    rows = [n for _, n in sorted(days.items())]
    floor = [0] * len(rows)
    for level in {n for n in rows if n >= MIN_DAILY}:
        for first, last in runs(rows, level):
            typical = median(n for n in rows[first:last + 1] if level <= n <= level * (1 + BAND))
            for i in range(first, last + 1):
                floor[i] = max(floor[i], typical)
    return [(n, min(n, f)) for n, f in zip(rows, floor)]


def automated(days):
    """Contributions to subtract from {date: count}."""
    return round(sum(f for _, f in split(days)))


def kept(days):
    """What is left of each day after subtracting, oldest first."""
    return [n - f for n, f in split(days)]


def month_starts(first, last):
    """First day of each bar: 12 complete calendar months and the current one, from dates written YYYY-MM-DD.
    When the days held start after the 1st of the oldest month, its days go with the next bar instead."""
    n = int(last[:4]) * 12 + int(last[5:7]) - 1
    starts = [f'{k // 12}-{k % 12 + 1:02}-01' for k in range(n - 12, n + 1)]
    return starts if first <= starts[0] else [first] + starts[2:]


def monthly(days, older, starts):
    """What is left after subtracting, for each bar. `older`: {date: what is left} for days before those in `days`."""
    months = [0] * len(starts)
    for day, n in {**older, **dict(zip(sorted(days), kept(days)))}.items():
        if day >= starts[0]:
            months[bisect_right(starts, day) - 1] += n
    return [round(m) for m in months]


def by_day(kept):
    """Daily counts as text, oldest first: "3 -5 12" is 3, five days without any, and 12. Most days are empty, so this stays small."""
    out = []
    for none, run in groupby(map(round, kept), key=lambda n: not n):
        out += [str(-len(list(run)))] if none else map(str, run)
    return ' '.join(out)


def recent(kept):
    """Totals of the last 30 and 90 days, then of the 30 and the 90 before those. Today is incomplete, so they end yesterday."""
    done = kept[:-1]
    return [round(sum(done[len(done) - a:len(done) - b])) for a, b in ((30, 0), (90, 0), (60, 30), (180, 90))]


def active(kept):
    """Days with a contribution among the last 30, the last 90 and all days."""
    done = kept[:-1]
    return [sum(n > 0 for n in days) for days in (done[-30:], done[-90:], kept)]


def hundredths(totals):
    """For each 1% of people, from the fewest contributions to the most: their share of all contributions in percent, and the fewest
    and most that one of them made."""
    totals, n, everything = sorted(totals), len(totals), sum(totals)
    parts = [totals[i * n // 100:(i + 1) * n // 100] for i in range(100)]
    return [[round(100 * sum(p) / everything, 3), p[0], p[-1]] for p in parts]

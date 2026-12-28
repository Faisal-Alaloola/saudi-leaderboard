"""Badges from daily counts: `award` for organizations, `award_people` for people. No person is named or returned by the first.

Most badges can be earned once in each complete calendar month of the last 365 days. Rules about how a team works need at least
3 people, and must still hold, to a slightly softer limit, when any one person is left out, so they describe the team and not one person.
The logos are site/badges/<key>.svg.
"""
from calendar import monthrange
from collections import Counter
from datetime import date
from statistics import median

TEAM = 3          # people needed for a rule about how a team works
MIN_MONTH = 100   # contributions by the team for a month to be judged
EARLY = (2026, 12)  # this month counts before it is over
MIN_REST = 40     # and by the others when any one person is left out
# A holiday that isn't wholly in the last 365 days gives no badge. For a new year, replace RAMADAN and add to EIDS: al-Fitr, then al-Adha.
RAMADAN = ('2026-02-18', '2026-03-18')
EIDS = [('2026-03-19', '2026-03-22'), ('2026-05-26', '2026-05-29')]
FRI, SAT, SUN, THU = 4, 5, 6, 3

# key: name, line, rule, and three colors: behind the multiplier, behind the logo on a share card, and the text on that
BADGES = {
    'first-fifty': ('First fifty', 'Small palm, big plans.', 'A month with 50 or more contributions.', '#ddebd0', '#8fbf8a', '#14171c'),
    'on-a-roll': ('On a roll', 'Two good months. That is officially a trend.', 'Grew two months in a row.', '#e6def7', '#b9a5e0', '#14171c'),
    'podium-regular': ('Podium regular', 'We brought our own chair.', 'Finished a month in the top 3.', '#d5e2ff', '#5b8def', '#14171c'),
    'new-high-score': ('New high score', 'Beat their own record, by far.', 'A month at least 20% above every earlier month.', '#ffd3e6', '#d9508f', '#14171c'),
    'going-up': ('Going up', 'Hold the door, we are only getting started.', 'Climbed 5 or more places in one month.', '#e3f2c4', '#a5cc5b', '#14171c'),
    'lift-off': ('Lift-off', 'Put one in, two popped out.', 'A month with at least twice the output of the one before.', '#c2efe9', '#25aa9f', '#14171c'),
    'agent-speed': ('Agent speed', 'Approve. Approve. Approve. What did we approve?', 'A month where at least half the output came from days of 50 or more contributions by one person.', '#d9d2ff', '#6a5acd', '#ffffff'),
    'four-figure-day': ('Four-figure day', 'A thousand contributions before the day was out.', 'A single day with 1,000 or more contributions by the team.', '#ffe9b0', '#ffc83d', '#14171c'),
    'pocket-rocket': ('Pocket rocket', 'Small team, big numbers.', '5 people or fewer, with 500 or more contributions each in a month.', '#ffd8cf', '#ff9a86', '#14171c'),
    'lights-always-on': ('Lights always on', 'Somebody is always building. Nobody knows where the switch is.', 'A month without a single day off for the team as a whole.', '#d3d6f7', '#2b2f63', '#ffffff'),
    'full-house': ('Full house', 'No bluffing. Most of the team really shows up.', 'A month where at least half the team was active on an average workday.', '#ffe0e8', '#e8829f', '#14171c'),
    'many-hands': ('Many hands', 'Like moving a couch, but everyone actually lifted.', 'A month where nobody made more than 35% of the output, for teams of 5 or more.', '#fbf3d8', '#efe0b4', '#14171c'),
    'sunday-starters': ('Sunday starters', 'The week begins, and so do they.', 'A month where Sunday was clearly busier than Monday to Thursday.', '#ffe4d8', '#ffb28f', '#14171c'),
    'thursday-finishers': ('Thursday finishers', 'Merged on Thursday, so now it’s Sunday’s problem.', 'A month where Thursday was clearly busier than Sunday to Wednesday.', '#cdeefb', '#4fb9e3', '#14171c'),
    'friday-is-friday': ('Friday is Friday', 'The code can wait until after the family lunch.', 'A month with 8% or less of the output on Fridays.', '#c4ebcb', '#27783f', '#ffffff'),
    'weekend-what-weekend': ('Weekend? What weekend?', 'Friday and Saturday are just days with better coffee.', 'A month with at least 20% of the output on Friday and Saturday.', '#f0dccb', '#8a5a3c', '#ffffff'),
    'eid-means-eid': ('Eid means Eid', 'The only thing we pushed was the candy, deep into the couch.', 'Output fell to 40% or less of normal over Eid.', '#bfe6e6', '#176b72', '#ffffff'),
    'ramadan-didnt-blink': ('Same pace, less coffee', 'Ramadan included.', 'Kept at least 95% of the normal pace through Ramadan.', '#cfe3f3', '#17446b', '#ffffff'),
    'cruise-control': ('Cruise control', 'Set the speed in January, never touched it.', 'No very quiet month and no wild peak all year.', '#ffdccb', '#ff8f5a', '#14171c'),
}
GROUPS = {'First steps': ('first-fifty', 'on-a-roll'),
          'Output': ('podium-regular', 'new-high-score', 'going-up', 'lift-off', 'four-figure-day', 'agent-speed'),
          'The team': ('pocket-rocket', 'lights-always-on', 'full-house', 'many-hands'),
          'The week': ('sunday-starters', 'thursday-finishers', 'friday-is-friday', 'weekend-what-weekend'),
          'The year': ('ramadan-didnt-blink', 'eid-means-eid', 'cruise-control')}
YEARLY = ('first-fifty', 'ramadan-didnt-blink', 'cruise-control')
# Rules that also make sense for one person. The rest are about ranks between teams, or about how a team works.
SOLO = ('first-fifty', 'on-a-roll', 'new-high-score', 'lift-off', 'sunday-starters', 'thursday-finishers', 'friday-is-friday', 'weekend-what-weekend',
        'ramadan-didnt-blink', 'eid-means-eid', 'cruise-control')

# (what the team must reach, what it must keep whoever is left out)
AT_MOST = {'friday-is-friday': (.08, .10), 'eid-means-eid': (.40, .50)}
AT_LEAST = {'weekend-what-weekend': (.20, .17), 'sunday-starters': (1.10, 1.02), 'thursday-finishers': (1.10, 1.02),
            'full-house': (.50, .45), 'ramadan-didnt-blink': (.95, .75), 'agent-speed': (.50, .40)}


def holds(key, values):
    """`values`: the whole team first, then the team without each person. None means there isn't enough to judge."""
    if None in values:
        return False
    if key in AT_MOST:
        return all(v <= AT_MOST[key][i > 0] for i, v in enumerate(values))
    return all(v >= AT_LEAST[key][i > 0] for i, v in enumerate(values))


def habits(rows, days):
    """How a group of people worked in one month."""
    week, everything = [0] * 7, sum(map(sum, rows)) or 1
    for r in rows:
        for n, d in zip(r, days):
            week[d.weekday()] += n
    mean = lambda ds: sum(week[d] for d in ds) / len(ds) or 1
    work = [i for i, d in enumerate(days) if d.weekday() not in (FRI, SAT)]
    return {'friday-is-friday': week[FRI] / everything,
            'weekend-what-weekend': (week[FRI] + week[SAT]) / everything,
            'sunday-starters': week[SUN] / mean((0, 1, 2, 3)),
            'thursday-finishers': week[THU] / mean((SUN, 0, 1, 2)),
            'full-house': sum(r[i] > 0 for r in rows for i in work) / len(rows) / len(work),
            'agent-speed': sum(n for r in rows for n in r if n >= 50) / everything}


def against_usual(total, days, span):
    """(actual, usual) output in a holiday. Usual: the same weekday up to six weeks either side, holidays left out."""
    inside = [i for i, d in enumerate(days) if span[0] <= str(d) <= span[1]]
    actual = usual = 0
    for i in inside:
        near = [total[j] for j in range(i % 7, len(days), 7) if inside[0] - 42 <= j <= inside[-1] + 42
                and not any(a <= str(days[j]) <= b for a, b in [RAMADAN, *EIDS])]
        actual += total[i]
        usual += sum(near) / len(near) if near else 0
    return actual, usual


def holiday(rows, days):
    total = [sum(c) for c in zip(*rows)]
    whole = lambda span: str(days[0]) <= span[0] and span[1] <= str(days[-1])
    out = {'ramadan-didnt-blink': None, 'eid-means-eid': None}
    if whole(RAMADAN):
        actual, usual = against_usual(total, days, RAMADAN)
        out['ramadan-didnt-blink'] = actual / usual if usual >= 100 else None
    eids = [against_usual(total, days, e) for e in EIDS if whole(e)]
    actual, usual = sum(a for a, _ in eids), sum(u for _, u in eids)
    if usual >= 30 and all(a <= .65 * u for a, u in eids):  # quiet in each of them
        out['eid-means-eid'] = actual / usual
    return out


def without_each(rows):
    return [rows] + [rows[:i] + rows[i + 1:] for i in range(len(rows))]


def complete_months(days):
    months = {}
    for i, d in enumerate(days):
        months.setdefault((d.year, d.month), []).append(i)
    return {m: at for m, at in months.items() if len(at) == monthrange(*m)[1] or m == EARLY and days[at[0]].day == 1}


def by_totals(total):
    """Badges that only need the total of each month."""
    got = Counter({'first-fifty': int(max(total, default=0) >= 50)})
    for m, t in enumerate(total):
        got['on-a-roll'] += m > 1 and t >= 20 and t > total[m - 1] > total[m - 2] > 0
        got['new-high-score'] += m > 1 and t >= 200 and t >= 1.2 * max(total[:m])
        got['lift-off'] += m > 0 and t >= 300 and total[m - 1] >= 100 and t >= 2 * total[m - 1]
    return got


def steady(total):
    return len(total) >= 10 and min(total) >= max(1, .45 * median(total)) and max(total) <= 3 * median(total)


def award(days, teams):
    """`days`: dates, oldest first, the last one incomplete. `teams`: {org: [each person's daily counts]}.
    Returns ({org: [[badge, times], ...]} with the rarest badge first, and the months covered as text)."""
    days, teams = days[:-1], {o: [r[:-1] for r in rows] for o, rows in teams.items()}
    months = complete_months(days)
    totals = {o: [sum(r[i] for r in rows for i in at) for at in months.values()] for o, rows in teams.items()}
    ranks = {o: [1 + sum(t[m] > mine[m] for t in totals.values()) for m in range(len(months))] for o, mine in totals.items()}
    won = {}
    for o, team in teams.items():
        size, total, rank = len(team), totals[o], ranks[o]
        got = by_totals(total)
        for m, at in enumerate(months.values()):
            rows, t = [[r[i] for i in at] for r in team], total[m]
            got['podium-regular'] += rank[m] <= 3 and t >= MIN_MONTH
            got['going-up'] += m > 0 and t >= MIN_MONTH and rank[m - 1] - rank[m] >= 5
            got['pocket-rocket'] += size <= 5 and t / size >= 500
            if size < TEAM or t < MIN_MONTH:
                continue
            got['lights-always-on'] += all(map(any, zip(*rows)))
            groups = without_each(rows)
            if min(sum(map(sum, g)) for g in groups) < MIN_REST:
                continue
            got['many-hands'] += size >= 5 and max(map(sum, rows)) <= .35 * t
            seen = [habits(g, [days[i] for i in at]) for g in groups]
            got.update(k for k in seen[0] if holds(k, [s[k] for s in seen]))
        daily = [sum(c) for c in zip(*team)]
        got['four-figure-day'] = sum(n >= 1000 for n in daily)
        if size >= TEAM and sum(daily) >= 1000:
            groups = without_each(team)
            if min(sum(map(sum, g)) for g in groups) >= 250:
                seen = [holiday(g, days) for g in groups]
                got['ramadan-didnt-blink'] = int(holds('ramadan-didnt-blink', [s['ramadan-didnt-blink'] for s in seen]))
                got['eid-means-eid'] = holds('eid-means-eid', [s['eid-means-eid'] for s in seen]) * sum(str(days[0]) <= a and b <= str(days[-1]) for a, b in EIDS)
            if steady(total):
                got['cruise-control'] = 1
        won[o] = {k: n for k, n in got.items() if n}
    held = Counter(k for got in won.values() for k in got)
    names = [date(y, m, 1) for y, m in months]
    covered = f"{names[0]:%B}{f' {names[0].year}' if names[0].year != names[-1].year else ''} to {names[-1]:%B %Y}" if names else ''
    return rarest_first(won, held), covered


def rarest_first(won, held):
    return {o: [[k, n] for k, n in sorted(got.items(), key=lambda b: (held[b[0]], -b[1], b[0]))] for o, got in won.items()}


def award_people(days, people):
    """The badges in SOLO for each person, by the same rules. `people`: {login: daily counts}."""
    days, won = days[:-1], {}
    months = list(complete_months(days).values())
    for login, row in people.items():
        row, total = row[:-1], [sum(row[i] for i in at) for at in months]
        got = by_totals(total)
        for at, t in zip(months, total):
            if t >= MIN_MONTH:
                seen = habits([[row[i] for i in at]], [days[i] for i in at])
                got.update(k for k in seen if k in SOLO and holds(k, [seen[k]]))
        if sum(row) >= 1000:
            seen = holiday([row], days)
            got['ramadan-didnt-blink'] = int(holds('ramadan-didnt-blink', [seen['ramadan-didnt-blink']]))
            got['eid-means-eid'] = holds('eid-means-eid', [seen['eid-means-eid']]) * sum(str(days[0]) <= a and b <= str(days[-1]) for a, b in EIDS)
            got['cruise-control'] = int(steady(total))
        won[login] = {k: n for k, n in got.items() if n}
    return rarest_first(won, Counter(k for got in won.values() for k in got))


def count_held(won):
    return Counter(k for got in won.values() for k, _ in got)


def catalog(won):
    """What the pages say about each badge."""
    held = count_held(won)
    return {k: dict(zip(('name', 'line', 'rule', 'tint', 'bg', 'on'), BADGES[k]), group=g, held=held[k], **({'year': 1} if k in YEARLY else {}))
            for g, keys in GROUPS.items() for k in keys}

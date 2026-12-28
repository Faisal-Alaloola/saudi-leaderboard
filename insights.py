"""The numbers behind the charts on the Insights page: about the organizations, and about all developers in Saudi Arabia together.
No person is named, and no number is the total of one person."""
import re
from bisect import bisect_right
from datetime import date, timedelta
from statistics import median

from badges import EIDS, RAMADAN
from baseline import hundredths

MIN_PEOPLE = 1000  # with fewer, as in a trial, a column of 1% would be a few people, so there is no page
BUSY = 50      # contributions by one person in a day
SUNDAY_FIRST = (6, 0, 1, 2, 3, 4, 5)
# Marked on the weekly chart. The dates of Ramadan and the Eids are in badges.py: Ramadan as announced by the Supreme Court, and the
# four-day private sector breaks of the Eids. Add next year's National Day here.
MARKS = [(*RAMADAN, 'Ramadan'), *((*eid, ('Eid al-Fitr', 'Eid al-Adha')[i % 2]) for i, eid in enumerate(EIDS)), ('2026-09-23', '2026-09-23', 'National Day')]


def rough(n):
    """Two digits and zeros, so that it isn't the exact total of one person: 4,473 becomes 4,500."""
    return round(n, 2 - len(str(n))) if n >= 100 else n


def short(name, login):
    name = (name or login).split(' | ')[0].strip()
    initials = re.search(r'\(([A-Z]{2,})\)', name)
    return name if len(name) <= 28 else initials[1] if initials else name.split(' - ')[-1]


def short_names(orgs):
    """{username: name on the charts}. A shortened name that is also another organization's name would be mistaken for it, so it gives way to the username."""
    names = {o['login']: short(o['name'], o['login']) for o in orgs}
    shown = list(names.values())
    return {o['login']: o['login'] if names[o['login']] != (o['name'] or '').strip() and shown.count(names[o['login']]) > 1
            else names[o['login']] for o in orgs}


def switched(team):
    """First day after which busy days make at least half the output in every 4 weeks. The last day is incomplete, so it is left out."""
    first = None
    for i in range(len(team[0]) - 28 - 1, -1, -1):
        window = [p[i:i + 28] for p in team]
        n = sum(map(sum, window))
        if not n or sum(x for p in window for x in p if x >= BUSY) < n / 2:
            break
        first = i
    return first


def streak(row):
    best = run = 0
    for n in row:
        run = run + 1 if n > 0 else 0
        best = max(best, run)
    return best


def say(day):
    return f'{day.day} {day:%b} {day.year}'


def best_days(everyone, days):
    """How many people made the most on each weekday, Sunday first. Whole weeks, so that every weekday counts equally often. A tie has none."""
    n, tops = len(days) - 1, [0] * 7
    for p in everyone:
        if sum(p) < 50:
            continue
        by = [0] * 7
        for i in range(n % 7, n):
            by[SUNDAY_FIRST.index(days[i].weekday())] += p[i]
        if by.count(max(by)) == 1:
            tops[by.index(max(by))] += 1
    return tops


def records(orgs, top, daily, days, names):
    """The organizations that hold each record: everyone who shares it, in the order of the leaderboard."""
    def leaders(scores):
        best = max(scores.values())
        *most, end = [names[o['login']] for o in orgs if scores.get(o['login']) == best]
        return best, [o['login'] for o in orgs if scores.get(o['login']) == best], f"{', '.join(most)} and {end}" if most else end

    last, before = ({k: round(sum(v[a:b])) for k, v in daily.items()} for a, b in ((-29, -1), (-57, -29)))
    gain, gainers, gained = leaders({k: last[k] - before[k] for k in last})
    peak, peakers, peaked = leaders({k: round(max(v)) for k, v in daily.items()})
    when = {i for k in peakers for i, n in enumerate(daily[k]) if round(n) == peak}
    run, _, ran = leaders({k: streak(v[:-1]) for k, v in daily.items()})
    weekend, _, worked = leaders({o['login']: round(100 * sum(n for n, d in zip(daily[o['login']], days) if d.weekday() in (4, 5)) / o['total']) for o in top})
    gain_row = [['Biggest gain in four weeks', gained, f'from {before[gainers[0]]:,} to {last[gainers[0]]:,}' if len(gainers) == 1 else f'{gain:,} more than the four weeks before']] * (gain > 0)
    return [['Longest streak', ran, 'active every day' if run == len(days) - 1 else f'active {run} days in a row'],
            ['Biggest day', peaked, f'{peak:,} contributions ' + (f'on {say(days[max(when)])}' if len(when) == 1 else 'in a day')],
            *gain_row, [f'Most weekend work, top {len(top)}', worked, f'{weekend}%. Side projects… hopefully']]


def in_ramadan(output, days):
    """Output in Ramadan against the four weeks before it and the four from a week after Eid, in percent. None if a part of them isn't in the year."""
    first, last = map(date.fromisoformat, RAMADAN)
    eid = next((date.fromisoformat(end) for start, end in EIDS if start > RAMADAN[1]), None)
    if not eid or first - timedelta(28) < days[0] or eid + timedelta(34) >= days[-1]:
        return None
    mean = lambda day, n: sum(output[(day - days[0]).days + i] for i in range(n)) / n
    usual = (mean(first - timedelta(28), 28) + mean(eid + timedelta(7), 28)) / 2
    return round(100 * mean(first, (last - first).days + 1) / usual) - 100 if usual else None


def story(d, starts, clear, running, typical=(0, 0), ramadan=None):
    """The words between the numbers: the first sentence, and for each chart its title, how it's made, its link, one line on what it
    shows and who it covers. The first organization is never named, and a claim is made only while it is true."""
    share = lambda a, b: sum(p[0] for p in d['parts'][a:b])
    whole = len(starts) - running  # months that are over
    (work, people), (work2, people2) = d['growth'][0], d['growth'][whole - 1]
    developers, top, ten = sum(n for _, n in d['often']), len(d['switch']), len(d['team'][:10])
    first = f'{starts[0]:%B}' + f' {starts[0].year}' * (starts[0].month == starts[-1].month)  # a year that ends in the month it began in
    grown, joined, each, each2 = work2 / (work or 1), people2 / (people or 1), round(work / (people or 1)), round(work2 / (people2 or 1))
    number = dict(enumerate('three four five six seven eight nine ten eleven twelve'.split(), 3)).get(int(grown + .05))
    reached = sum(day is not None for _, day, _ in d['switch'])
    holders = [next((name for name, *ranks in d['race'] if ranks[m] == 1), None) for m in range(whole)]
    held = next((k for k, name in enumerate(reversed(holders)) if name != holders[-1]), whole)  # months in a row with the same first
    small = sum(size <= 3 for _, size, _ in d['team'][:10])
    # Whether activity in the weeks with an Eid is below that in the weeks around them
    weeks, eids = d['weeks'], []
    for name, a, b in d['events']:
        at = [k for k, w in enumerate(weeks) if name.startswith('Eid') and a <= str(date.fromisoformat(w[0]) + timedelta(6)) and b >= w[0]]
        eids += [at] if at and at[0] > 0 and at[-1] < len(weeks) - 1 else []
    dips = bool(eids) and all(min(weeks[k][1] for k in at) < min(weeks[at[0] - 1][1], weeks[at[-1] + 1][1]) for at in eids)
    level = '' if ramadan is None or abs(ramadan) > 10 else 'the same as' if not ramadan else f'{abs(ramadan)}% ' + ('below' if ramadan < 0 else 'above')
    days = lambda pick: ' and '.join(name for name, n in d['week'] if n == pick(n for _, n in d['week']))
    unfinished = ' The last month is not finished.' * running
    all_of_them = f'All {developers:,} developers'
    inside = lambda n: f'{sum(size for _, size, _ in d["team"][:n]):,} people, {n:,} organizations'
    return dict(
        lede=f'The work grew {number} times. The number of people doing it didn’t even double.' if number and joined < 2
             else 'How companies and developers in Saudi Arabia worked on GitHub over the last year.',
        findings=dict(
            c6=['Output grew faster than the number of people' if grown > max(1, 1.1 * joined) else 'Output against people',
                f'Contributions and active people on an average day of each month. Both lines start at 1×, in {first}.'
                + f' A few very busy people pull the average up: a typical active day went from {typical[0]} contributions to {typical[1]}.' * (typical[1] > typical[0]) + unfinished, 'more-output',
                f'{each2} contributions a day for each active person' + (f', up from {each}.' if each2 > each else f', down from {each}.' if each2 < each else '.'), all_of_them],
            c1=['Who reached agent speed first', f'At agent speed, at least half of the output comes from people making {BUSY} or more contributions in a day. The date is when that started and held, checked over four weeks at a time.' + ' A date in the last eight weeks could still change.' * any(new for *_, new in d['switch']), 'agent-speed',
                f'{reached or "None"} of the {top} leading organizations {"is" if reached == 1 else "are"} there{"" if reached else " yet"}. A sign of coding with AI agents, not proof.', inside(top)],
            c2=['The race for first place', f'Rank in each month, on that month’s contributions alone, for the {ten} leading organizations. With 2 or 3 people, one person’s week can change a rank.' + unfinished, 'rank-race',
                'First place hasn’t changed all year.' if held == whole and holders[-1] else f'First place hasn’t changed in {held} months.' if held > 2 and holders[-1] else 'First place changed hands this year.', inside(ten)],
            c10=['A few people make most of it' if share(90, 100) > 50 else 'Who does the work', f'Each column is 1% of developers, about {round(developers / 100):,} people, from the fewest contributions to the most. Its height is their share of all contributions.', 'who-does-the-work', '', all_of_them],
            c5=['Big teams and small teams', 'Blocks are drawn at the organization’s average, so the whole bar is its total.', 'team-size',
                'Each block is one person.' + f' {small} of the {ten} leaders {"has" if small == 1 else "have"} 3 or fewer.' * (small > 0), inside(len(d['team']))],
            c7=['How holidays move the work', 'People active on an average day, by week.' + f' Output in Ramadan was {level} the average of the four weeks before it and four weeks after Eid.' * bool(level and dips), 'week-by-week',
                f'Activity drops at {"each " * (len(eids) > 1)}Eid, ' + ('while Ramadan barely affects output.' if level else 'then recovers.') if dips else '', all_of_them],
            c8=['The busiest day of the week', f'The day on which each person made the most contributions. Covers the {clear:,} people with 50 or more contributions and one clear best day.', 'best-day',
                f'{days(max)} for the most people, {days(min)} for the fewest.', f'{clear:,} developers'],
            c9=['How often people show up', 'Days with at least one contribution in the year.', 'how-often',
                f'{round(100 * sum(n for _, n in d["often"][:2]) / (developers or 1))}% were active on fewer than 10 days.', all_of_them]))


def chart_numbers(found):
    """Everything the page draws, from scan.summarize(). None when a trial found too little to draw."""
    orgs, days, starts, n = found.orgs, found.dates, found.starts, len(found.dates)
    if not orgs or len(found.people) < MIN_PEOPLE:
        return None
    dates = [str(d) for d in days]
    teams = {o['login']: [found.daily[m] for m in o['members']] for o in orgs}
    daily = {k: [sum(c) for c in zip(*team)] for k, team in teams.items()}
    everyone = [found.daily[p['login']] for p in found.people]
    top, names, linked = orgs[:12], short_names(orgs), {m for o in orgs for m in o['members']}

    # The monthly charts also cover the days of the first month that are before the 365.
    before = [str(date.fromisoformat(starts[0]) + timedelta(i)) for i in range((days[0] - date.fromisoformat(starts[0])).days)]
    whole = lambda login: [found.older[login].get(d, 0) for d in before] + found.daily[login]
    bar_of = [bisect_right(starts, d) - 1 for d in before + dates]  # the monthly bar each day belongs to
    months = [f'{date(2000, (days[-1].month - len(starts) + m) % 12 + 1, 1):%b}' for m in range(len(starts))]
    shown = len(starts) - (dates[-1] >= '2027' and days[-1].day <= 3)  # a month joins the monthly charts on its 4th day: a few hours say nothing
    running = dates[-1] >= '2027' and shown == len(starts)  # December 2026 is shown as a full month
    if running:
        months[-1] += ' so far'
    by_month = {o['login']: [0] * len(starts) for o in orgs}
    for o in orgs:
        for login in o['members']:
            for c, k in zip(whole(login), bar_of):
                if c > 0:
                    by_month[o['login']][k] += c
    # An average day of each month, since the first and last bars are longer or shorter than a month.
    wholes = [whole(p['login']) for p in found.people]
    growth = [[round(sum(p[i] for p in wholes for i in at) / len(at)), round(sum(p[i] > 0 for p in wholes for i in at) / len(at))]
              for at in ([i for i, k in enumerate(bar_of[:-1]) if k == m] for m in range(shown))]  # without today, which isn't over
    # A typical day in the first and in the last month: the middle of all the days on which someone was active.
    typical = [round(median([p[i] for p in wholes for i, k in enumerate(bar_of[:-1]) if k == m and p[i] > 0] or [0])) for m in (0, shown - running - 1)]

    act = [sum(p[i] > 0 for p in everyone) for i in range(n)]
    sunday = next(i for i, d in enumerate(days) if d.weekday() == 6)
    weeks = [[i, round(sum(act[i:i + 7]) / 7)] for i in range(sunday, n - 7, 7)]
    tops, active_days = best_days(everyone, days), [sum(c > 0 for c in p) for p in everyone]
    switch = sorted(((switched(teams[o['login']]), names[o['login']]) for o in top), key=lambda s: (s[0] is None, s[0]))
    totals = [round(sum(p)) for p in everyone]
    parts = [[share, rough(fewest), rough(most)] for share, fewest, most in hundredths(totals)]
    parts[-1][2] = None  # even rounded, it would be about one person
    # The weekly chart is drawn by day: the middle of each month that has room for a name.
    axis = [[f'{days[at[0]]:%b}', (at[0] + at[-1] + 1) / 2] for at in ([i for i in range(n) if dates[i][:7] == m] for m in sorted({d[:7] for d in dates})) if len(at) >= 10]
    steps = (1, 2, 10, 50, 100, 300, 10 ** 6)
    updated = date.fromisoformat(found.meta['updated'][:10])
    charts = dict(
        start=dates[0], updated=f'{updated.day} {updated:%B %Y}', months=months[:shown], axis=axis, n=n,
        part=round(100 * sum(p['login'] in linked for p in found.people) / len(found.people)),  # of all developers. Some people in organizations live elsewhere
        parts=parts, sum=sum(totals),
        lately=sum(any(c > 0 for c in p[-31:-1]) for p in everyone),
        public=round(100 * (1 - sum(p['private'] for p in found.people) / sum(totals))),
        switch=[[name, None if i is None else dates[i], i is not None and i > n - 1 - 56] for i, name in switch],
        race=[[names[o['login']], *(1 + sum(x[m] > by_month[o['login']][m] for x in by_month.values()) for m in range(shown))] for o in orgs[:10]],
        team=[[names[o['login']], len(o['members']), o['each']] for o in orgs],
        growth=growth, weeks=[[dates[i], c] for i, c in weeks],
        events=[[name, a, b] for a, b, name in MARKS if b >= dates[0] and a <= dates[-1]],  # the page draws the part inside the year
        week=[[d, round(100 * c / (sum(tops) or 1))] for d, c in zip(('Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'), tops)],
        often=[[t, sum(a <= x < b for x in active_days)] for t, a, b in zip(('1', '2 to 9', '10 to 49', '50 to 99', '100 to 299', '300 or more'), steps, steps[1:])],
        records=records(orgs, top, daily, days, names))
    # The first bar can start in the last days of the month before it.
    begins = [(date.fromisoformat(starts[1]) - timedelta(1)).replace(day=1), *map(date.fromisoformat, starts[1:shown])]
    return charts | story(charts, begins, sum(tops), running, typical, in_ramadan([sum(c) for c in zip(*everyone)], days))

#!/usr/bin/env python3
"""Rank Saudi GitHub users and organizations by contributions. Standard library only.
Everything it saves goes into local/, which Git ignores. Its state.db holds data about people: never share it.

GITHUB_TOKEN=... python3 scan.py            full scan into local/state.db, then build the site in local/public/
GITHUB_TOKEN=... python3 scan.py --limit N  quick trial on about N users and N orgs
python3 scan.py --publish-only              only build the site again, from local/state.db
python3 scan.py --remove USERNAME           leave an account out from now on
"""
import argparse, hashlib, http.client, json, lzma, os, re, sqlite3, sys, threading, time, urllib.error, urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from zlib import crc32

import badges
import build
import insights
from baseline import active, automated, by_day, kept, month_starts, monthly, recent, split
from places import CITIES, CLAIM, TERMS, city, in_saudi

API = 'https://api.github.com'
MIN_ORG_PEOPLE = 2  # with one, it would be a ranking of that person
MAX_SHARE = 95  # percent: with this much of the score from one person, it is still one person's ranking
MIN_CITY_PEOPLE = 10
MAX_CITY_SHARE = 80  # percent: the same for a city
RULES = 3  # raise this with any change that moves ranks: rank changes are only shown between scans with the same rules
PACE = [5, 8]  # seconds between counting requests, and the most it may grow to when GitHub pushes back
WAITED = {'GraphQL': 0, 'REST': 0}  # seconds spent waiting on rate limits
now = lambda: datetime.now(timezone.utc)
iso = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ')

STEP = []


def step(name=None):
    """Print how long the step before this one took, and start timing the next."""
    if STEP:
        print(f'time: {STEP[0]}: {(time.time() - STEP[1]) / 60:.1f} min', flush=True)
    STEP[:] = [name, time.time()] if name else []


class TooBig(Exception):
    """GitHub could not compute this query; ask for fewer users."""


def request(url, body=None, tries=2):
    """`tries` is how often a query GitHub finds too costly is sent before giving up with TooBig."""
    kind = 'GraphQL' if body else 'REST'
    for attempt in range(8):
        req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={
            'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN'], 'User-Agent': 'saudi-leaderboard',
            'Accept': 'application/vnd.github+json',
            'Time-Zone': 'Asia/Riyadh'})  # GitHub splits work into days by this, or else by where the token is from
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors='replace')
            if e.code == 404:
                return None
            if e.code in (403, 429):
                wait = int(e.headers.get('retry-after') or 0)
                if e.headers.get('x-ratelimit-remaining') == '0':
                    wait = max(wait, int(e.headers['x-ratelimit-reset']) - time.time() + 5)
                elif not wait and 'rate limit' not in text.lower():
                    raise RuntimeError(f'{e.code} {url}: {text[:200]}')
                wait = max(wait, 60)
                if body:
                    PACE[0] = min(PACE[0] + 1, PACE[1])
                WAITED[kind] += wait
                print(f"rate limited on {kind} (retry-after {e.headers.get('retry-after')}, "
                      f"remaining {e.headers.get('x-ratelimit-remaining')}), waiting {wait:.0f}s", flush=True)
                time.sleep(wait)
            elif e.code >= 500:
                if body and attempt >= tries - 1:
                    raise TooBig(text[:100])
                time.sleep(3 * (attempt + 1))
            else:
                raise RuntimeError(f'{e.code} {url}: {text[:200]}')
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException, ValueError) as e:
            print('network:', e, flush=True)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f'gave up on {url}')


def graphql(query, variables, tries=2):
    for _ in range(4):
        d = request(API + '/graphql', {'query': query, 'variables': variables}, tries)
        errors = [e for e in d.get('errors', []) if e.get('type') != 'NOT_FOUND']
        if not errors:
            return d['data']
        text = json.dumps(errors)
        if 'RATE_LIMIT' in text:
            limit = request(API + '/rate_limit')['resources']['graphql']
            wait = max(60, limit['reset'] - time.time() + 5)
            print(f'points used up, waiting {wait:.0f}s', flush=True)
            time.sleep(wait)
        elif re.search(r'RESOURCE_LIMIT|timeout|something went wrong|timed out', text, re.I):
            raise TooBig(text[:100])
        else:
            raise RuntimeError(text[:300])
    raise RuntimeError('GraphQL kept failing')


SEARCH = '''query($q:String!,$after:String){search(type:USER,first:100,query:$q,after:$after){
 userCount pageInfo{endCursor hasNextPage} nodes{__typename
 ...on User{id login name avatarUrl(size:80) location company}
 ...on Organization{id login name avatarUrl(size:80) location}}}}'''


def search(base, start, end, limit, found):
    """Collect every match, halving the join-date range until it fits GitHub's 1,000-result cap."""
    if len(found) >= limit:
        return
    q, after = f'{base} created:{iso(start)}..{iso(end)}', None
    while True:
        page = graphql(SEARCH, {'q': q, 'after': after})['search']
        if after is None and page['userCount'] > 950 and end - start > timedelta(minutes=1):
            mid = (start + (end - start) / 2).replace(microsecond=0)
            search(base, start, mid, limit, found)
            search(base, mid + timedelta(seconds=1), end, limit, found)
            return
        for n in page['nodes']:
            if n and n.get('id') and in_saudi(n['location']):
                found[n['id']] = n
        after = page['pageInfo']['endCursor']
        if not page['pageInfo']['hasNextPage'] or len(found) >= limit:
            return


BY_ID = '''query($ids:[ID!]!){nodes(ids:$ids){
 ...on User{id login name avatarUrl(size:80) location company}
 ...on Organization{id login name avatarUrl(size:80) location}}}'''


def last_ranked(kind):
    history = load_history(build.STORE / 'history.csv.xz')
    return {r[2] for r in history if r[0] == history[-1][0] and r[1] == {'user': 'P', 'org': 'O'}[kind]}


def discover(kind, limit):
    found = {}
    for group in TERMS:
        search(f'type:{kind} ' + ' '.join('location:' + t for t in group),
               datetime(2007, 10, 1, tzinfo=timezone.utc), now().replace(microsecond=0), limit, found)
    print(f'{kind}s with a Saudi location: {len(found)}', flush=True)
    if limit == float('inf'):  # search sometimes leaves accounts out, so ask for everyone ranked last time by id
        missing = list(last_ranked(kind) - found.keys())
        for i in range(0, len(missing), 100):
            found.update({n['id']: n for n in graphql(BY_ID, {'ids': missing[i:i + 100]})['nodes'] if n and n.get('id') and in_saudi(n['location'])})
        print(f'{kind}s ranked last time but not found by search: {len(missing)}, of which still in Saudi Arabia: {len(found.keys() & set(missing))}', flush=True)
    return found


COUNTS = """query($ids:[ID!]!,$from:DateTime!,$to:DateTime!){nodes(ids:$ids){...on User{id login name
 avatarUrl(size:80) location contributionsCollection(from:$from,to:$to){restrictedContributionsCount
 contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}}"""


# The same 365 days for everyone, fixed for the whole run. Without dates GitHub adds up to six more, back to a Sunday.
YEAR = now().date() - timedelta(days=364), now().date()
SINCE = '2026-01-01'  # days from here on are kept for good
OVERLAP = 6  # days already saved that are read again, to see whether someone's past has changed


def fetch(ids, first, last, tries=2):
    return [n for n in graphql(COUNTS, {'ids': ids, 'from': f'{first}T00:00:00Z', 'to': f'{last}T23:59:59Z'}, tries)['nodes']
            if n and n.get('login')]


def add_counts(node, collections):
    """Reduce GitHub's calendar to a total, a private total and {date: count}."""
    days = {}
    for c in collections:
        for week in c['contributionCalendar']['weeks']:
            for d in week['contributionDays']:
                days[d['date']] = days.get(d['date'], 0) + d['contributionCount']
    node.update(days=days, total=sum(c['contributionCalendar']['totalContributions'] for c in collections),
                private=sum(c['restrictedContributionsCount'] for c in collections))
    return node


def count_slowly(i):
    """Very active people time out over a whole year, so ask for shorter and shorter ranges."""
    def part(first, last):
        try:
            return fetch([i], first, last)
        except TooBig:
            if (last - first).days < 7:
                raise
            mid = first + (last - first) // 2
            return part(first, mid) + part(mid + timedelta(days=1), last)
    nodes = part(*YEAR)
    return add_counts(nodes[0], [n.pop('contributionsCollection') for n in nodes]) if nodes else None


def count(ids, save, failed):
    """Fetch up to 20 people, splitting the batch when GitHub finds it too costly."""
    try:  # a batch that is too costly is split at once: sending it again only fails again, 11 seconds later
        save([add_counts(n, [n.pop('contributionsCollection')]) for n in fetch(ids, *YEAR, 1 if len(ids) > 1 else 2)])
    except TooBig:
        if len(ids) > 1:
            half = len(ids) // 2
            count(ids[:half], save, failed)
            count(ids[half:], save, failed)
            return
        try:
            node = count_slowly(ids[0])
            if node:
                save([node])
        except TooBig:
            failed.append(ids[0])


def count_recent(ids, first, save, unread):
    """Fetch only the days from `first`. People GitHub can't do even alone go to `unread`."""
    try:
        for n in fetch(ids, first, YEAR[1], 1):
            save(add_counts(n, [n.pop('contributionsCollection')]))
    except TooBig:
        if len(ids) == 1:
            unread.append(ids[0])
            return
        half = len(ids) // 2
        count_recent(ids[:half], first, save, unread)
        count_recent(ids[half:], first, save, unread)


def due_today(i, saved, first):
    """Whether to read someone's whole year again today. Their recent days can't show that private work was hidden when they had none,
    so quiet people with private work are read once a week, a seventh of them each day."""
    days, _, private = saved
    return bool(private) and not any(n for d, n in days.items() if d >= str(first)) and (crc32(i.encode()) + YEAR[1].toordinal()) % 7 == 0


def can_wait(i, saved, checked):
    """Whether to leave someone with nothing all year for another day. They are read once a week, a seventh of them each day,
    or when a week has passed: the recent days read then still reach back to the last time."""
    return i in saved and not saved[i][0] and (crc32(i.encode()) + YEAR[1].toordinal()) % 7 != 0 and checked[:10] >= str(YEAR[1] - timedelta(OVERLAP))


def add_recent(n, saved, first, last):
    """Move someone's saved year to today with their days from `first`, or return None when the whole year has to be read again.

    saved: (their saved days, total, private). last: the last day of the previous scan, which wasn't over yet.
    GitHub gives one private number per request, so the year's is only known without reading it when all or none of the work
    is private, or nothing was added or dropped. Private work that is switched on or off shows as earlier days that changed."""
    old, total, private = saved
    recent = n['days']
    if any(recent.get(d, 0) != old.get(d, 0) for d in {*recent, *old} if str(first) <= d < last):
        return None
    days = {d: recent.get(d, 0) if d >= last else old.get(d, 0) for d in (str(YEAR[0] + timedelta(i)) for i in range(365))}
    new = sum(days.values())
    if not private:
        if n['private']:
            return None
    elif private == total:
        if n['private'] != n['total']:
            return None
        private = new
    elif any(old.get(d, 0) != days.get(d, 0) for d in {*old, *days}):
        return None
    return n | dict(days=days, total=new, private=private)


MEMBERSHIPS = """query($ids:[ID!]!){nodes(ids:$ids){...on User{id
 company organizations(first:20){nodes{login}}}}}"""


def real_orgs(names):
    """Which of these usernames are organizations on GitHub, wherever they are."""
    names, found = sorted(names), set()
    for i in range(0, len(names), 50):
        part = names[i:i + 50]
        query = 'query{' + ' '.join(f'o{k}:organization(login:{json.dumps(name)}){{login}}' for k, name in enumerate(part)) + '}'
        found |= {o['login'].lower() for o in graphql(query, {}).values() if o}
    return found


def add_claims(named, companies):
    """Add the organizations outside the list that profiles name, so nobody is given to another one. A misspelled name doesn't count."""
    claims = {p: {name.lower() for name in CLAIM.findall(companies.get(p) or '')} for p in named}
    known = set().union(*named.values())  # somebody is in these, so they exist
    real = known | real_orgs(set().union(*claims.values()) - known)
    for p, names in claims.items():
        named[p] |= names & real


def counts_for(company, linked, memberships):
    """The organization a person counts for: their only one, or else the only one their profile names with @.

    linked: {login: id} of the Saudi organizations they are linked to; memberships: logins of all they are in or name.
    A name that isn't an organization on GitHub is in neither, and is ignored."""
    named = memberships if len(memberships) == 1 else memberships & {n.lower() for n in CLAIM.findall(company or '')}
    return linked.get(next(iter(named))) if len(named) == 1 else None


def is_team(totals):
    return len(totals) >= MIN_ORG_PEOPLE and 100 * max(totals) < MAX_SHARE * sum(totals)


def load_optouts():
    path = build.STORE / 'optout.txt'
    lines = path.read_text().split('\n') if path.exists() else []
    return {l.strip() for l in lines if l.strip() and not l.startswith('#')}


OPTOUT = load_optouts()


def opt_out_hash(key):
    return hashlib.sha256(f'saudi-leaderboard:{key}'.encode()).hexdigest()


def opted_out(login, i):
    """By username or by GitHub id, which stays the same when an account is renamed."""
    return bool(OPTOUT) and (opt_out_hash(login.lower()) in OPTOUT or opt_out_hash(i) in OPTOUT)


def remove(login):
    """Add an account to optout.txt, under its username and its id."""
    db = open_db()
    found = [r[0] for t in ('people', 'orgs') for r in db.execute(f'select id from {t} where lower(login) = ?', (login.lower(),))]
    if not found:
        sys.exit('No account with that username in the last scan.')
    with open(build.STORE / 'optout.txt', 'a') as f:
        f.writelines(opt_out_hash(k) + '\n' for k in (login.lower(), *found) if opt_out_hash(k) not in OPTOUT)
    print('Added. Run scan.py --publish-only to rebuild the pages without it.')


def open_db():
    db = sqlite3.connect(build.STORE / 'state.db')
    db.executescript('''
      create table if not exists people(id text primary key, login text, name text, avatar text,
        saudi int, raw int, private int, removed int, org_count int, days text, checked text, city text);
      create table if not exists older(person text primary key, days text);
      create table if not exists orgs(id text primary key, login text, name text, avatar text);
      create table if not exists links(org text, person text, how text, counts int, primary key(org, person));
      create table if not exists meta(key text primary key, value text);''')
    return db


def this_year(row):
    """An earlier scan's row for someone who couldn't be counted today, moved to today's 365 days."""
    i, login, name, avatar, saudi, raw, private, removed, org_count, days, checked, *rest = row
    old = json.loads(days or '{}')
    days = {str(YEAR[0] + timedelta(n)): old.get(str(YEAR[0] + timedelta(n)), 0) for n in range(365)}
    raw = sum(days.values())
    return i, login, name, avatar, saudi, raw, min(private, raw), automated(days), org_count, json.dumps(days) if raw else None, checked, *rest


def keep_older(db):
    """Before the people are replaced: save the days that fall out of the 365, after subtracting."""
    start, first = min(SINCE, str(YEAR[1].replace(day=1).replace(year=YEAR[1].year - 1))), str(YEAR[0])
    rows, held = [], [first]
    for i, days, older in db.execute('select id, p.days, o.days from people p left join older o on o.person = p.id').fetchall():
        days, older = json.loads(days or '{}'), json.loads(older or '{}')
        held.append(min(days, default=first))
        if any(n and start <= d < first for d, n in days.items()):
            older |= {d: n - f for d, (n, f) in zip(sorted(days), split(days)) if d < first and n > f}
        older = {d: n for d, n in older.items() if d >= start}
        if older:
            rows.append((i, json.dumps(older)))
    before = db.execute("select value from meta where key='held'").fetchone()
    db.execute('delete from older')
    db.executemany('insert into older values(?,?)', rows)
    db.execute('insert or replace into meta values(?,?)', ('held', max(start, min(held + list(before or ())))))


def scan(limit):
    began, db = now(), open_db()
    began_at = iso(began)
    step('finding people')
    users = {i: u for i, u in discover('user', limit).items() if not opted_out(u['login'], i)}
    step('finding organizations')
    orgs = {i: o for i, o in discover('org', limit).items() if not opted_out(o['login'], i)}
    if limit == float('inf') and (len(users) < 15000 or len(orgs) < 1000):
        sys.exit('Search returned far too few accounts; keeping the previous results.')

    before = db.execute('select count(*) from people where saudi and raw > removed').fetchone()[0]
    if limit < float('inf') and before > 5000:
        sys.exit('This folder holds a full scan, which a trial would replace. Set LEADERBOARD_STORE to a folder outside this repository and run the trial there.')

    # Public membership only: /public_members never returns hidden members, whatever the token can see.
    links, members, errors = {}, {}, []

    def fetch_members():
        try:
            for o in orgs.values():
                page = 1
                while True:
                    batch = request(f"{API}/orgs/{o['login']}/public_members?per_page=100&page={page}") or []
                    for m in batch:
                        if m['type'] == 'User' and not opted_out(m['login'], m['node_id']):
                            members[m['node_id']] = m
                            links[o['id'], m['node_id']] = 'member'
                    if len(batch) < 100:
                        break
                    page += 1
            print(f'public members found: {len(members)}', flush=True)
        except Exception as e:
            errors.append(e)

    thread = threading.Thread(target=fetch_members)
    thread.start()

    results, failed = {}, []

    def save(nodes):
        for n in nodes:
            if not opted_out(n['login'], n['id']):
                results[n['id']] = n

    # Someone counted last time only needs the days since then, unless their past changed.
    saved = {i: (json.loads(days or '{}'), raw, private) for i, days, raw, private in db.execute('select id, days, raw, private from people')}
    last = max((max(d) for d, _, _ in saved.values() if d), default=None)
    first = date.fromisoformat(last) - timedelta(OVERLAP) if last else YEAR[0]
    if (YEAR[1] - first).days > 30:
        saved = {}

    def batches(what, ids, size, read):
        if ids:
            step(f'reading {what} of {len(ids)} people')
        for i in range(0, len(ids), size):
            began = time.time()
            read(ids[i:i + size])
            time.sleep(max(0, PACE[0] - (time.time() - began)))  # a steady pace avoids GitHub's one-minute penalties
            if i // size % 50 == 0:
                print(f'{what} {i}/{len(ids)} at {now():%H:%M:%S}', flush=True)

    def count_all(ids):
        again = []

        def read_recent(part, start):
            def save_recent(n):
                whole = add_recent(n, saved[n['id']], start, last)
                save([whole]) if whole else again.append(n['id'])
            count_recent(part, start, save_recent, again)

        due = {i for i in ids if i in saved and due_today(i, saved[i], first)}
        known = [i for i in ids if i in saved and i not in due]
        batches('recent days', [i for i in known if saved[i][0]], 40, lambda part: read_recent(part, first))
        # Work can show up days after its date. Those who are read once a week need a week more, to miss nothing that daily reading finds.
        batches('two weeks', [i for i in known if not saved[i][0]], 40, lambda part: read_recent(part, first - timedelta(7)))
        batches('whole year', again + [i for i in ids if i not in saved or i in due], 20, lambda part: count(part, save, failed))

    checked = dict(db.execute('select id, checked from people'))
    waiting = {i for i in users if can_wait(i, saved, checked.get(i) or '')}
    print(f'nothing all year, read another day: {len(waiting)}', flush=True)
    count_all([i for i in users if i not in waiting])
    step('waiting for public members')
    thread.join()
    if errors:
        raise errors[0]

    # A profile saying "@org" also counts, but is only the person's own claim.
    by_login = {o['login'].lower(): i for i, o in orgs.items()}
    for i, u in users.items():
        for name in CLAIM.findall(u['company'] or ''):
            if name.lower() in by_login:
                links.setdefault((by_login[name.lower()], i), 'profile')
    count_all([i for i in {p for _, p in links} if i not in results and i not in failed])  # also those waiting: an organization's total is always today's
    save([users[i] | dict(days={}, total=0, private=0, checked=checked[i]) for i in waiting if i not in results and i not in failed])
    step('which organization each person counts for')
    # Nobody counts twice: someone in several organizations counts for the one they name, or for none.
    named, companies = {}, {}
    for o, p in links:
        named.setdefault(p, set()).add(orgs[o]['login'].lower())
    linked = list(named)
    for i in range(0, len(linked), 50):
        for n in graphql(MEMBERSHIPS, {'ids': linked[i:i + 50]})['nodes']:
            if n and n.get('id'):
                named[n['id']] |= {o['login'].lower() for o in n['organizations']['nodes'] if o}
                companies[n['id']] = n['company']
    add_claims(named, companies)
    theirs = {}
    for o, p in links:
        theirs.setdefault(p, {})[orgs[o]['login'].lower()] = o
    chosen = {p: counts_for(companies.get(p), theirs[p], named[p]) for p in named}

    if len(failed) > 0.02 * max(len(results), 50):
        sys.exit(f'{len(failed)} users could not be counted; keeping the previous results.')
    ranked_now = sum(in_saudi(n['location']) and n['total'] > 0 for n in results.values())
    if limit == float('inf') and ranked_now < max(.9 * before, 5000 if before else 10000):
        sys.exit(f'Only {ranked_now} people to rank, against {before} last time; keeping the previous results.')

    step('saving')
    with db:  # one transaction: a crash leaves yesterday's data intact
        for t in ('orgs', 'links'):
            db.execute(f'delete from {t}')
        keep = {r[0]: this_year(r) for r in db.execute('select * from people') if r[0] in failed and not opted_out(r[1], r[0])}
        keep_older(db)
        db.execute('delete from people')
        db.executemany('insert into people values(?,?,?,?,?,?,?,?,?,?,?,?)', list(keep.values()) + [
            (i, n['login'], n['name'], n['avatarUrl'], in_saudi(n['location']),
             n['total'], n['private'], automated(n['days']), len(named.get(i, ())),
             json.dumps(n['days']) if n['total'] else None, n.get('checked') or began_at, city(n['location'])) for i, n in results.items()])
        db.execute('delete from older where person not in (select id from people)')  # opted out or gone
        db.executemany('insert into orgs values(?,?,?,?)',
                       [(i, o['login'], o['name'], o['avatarUrl']) for i, o in orgs.items()])
        db.executemany('insert into links values(?,?,?,?)', [(o, p, how, int(chosen[p] == o)) for (o, p), how in links.items()])
        for k, v in dict(users=len(users), orgs=len(orgs), counted=len(results), failed=len(failed),
                         updated=iso(now()), rules=RULES, minutes=round((now() - began).total_seconds() / 60)).items():
            db.execute('insert or replace into meta values(?,?)', (k, str(v)))
    print(f"failed: {len(failed)}, took {(now() - began).total_seconds() / 60:.1f} min, of which waiting on limits: "
          f"GraphQL {WAITED['GraphQL'] / 60:.0f}, REST {WAITED['REST'] / 60:.0f}; pace now {PACE[0]}s", flush=True)


def ranked(rows):
    """Equal scores share a rank."""
    for i, r in enumerate(rows):
        r['rank'] = rows[i - 1]['rank'] if i and rows[i - 1]['total'] == r['total'] else i + 1
    return rows


def load_history(path):
    return [l.split(',') for l in lzma.open(path, 'rt').read().splitlines()] if path.exists() else []


def compare(kind, rows, day, history):
    """Give each row the rank it had in the last scan before `day`; None means it wasn't ranked then.
    Only scans made with today's rules are used, so a change of rules never looks like a climb or a fall."""
    before = max((r[0] for r in history if r[1] == 'R' and r[4] == str(RULES) and r[0] < day), default=None)
    if before:
        old = [dict(id=i, total=int(t)) for d, k, i, login, t in history if d == before and k == kind and not opted_out(login, i)]
        was = {o['id']: o['rank'] for o in ranked(sorted(old, key=lambda o: -o['total']))}
        for r in rows:
            r['was'] = was.get(r['id'])
    for r in rows:
        del r['id']
    return before


def record(day, orgs, path=None):
    """Add the latest totals to the history: date, P or O, GitHub id, login, total. A line of kind R holds the RULES it was scanned with.
    `day` is the last day counted, not when the scan ended, which can be after midnight. Opt-outs leave every past day too."""
    path = path or build.STORE / 'history.csv.xz'
    db = open_db()
    rows = [r for r in load_history(path) if r[0] != day]
    rules = db.execute("select value from meta where key='rules'").fetchone()
    if rules:  # publishing again doesn't change how an older scan counted
        rows.append([day, 'R', '', '', rules[0]])
    rows += [[day, 'P', i, login, str(t)] for i, login, t in db.execute(
        'select id, login, raw - removed t from people where saudi and raw > removed order by t desc, login')]
    ids = {login: i for i, login in db.execute('select id, login from orgs')}
    rows += [[day, 'O', ids[o['login']], o['login'], str(o['total'])] for o in orgs]
    gone = {r[2] for r in rows if opted_out(r[3], r[2])}  # by id, so an old username goes as well
    rows = [r for r in rows if r[2] not in gone]
    new = path.with_suffix('.tmp')
    with lzma.open(new, 'wt') as f:
        f.writelines(','.join(r) + '\n' for r in rows)
    new.replace(path)
    print(f'history: {len({r[0] for r in rows})} days, {path.stat().st_size / 1e6:.2f} MB')


def shape(counts, months):
    """What the pages show about someone's daily counts and months, or a team's."""
    return dict(months=months, recent=recent(counts), active=active(counts), days=by_day(counts))


def together(people, daily, months):
    """The same for a group of people, with their totals."""
    total, summed = sum(p['total'] for p in people), lambda rows: [sum(c) for c in zip(*(rows[p['login']] for p in people))]
    return dict(total=total, each=int(total / len(people) + .5), private=sum(p['private'] for p in people), **shape(summed(daily), summed(months)))


def one_makes_most(people):
    return 100 * max(p['total'] for p in people) >= MAX_CITY_SHARE * sum(p['total'] for p in people)


def by_city(people, daily, months):
    """Cities by the contributions of the people who name them. Small ones are left out, and any where one person makes most of it."""
    found = {}
    for p in people:
        found.setdefault(p['city'], []).append(p)
    rows = [dict(login=k, name=k, ar=CITIES[k], size=len(who), **together(who, daily, months)) for k, who in found.items()
            if k and len(who) >= MIN_CITY_PEOPLE and not one_makes_most(who)]
    return ranked(sorted(rows, key=lambda c: (-c['total'], c['name'])))


def add_podiums(cities, people, orgs):
    """Give each city its top 3 listed organizations, by the contributions of the people they count who name the city. One person is enough."""
    lives = {p['login']: p for p in people}
    for c in cities:
        sums = {o['login']: sum(lives[m]['total'] for m in o['members'] if lives.get(m, {}).get('city') == c['login']) for o in orgs}
        best = sorted((o for o in sums if sums[o]), key=lambda o: (-sums[o], o.lower()))[:3]
        if best:
            c['top'] = [[o, sums[o]] for o in best]


def load_orgs(db, daily, months):
    """The organizations that are listed, best first."""
    people, orgs = {}, []
    for r in db.execute('''select l.org, p.id, p.login, p.raw - p.removed total,
            cast(round(1.0 * p.private * (p.raw - p.removed) / p.raw) as int) private
            from links l join people p on p.id = l.person
            where p.raw > p.removed and l.counts order by total desc, lower(p.login)'''):
        if not opted_out(r['login'], r['id']):
            people.setdefault(r['org'], []).append(dict(r))
    linked, removed = Counter(), Counter()  # both include accounts left with nothing, which aren't counted as people
    for r in db.execute('select l.org, l.counts, p.id, p.login, p.removed from links l left join people p on p.id = l.person'):
        if r['id'] is None or not opted_out(r['login'], r['id']):
            linked[r['org']] += 1
            removed[r['org']] += r['counts'] * (r['removed'] or 0)
    for o in db.execute('select id, login, name, avatar from orgs'):
        team = people.get(o['id'], [])
        if is_team([p['total'] for p in team]) and not opted_out(o['login'], o['id']):
            orgs.append(dict(o) | together(team, daily, months) |
                        dict(linked=linked[o['id']], removed=removed[o['id']], members=[p['login'] for p in team]))
    return sorted(orgs, key=lambda o: (-o['total'], o['login'].lower()))


def summarize():
    """Everything the pages show, from state.db: meta, people, orgs, cities and the badges won. `people` stays on this computer."""
    step('building the leaderboard')
    db = open_db()
    db.row_factory = sqlite3.Row
    # Private work is scaled with the total, since the removed part cannot be split into public and private.
    people = [dict(r) for r in db.execute('''select id, login, name, avatar, raw - removed total, removed,
        cast(round(1.0 * private * (raw - removed) / raw) as int) private, city
        from people where saudi and raw > removed order by total desc, lower(login)''') if not opted_out(r['login'], r['id'])]
    days = {r['login']: (json.loads(r['days']), json.loads(r['older'] or '{}')) for r in db.execute(
        'select login, p.days, o.days older from people p left join older o on o.person = p.id where p.days is not null')}
    meta = {r['key']: r['value'] for r in db.execute('select * from meta')}
    dates = sorted(next(iter(days.values()))[0])
    first, last = dates[0], dates[-1]
    dates = [date.fromisoformat(d) for d in dates]
    starts = month_starts(min(first, meta.pop('held', first)), last)
    months = {login: monthly(*d, starts) for login, d in days.items()}
    daily = {login: kept(d) for login, (d, _) in days.items()}
    cities = by_city(people, daily, months)
    for p in people:
        p.update(shape(daily[p['login']], months[p['login']]))
    orgs = load_orgs(db, daily, months)
    won, covered = badges.award(dates, {o['login']: [daily[m] for m in o['members']] for o in orgs})
    for o in orgs:
        o['badges'] = won[o['login']]
    add_podiums(cities, people, orgs)
    for p in people:
        p['avatar'] = re.sub(r'\bu=[0-9a-f]+&', '', p['avatar'] or '')  # works without it, and it is a quarter of the page's data
        if not p['city']:
            del p['city']
    # `first` and `last`: the days the monthly charts cover. A scan that ends after midnight is updated a day later than `last`.
    meta |= {'badges': covered, 'placed': sum('city' in p for p in people), 'first': starts[0], 'last': last}
    people, orgs, history = ranked(people), ranked(orgs), load_history(build.STORE / 'history.csv.xz')
    meta['since'] = compare('P', people, last, history)
    compare('O', orgs, last, history)
    return SimpleNamespace(meta=meta, people=people, orgs=orgs, cities=cities, won=won, dates=dates, daily=daily,
                           starts=starts, older={login: d[1] for login, d in days.items()})


def save_orgs(found, trial=False):
    """Write data/, the only results that are ever public: organizations and cities, and nothing about any person."""
    out = build.STORE / 'data'
    out.mkdir(exist_ok=True)
    # Only the fields named here: how many people an organization has, never who.
    fields = ('rank', 'was', 'login', 'name', 'avatar', 'total', 'each', 'private', 'months', 'recent', 'active', 'days', 'badges', 'linked', 'removed')
    rows = [{k: o[k] for k in fields if k in o} | {'size': len(o['members'])} for o in found.orgs]
    # Without the totals on the podiums, since one person can be all an organization has in a city.
    cities = [c | {'top': [[o] for o, _ in c['top']]} if 'top' in c else c for c in found.cities]
    meta = {k: found.meta.get(k) for k in ('orgs', 'updated', 'since', 'badges', 'first', 'last', 'placed')}
    data = dict(meta=meta, orgs=rows, cities=cities, badges=badges.catalog(found.won))
    # One organization or city on each line, so that a change is easy to read.
    parts = [f'"{k}": ' + ('[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False) for r in v) + '\n]' if isinstance(v, list) else json.dumps(v, ensure_ascii=False)) for k, v in data.items()]
    (out / 'orgs.json').write_text('{\n' + ',\n'.join(parts) + '\n}\n', encoding='utf-8')
    if trial:
        return
    path, day = out / 'history.csv', meta['last']
    lines = [l for l in path.read_text().splitlines()[1:] if l[:10] != day and not opted_out(l.split(',')[1], '')] if path.exists() else []
    lines += [f"{day},{o['login']},{o['rank']},{o['total']},{o['size']}" for o in rows]
    path.write_text('\n'.join(['date,organization,rank,contributions,people', *sorted(lines, key=lambda l: (l[:10], int(l.split(',')[2])))]) + '\n')


def save_charts(found):
    """Write data/insights.json, the numbers of the Insights page, one chart on each line."""
    path, numbers = build.STORE / 'data/insights.json', insights.chart_numbers(found)
    if numbers:
        path.write_text('{\n' + ',\n'.join(f'"{k}": {json.dumps(v, ensure_ascii=False)}' for k, v in numbers.items()) + '\n}\n', encoding='utf-8')
    else:
        path.unlink(missing_ok=True)


def publish(trial=False):
    """Write data/ and public/ in the store, from state.db. A trial isn't added to the history."""
    found = summarize()
    save_orgs(found, trial)
    save_charts(found)
    if not trial:
        record(found.meta['last'], found.orgs)
    build.build(build.STORE)
    print(f'published {len(found.people)} people counted, {len(found.orgs)} ranked organizations')
    return found


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('--limit', type=int)
    args.add_argument('--publish-only', action='store_true')
    args.add_argument('--remove', metavar='USERNAME', help='leave an account out from now on')
    a = args.parse_args()
    if a.remove:
        sys.exit(remove(a.remove))
    store = build.STORE.resolve()
    if build.ROOT in (store, *store.parents) and build.ROOT / 'local' not in (store, *store.parents):
        sys.exit('LEADERBOARD_STORE has to be outside this repository, so that data about people is never committed.')
    store.mkdir(parents=True, exist_ok=True)
    if not a.publish_only:
        scan(a.limit or float('inf'))
    publish(trial=bool(a.limit))
    step()

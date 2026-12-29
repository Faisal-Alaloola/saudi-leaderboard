import json, tempfile, unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import build
import scan
from scan import add_recent

END = date(2026, 12, 25)
LAST = '2026-12-24'  # last day of the scan before


@patch.object(scan, 'YEAR', (END - timedelta(364), END))
class Recent(unittest.TestCase):
    def read(self, private, change=lambda d: None, recent_private=0, today=0, oldest=0):
        """Someone with 5 a day from 1 to 24 December, scanned again a day later."""
        old = {str(END - timedelta(365 - i)): 0 for i in range(365)}
        old.update({f'2026-12-{d:02}': 5 for d in range(1, 25)})
        old[min(old)] = oldest
        recent = {f'2026-12-{d:02}': 5 for d in range(18, 25)} | {str(END): today}
        change(recent)
        total = sum(old.values())
        return add_recent(dict(id='x', days=recent, total=sum(recent.values()), private=recent_private),
                          (old, total, total if private == 'all' else private), date(2026, 12, 18), LAST)

    def test_new_days_are_added_and_old_ones_dropped(self):
        n = self.read(0, lambda d: d.update({LAST: 9}), today=3, oldest=7)  # the 24th wasn't over at the last scan
        self.assertEqual((n['total'], n['private'], len(n['days'])), (23 * 5 + 9 + 3, 0, 365))

    def test_private_work_switched_on_reads_the_year_again(self):
        self.assertIsNone(self.read(0, lambda d: d.update({'2026-12-20': 40}), recent_private=35))
        self.assertIsNone(self.read(0, recent_private=1, today=1))  # only today's

    def test_private_work_switched_off_reads_the_year_again(self):
        self.assertIsNone(self.read('all', lambda d: d.update(dict.fromkeys(d, 0))))

    def test_private_share_stays_exact(self):
        n = self.read('all', recent_private=38, today=3)
        self.assertEqual((n['total'], n['private']), (123, 123))
        self.assertIsNone(self.read(50, recent_private=20, today=3))  # some of both, and something new
        self.assertEqual(self.read(50, recent_private=20)['private'], 50)  # nothing new

    def test_quiet_people_with_private_work_are_read_once_a_week(self):
        quiet, busy = {'2026-01-01': 5, '2026-12-20': 0}, {'2026-12-20': 1}
        week = [date(2026, 12, 20) + timedelta(i) for i in range(7)]
        def times(days, private):
            got = 0
            for day in week:
                with patch.object(scan, 'YEAR', (day - timedelta(364), day)):
                    got += scan.due_today('U_abc', (days, 5, private), date(2026, 12, 15))
            return got
        self.assertEqual((times(quiet, 3), times(quiet, 0), times(busy, 3)), (1, 0, 0))

    def test_someone_with_nothing(self):
        n = add_recent(dict(id='x', days={str(END): 0}, total=0, private=0), ({}, 0, 0), date(2026, 12, 18), LAST)
        self.assertEqual(n['total'], 0)


class Quiet(unittest.TestCase):
    """People with nothing all year are read once a week, except those who count for an organization."""
    def days(self, gaps, starts=None, member=False, late=0):
        """Scan on a series of days with one person at work every day and 70 with nothing. Quiet person 0 may start on a day,
        and GitHub shows that work `late` days after it.
        Returns how many quiet people each scan read, and the total of person 0 after it."""
        day, got = date(2026, 12, 1), []
        with tempfile.TemporaryDirectory() as folder, patch.object(build, 'STORE', Path(folder)), patch('builtins.print'), patch.object(scan, 'PACE', [0, 0]):
            for gap in gaps:
                day += timedelta(gap)
                read = set()

                def fetch(ids, first, last, tries=2):
                    read.update(ids)
                    span = [first + timedelta(n) for n in range((last - first).days + 1)]
                    works = lambda i, d: int(i == 'busy' or i == 'q0' and starts is not None and d == starts and day >= d + timedelta(late))
                    return [dict(id=i, login=i, name=i, avatarUrl='', location='Riyadh', contributionsCollection=dict(restrictedContributionsCount=0, contributionCalendar=dict(
                        totalContributions=sum(works(i, d) for d in span), weeks=[dict(contributionDays=[dict(date=str(d), contributionCount=works(i, d)) for d in span])]))) for i in ids]
                users = {i: dict(id=i, login=i, name=i, avatarUrl='', location='Riyadh', company='@team' if member and i == 'q0' else None) for i in ['busy'] + [f'q{n}' for n in range(70)]}
                at = datetime(day.year, day.month, day.day, 23, 50, tzinfo=timezone.utc)
                with patch.object(scan, 'YEAR', (day - timedelta(364), day)), patch.object(scan, 'now', return_value=at), patch.object(scan, 'fetch', side_effect=fetch), \
                        patch.object(scan, 'discover', side_effect=lambda kind, limit: users if kind == 'user' else {'o': dict(id='o', login='team', name='', avatarUrl='')}), \
                        patch.object(scan, 'request', return_value=[]), patch.object(scan, 'graphql', return_value=dict(nodes=[])):
                    scan.scan(1000)
                db = scan.open_db()
                self.assertEqual(db.execute('select count(*) from people').fetchone()[0], 71)
                got.append((len(read - {'busy'}), db.execute("select raw from people where id = 'q0'").fetchone()[0]))
                db.close()
        return got

    def test_everyone_is_read_once_a_week(self):
        read = [n for n, _ in self.days([0] + [1] * 14)]
        self.assertEqual(read[0], 70)
        self.assertEqual((sum(read[1:8]), sum(read[8:15])), (70, 70))
        self.assertLess(max(read[1:]), 25)

    def test_someone_who_starts_is_never_missed(self):
        for gaps in ([0] + [1] * 16, [0] + [2] * 9, [0, 1, 5, 3, 1, 4, 2, 7], [0, 9, 9]):
            scans = [date(2026, 12, 1) + timedelta(sum(gaps[:n + 1])) for n in range(len(gaps))]
            for n in range(1, (scans[-1] - scans[0]).days - 7):
                self.assertEqual(self.days(gaps, scans[0] + timedelta(n))[-1][1], 1, (gaps, n))

    def test_work_that_shows_up_late_is_found(self):
        for late in (1, 3, 6):
            for n in range(3, 11):
                self.assertEqual(self.days([0] + [1] * 24, date(2026, 12, 1) + timedelta(n), late=late)[-1][1], 1, (late, n))

    def test_an_organization_is_always_up_to_date(self):
        for n in range(1, 8):
            start = date(2026, 12, 1) + timedelta(n)
            self.assertEqual(self.days([0] + [1] * n, start, member=True)[-1][1], 1)


class Guards(unittest.TestCase):
    """A poor scan never replaces a good one."""
    def scan(self, limit, before, found):
        with tempfile.TemporaryDirectory() as folder, patch.object(build, 'STORE', Path(folder)), patch('builtins.print'), patch.object(scan, 'PACE', [0, 0]):
            db = scan.open_db()
            with db:
                db.executemany("insert into people(id, login, saudi, raw, private, removed, days) values(?,?,1,1,0,0,'{}')", [(f'p{i}', f'l{i}') for i in range(before)])
            db.close()
            users = {f'p{i}': dict(login=f'l{i}', company=None) for i in range(20000)}
            orgs = {f'o{i}': dict(login=f'o{i}', name='', avatarUrl='') for i in range(1000)}
            counts = lambda ids, save, failed: save([dict(id=i, login='l', name='', avatarUrl='', location='Riyadh', total=int(int(i[1:]) < found), private=0, days={}) for i in ids])
            with patch.object(scan, 'discover', side_effect=lambda kind, limit: users if kind == 'user' else orgs), patch.object(scan, 'request', return_value=[]), \
                    patch.object(scan, 'count', side_effect=counts):
                try:
                    scan.scan(limit)
                except SystemExit as stop:
                    self.assertEqual(scan.open_db().execute('select count(*) from people').fetchone()[0], before)
                    return str(stop)
            return scan.open_db().execute('select count(*) from people where raw > 0').fetchone()[0]

    def test_far_fewer_people_than_last_time(self):
        everything = float('inf')
        self.assertIn('Only 11000 people', self.scan(everything, 14000, 11000))
        self.assertEqual(self.scan(everything, 14000, 13000), 13000)
        self.assertIn('Only 5000 people', self.scan(everything, 0, 5000))  # the first scan has nothing to compare with

    def test_a_trial_never_replaces_a_full_scan(self):
        self.assertIn('full scan', self.scan(200, 14000, 20))
        self.assertEqual(self.scan(200, 100, 20), 20)


class Older(unittest.TestCase):
    """The days that fall out of the 365 are kept for the monthly charts."""
    def test_days_from_january_2026_are_kept(self):
        year = date(2026, 1, 11), date(2027, 1, 10)
        saved = {str(year[0] - timedelta(20) + timedelta(i)): 3 for i in range(365)}  # from 22 December 2025, the scan of 20 days ago
        with tempfile.TemporaryDirectory() as folder, patch.object(build, 'STORE', Path(folder)), patch.object(scan, 'YEAR', year):
            db = scan.open_db()
            db.execute('insert into people(id, login, days) values(?,?,?)', ('p', 'someone', json.dumps(saved)))
            for _ in range(2):  # a second time adds nothing
                scan.keep_older(db)
                (days,), = db.execute('select days from older')
                self.assertEqual(json.loads(days), {f'2026-01-{d:02}': 3 for d in range(1, 11)})
            self.assertEqual(db.execute("select value from meta where key = 'held'").fetchone(), ('2026-01-01',))
            db.close()


class Search(unittest.TestCase):
    def test_a_search_with_too_many_results_is_split_by_join_date(self):
        start, found = datetime(2020, 1, 1, tzinfo=timezone.utc), {}
        joined = {scan.iso(start + timedelta(hours=i)): 'Cairo' if i == 7 else 'Riyadh' for i in range(3000)}

        def github(query, variables):
            """Tells how many match, but never shows more than 1,000 of them."""
            first, last = variables['q'].split('created:')[1].split('..')
            match = [dict(id=when, location=where) for when, where in joined.items() if first <= when <= last]
            return {'search': dict(userCount=len(match), nodes=match[:1000], pageInfo=dict(endCursor=None, hasNextPage=False))}

        with patch.object(scan, 'graphql', side_effect=github):
            scan.search('type:user', start, start + timedelta(200), float('inf'), found)
        self.assertEqual(set(found), {when for when, where in joined.items() if where == 'Riyadh'})


class Days(unittest.TestCase):
    def test_days_are_in_saudi_time_wherever_the_scan_runs(self):
        with patch.dict('os.environ', GITHUB_TOKEN='x'), patch('urllib.request.urlopen') as sent:
            sent.return_value.__enter__.return_value.read.return_value = b'{}'
            scan.request('https://api.github.com/graphql', {})
        self.assertEqual(sent.call_args[0][0].get_header('Time-zone'), 'Asia/Riyadh')


if __name__ == '__main__':
    unittest.main()

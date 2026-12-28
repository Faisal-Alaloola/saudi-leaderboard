import json, re, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
import build
import insights
import scan

DAY = date(2026, 12, 24)


class Insights(unittest.TestCase):
    """150 made-up developers, the first 8 of them in 3 organizations, published for real into a temporary folder."""
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.root = Path(cls.folder.name)
        with patch.object(build, 'STORE', cls.root), patch.object(insights, 'MIN_PEOPLE', 100), patch('builtins.print'):
            db = scan.open_db()
            with db:
                for i in range(150):
                    # Everyone works more on Tuesdays. Number 0 does 60 a day in the last 100 days, and number 149 made 9,999 on one day.
                    days = {str(d): (3 + i % 4 * 2 + 5 * (d.weekday() == 1)) * ((n + i) % 3 > 0) + 60 * (i == 0 and n < 100 and n % 2) + 9999 * (i == 149 and n == 40)
                            for n in range(364, -1, -1) for d in [DAY - timedelta(n)]}
                    total = sum(days.values())
                    db.execute('insert into people(id, login, name, avatar, saudi, raw, private, removed, org_count, days) values(?,?,?,?,1,?,?,0,1,?)',
                               (f'p{i}', f'someone-private-login-{i}', f'Someone Fullname {i}', 'a?s=80', total, total // 4, json.dumps(days)))
                db.executemany('insert into orgs(id, login, name, avatar) values(?,?,?,?)',
                               [('o1', 'one', 'One | The first company', 'a?s=80'), ('o2', 'two', '</script><b>Two', 'a?s=80'), ('o3', 'three', None, 'a?s=80')])
                db.executemany("insert into links values(?,?,'member',1)", [(f'o{1 + i % 3}', f'p{i}') for i in range(8)])
                db.executemany('insert into meta values(?, ?)', [('updated', f'{DAY}T12:00:00Z'), ('rules', '7')])
            db.close()
            scan.publish()
        cls.data = json.loads((cls.root / 'data/insights.json').read_text(encoding='utf-8'))
        cls.page = (cls.root / 'public/insights.html').read_text(encoding='utf-8')

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_nobody_is_named(self):
        for text in (self.page, json.dumps(self.data)):
            self.assertFalse('private-login' in text or 'Fullname' in text)

    def test_no_number_is_the_total_of_one_person(self):
        self.assertGreater(self.data['parts'][-1][1], 0)
        self.assertIsNone(self.data['parts'][-1][2])
        self.assertEqual([insights.rough(n) for n in (7, 99, 100, 984, 4473, 117386)], [7, 99, 100, 980, 4500, 120000])
        edges = [n for _, *both in self.data['parts'] for n in both if n]
        self.assertEqual(edges, [insights.rough(n) for n in edges])

    def test_the_numbers(self):
        d = self.data
        self.assertEqual((d['n'], len(d['parts']), d['lately'], d['public']), (365, 100, 150, 75))
        self.assertEqual({t[0] for t in d['team']}, {'One', '</script><b>Two', 'three'})
        self.assertEqual(sorted(t[1] for t in d['team']), [2, 3, 3])
        self.assertEqual(max(d['week'], key=lambda w: w[1])[0], 'Tuesday')
        self.assertEqual(sum(n for _, n in d['often']), 150)
        self.assertEqual({f[4] for k, f in d['findings'].items() if k in ('c6', 'c7', 'c9', 'c10')}, {'All 150 developers'})
        self.assertEqual({f[4] for k, f in d['findings'].items() if k in ('c1', 'c2', 'c5')}, {'8 people, 3 organizations'})
        self.assertEqual(d['part'], 5)  # 8 of 150
        self.assertEqual({len(r) for r in d['race']}, {len(d['months']) + 1})
        self.assertEqual([s[0] for s in d['switch'] if s[1]], ['One'])  # only number 0 has very busy days

    def test_the_story_stays_true(self):
        def told(months, running=False, typical=(3, 6), ramadan=-2, **changed):
            starts = [date(2026 + m // 12, m % 12 + 1, 1) for m in range(months)]
            d = {**self.data, 'growth': [[10, 2]] * months, 'race': [['One', *[1] * months], ['Two', *[2] * months]], **changed}
            out = insights.story(d, starts, 100, running, typical, ramadan)
            return out['lede'], {k: f[1] for k, f in out['findings'].items()}, {k: f[3] for k, f in out['findings'].items()}
        # Numbers in words, and only while the number of people didn't double
        self.assertEqual(told(2, growth=[[100, 10], [603, 18]])[0], 'The work grew six times. The number of people doing it didn’t even double.')
        for growth in ([[100, 10], [603, 20]], [[100, 10], [150, 11]]):
            self.assertNotIn('double', told(2, growth=growth)[0])
        self.assertEqual([told(2, growth=[[80, 10], [n, 10]])[2]['c6'] for n in (280, 80, 50)], [f'{n} contributions a day for each active person{end}' for n, end in ((28, ', up from 8.'), (8, '.'), (5, ', down from 8.'))])
        # A year later the first and the last month have the same name, and the last one isn't over
        self.assertIn('in January 2026. A few', told(13, True)[1]['c6'])
        self.assertIn('in January. A few', told(12)[1]['c6'])
        self.assertNotIn('typical', told(12, typical=(3, 3))[1]['c6'])
        race = [['One', 2, 2, *[1] * 10, 2], ['Two', 1, 1, *[2] * 10, 1]]
        self.assertEqual([told(13, True, race=race)[2]['c2'], told(12)[2]['c2']], ['First place hasn’t changed in 10 months.', 'First place hasn’t changed all year.'])
        # Ramadan is mentioned while it barely matters and the weeks around it are in the year
        week = lambda n, on: [str(date(2026, 3, 1) + timedelta(7 * n)), on]
        year = dict(events=[['Eid al-Fitr', '2026-03-19', '2026-03-22']], weeks=[week(0, 9), week(1, 9), week(2, 5), week(3, 5), week(4, 9)])
        self.assertEqual([told(12, ramadan=r, **year)[2]['c7'] for r in (-2, -30, None)], ['Activity drops at Eid, while Ramadan barely affects output.', *['Activity drops at Eid, then recovers.'] * 2])
        both = dict(events=[*year['events'], ['Eid al-Adha', '2026-04-06', '2026-04-08']], weeks=[*year['weeks'], week(5, 5), week(6, 9)])
        self.assertEqual(told(12, **both)[2]['c7'], 'Activity drops at each Eid, while Ramadan barely affects output.')
        self.assertIn('Ramadan was 2% below the average', told(12, **year)[1]['c7'])
        self.assertEqual(insights.in_ramadan([10] * 365, [date(2026, 1, 1) + timedelta(i) for i in range(365)]), 0)
        with patch.object(insights, 'RAMADAN', ('2027-02-08', '2027-03-08')):  # entered before its Eid is announced
            self.assertIsNone(insights.in_ramadan([10] * 365, [date(2026, 6, 1) + timedelta(i) for i in range(365)]))
        self.assertIsNone(insights.in_ramadan([10] * 365, [date(2026, 2, 1) + timedelta(i) for i in range(365)]))  # the weeks before it have left the year

    def test_the_page_is_complete(self):
        self.assertFalse(re.search(r'/\*(FONTS|DATA|SUN CSS|SUN JS|NOTE CSS)\*/|<!--(FOOT|SUN)-->|<!--slot', self.page))
        self.assertNotIn('</script><b>', self.page)
        self.assertIn('<link rel="canonical" href="https://gh-leaderboard.com/insights">', self.page)
        for name in ('index', 'how', 'join', 'insights'):
            text = (self.root / f'public/{name}.html').read_text(encoding='utf-8')
            self.assertEqual([h for h in re.findall(r'href="([\w-]+\.html)', text) if not (self.root / 'public' / h).exists()], [], name)
        plain = re.search(r'<noscript>(.*?)</noscript>', self.page, re.S)[1]  # what is left without JavaScript
        self.assertEqual(plain.count('<h2'), len(self.data['findings']))
        self.assertIn('8 people, 3 organizations', plain)
        self.assertTrue(50 < len(re.search(r'<meta name="description" content="(.*?)">', self.page)[1]) < 165)
        self.assertIn('/insights</loc>', (self.root / 'public/sitemap.xml').read_text())

    def test_a_small_trial_has_no_charts(self):
        with patch.object(build, 'STORE', self.root), patch('builtins.print'):
            found = scan.summarize()
        self.assertIsNone(insights.chart_numbers(found))

    def test_a_shortened_name_that_another_has_gives_way(self):
        names = insights.short_names([dict(login='a', name='Acme'), dict(login='b', name='Acme | Riyadh'), dict(login='c', name='A very long company name - Short'), dict(login='d', name='Center of Long Names (CLN) - University')])
        self.assertEqual(names, {'a': 'Acme', 'b': 'b', 'c': 'Short', 'd': 'CLN'})


if __name__ == '__main__':
    unittest.main()

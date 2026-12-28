"""What this repository may hold. It is public, so nothing about any person belongs in it."""
import json, re, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORG = {'rank', 'was', 'login', 'name', 'avatar', 'total', 'each', 'private', 'months', 'recent', 'active', 'days', 'badges', 'linked', 'removed', 'size'}
META = {'orgs', 'updated', 'since', 'badges', 'first', 'last', 'placed'}
BADGE = {'name', 'line', 'rule', 'tint', 'bg', 'on', 'group', 'held', 'year'}
CITY = {'rank', 'login', 'name', 'ar', 'size', 'total', 'each', 'private', 'months', 'recent', 'active', 'days', 'top'}

CHART = {'start', 'updated', 'months', 'axis', 'n', 'findings', 'part', 'parts', 'sum', 'lately', 'public', 'switch', 'race', 'lede',
         'team', 'growth', 'weeks', 'events', 'week', 'often', 'records'}


def whole(*rows):
    return all(type(n) is int for row in rows for n in (row if isinstance(row, list) else [row]))


class Repository(unittest.TestCase):
    def test_only_public_numbers(self):
        data = json.loads((ROOT / 'data/orgs.json').read_text(encoding='utf-8'))
        self.assertEqual(set(data), {'meta', 'orgs', 'cities', 'badges'})
        self.assertEqual(set(data['meta']), META)
        self.assertTrue(all(v is None or len(str(v)) < 40 for v in data['meta'].values()))
        self.assertLessEqual({k for b in data['badges'].values() for k in b}, BADGE)
        self.assertLessEqual({k for o in data['orgs'] for k in o}, ORG)
        self.assertLessEqual({k for c in data['cities'] for k in c}, CITY)
        for r in data['orgs'] + data['cities']:
            self.assertTrue(whole(*(r[k] for k in ('rank', 'total', 'each', 'private', 'size', 'months', 'recent', 'active'))), r['login'])
            self.assertRegex(r['days'], r'^-?\d+( -?\d+)*$')
            self.assertTrue(all(k in data['badges'] and type(n) is int for k, n in r.get('badges', ())), r['login'])
        self.assertTrue(all(o['size'] >= 2 for o in data['orgs']))
        self.assertTrue(all(c['size'] >= 10 for c in data['cities']))
        orgs = {o['login'] for o in data['orgs']}
        tops = [t for c in data['cities'] for t in c.get('top', ())]
        self.assertTrue(all(len(t) == 1 and t[0] in orgs for t in tops))  # an organization, without its total in the city

    def test_the_history(self):
        data = json.loads((ROOT / 'data/orgs.json').read_text(encoding='utf-8'))
        lines = (ROOT / 'data/history.csv').read_text().splitlines()
        self.assertEqual(lines[0], 'date,organization,rank,contributions,people')
        self.assertTrue(all(re.fullmatch(r'\d{4}-\d\d-\d\d,[\w-]+,\d+,\d+,\d+', l) and int(l.rsplit(',', 1)[1]) >= 2 for l in lines[1:]))
        last = data['meta']['last']
        self.assertEqual([l for l in lines[1:] if l[:10] >= last], [f"{last},{o['login']},{o['rank']},{o['total']},{o['size']}" for o in data['orgs']])

    def test_the_charts_name_only_organizations(self):
        data, charts = (json.loads((ROOT / f'data/{name}.json').read_text(encoding='utf-8')) for name in ('orgs', 'insights'))
        self.assertEqual(set(charts), CHART)
        self.assertEqual([[n, each] for _, n, each in charts['team']], [[o['size'], o['each']] for o in data['orgs']])
        for (name, *_), o in zip(charts['team'], data['orgs']):
            self.assertTrue(name == o['login'] or name in o['name'], name)
        names = {t[0] for t in charts['team']}
        self.assertLessEqual({r[0] for r in charts['race'] + charts['switch'] + charts['team']}, names)
        for _, who, _ in charts['records']:
            for name in sorted(names, key=len, reverse=True):
                who = who.replace(name, '')
            self.assertRegex(who, r'^(, |, and | and )*$')
        self.assertEqual(len(charts['parts']), 100)
        self.assertIsNone(charts['parts'][-1][2])  # it would be the total of one person
        edges = [str(n) for _, *both in charts['parts'] for n in both if n]
        self.assertEqual([n for n in edges if n[2:].strip('0')], [])  # rounded, since each is the total of someone

    def test_no_scan_results_in_git(self):
        if not (ROOT / '.git').exists():
            self.skipTest('not a Git checkout')
        files = subprocess.run(['git', '-c', 'core.quotePath=false', 'ls-files'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual([f for f in files if re.search(r'\.(db|xz|sqlite\d?|log|env|pem|key)\b|^(local|public)/|(^|/)days/|optout|people', f)], [])
        self.assertEqual({f for f in files if re.search(r'^data/|\.(json|csv|tsv|txt|js)$', f)}, {'data/orgs.json', 'data/history.csv', 'data/insights.json', 'site/fonts/LICENSE.txt'})
        self.assertEqual([f for f in files if re.search(r'\.(png|jpe?g|webp|gif|ico|svg)$', f) and not f.startswith('site/')], [])


if __name__ == '__main__':
    unittest.main()

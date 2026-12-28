import unittest
from datetime import date, timedelta
from pathlib import Path
import badges as b

DAYS = [date(2025, 12, 24) + timedelta(i) for i in range(365)]
person = lambda f: [f(d) for d in DAYS]
flat, office = person(lambda d: 5), person(lambda d: 0 if d.weekday() in (4, 5) else 5)
weekender = person(lambda d: 500 if d.weekday() in (4, 5) else 1)
eid = lambda d: any(x <= str(d) <= y for x, y in b.EIDS)


def won(*team, **others):
    return dict(b.award(DAYS, {'org': list(team), **others})[0]['org'])


class Badges(unittest.TestCase):
    def test_team_habits(self):
        even, desk = won(flat, flat, flat), won(office, office, office)
        self.assertEqual((even['full-house'], even['weekend-what-weekend'], even['lights-always-on'], even['ramadan-didnt-blink'], even['cruise-control']), (12, 12, 12, 1, 1))
        self.assertEqual(desk['friday-is-friday'], 12)
        self.assertNotIn('weekend-what-weekend', desk)

    def test_no_badge_describes_one_person(self):
        self.assertNotIn('weekend-what-weekend', won(weekender, office, office))
        self.assertFalse(set(won(flat, flat)) & {'full-house', 'lights-always-on', 'cruise-control', 'ramadan-didnt-blink'})
        self.assertNotIn('many-hands', won(*[flat] * 4, [20] * 365))
        self.assertIn('many-hands', won(*[flat] * 5))

    def test_eid_must_be_quiet_both_times(self):
        closed, once = person(lambda d: 0 if eid(d) else 5), person(lambda d: 0 if '2026-03-19' <= str(d) <= '2026-03-22' else 5)
        self.assertEqual(won(closed, closed, closed)['eid-means-eid'], 2)
        self.assertNotIn('eid-means-eid', won(once, once, once))

    def test_growth(self):
        up = person(lambda d: 3 ** d.month if d.year == 2026 else 0)
        got = won(up, up, up)
        self.assertEqual((got['lift-off'], got['new-high-score']), (11, 10))  # from February, and from March
        self.assertEqual(got['four-figure-day'], sum(3 * 3 ** d.month >= 1000 for d in DAYS[:-1] if d.year == 2026))

    def test_nothing_earned(self):
        self.assertEqual(won([0] * 365, [0] * 365), {})
        self.assertEqual(b.award(DAYS, {}), ({}, 'January to December 2026'))  # December 2026 counts early

    def test_other_months_count_only_when_complete(self):
        later = [d + timedelta(31) for d in DAYS]  # to 23 January 2027
        self.assertEqual(b.award(later, {})[1], 'February to December 2026')

    def test_first_steps(self):
        tiny, growing = person(lambda d: d.day == 1), person(lambda d: d.month if d.month < 4 else 0)
        self.assertEqual(won(tiny, tiny), {})
        got = won(growing, growing)
        self.assertEqual((got['first-fifty'], got['on-a-roll']), (1, 1))  # January, February, March, then nothing
        self.assertNotIn('on-a-roll', won(flat, [0] * 365))

    def test_people_get_the_badges_that_suit_one_person(self):
        got = {k: dict(v) for k, v in b.award_people(DAYS, {'flat': flat, 'office': office, 'none': [0] * 365}).items()}
        self.assertEqual(got['none'], {})
        self.assertEqual((got['flat']['weekend-what-weekend'], got['flat']['cruise-control'], got['office']['friday-is-friday']), (12, 1, 11))  # December has under 100 contributions so far
        self.assertFalse({k for v in got.values() for k in v} - set(b.SOLO))

    def test_every_badge_is_in_one_group(self):
        self.assertEqual(sorted(k for g in b.GROUPS.values() for k in g), sorted(b.BADGES))

    def test_every_badge_has_a_logo(self):
        self.assertEqual({p.stem for p in Path(b.__file__).with_name('site').joinpath('badges').glob('*.svg')}, set(b.BADGES))


class Steady(unittest.TestCase):
    def test_months_without_anything_are_not_steady(self):
        self.assertFalse(b.steady([0] * 11))
        self.assertTrue(b.steady([40] * 11))


if __name__ == '__main__':
    unittest.main()

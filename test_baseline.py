import random
import unittest
from datetime import date, timedelta
from baseline import active, automated, by_day, hundredths, month_starts, monthly, recent

START = date(2026, 1, 1)
FREE = (4, 5)  # Friday and Saturday


def year(count):
    return {str(d): count(d) for d in (START + timedelta(i) for i in range(365))}


def person(d):
    """Uneven weekday work, weekends off."""
    return 0 if d.weekday() in FREE else d.day * 7 % 60


def run(first, length, level, rest=person):
    return year(lambda d: level if 0 <= (d - first).days < length else rest(d))


class Baseline(unittest.TestCase):
    def test_days_as_text(self):
        self.assertEqual(by_day([0, 0, 3, 0, 12, 12.4, 0, 0, 0]), '-2 3 -1 12 12 -3')
        self.assertEqual((by_day([5]), by_day([0] * 365)), ('5', '-365'))
        row = [random.choice((0, 0, 0, 1, 40)) for _ in range(365)]
        self.assertEqual([n for t in by_day(row).split() for n in ([0] * -int(t) if t[0] == '-' else [int(t)])], row)

    def test_each_hundredth_of_the_developers(self):
        got = hundredths(range(1, 1001))
        self.assertEqual((len(got), got[0][1:], got[99][1:]), (100, [1, 10], [991, 1000]))
        self.assertAlmostEqual(sum(p[0] for p in got), 100, delta=.1)
        self.assertEqual(sum(b - a + 1 for _, a, b in hundredths(range(1, 13925))), 13924)  # nobody is left out

    def test_script_plus_real_work_keeps_the_real_work(self):
        days = year(lambda d: 100 + person(d))
        kept, real = sum(days.values()) - automated(days), sum(year(person).values())
        self.assertTrue(real <= kept <= real + 100 * 5)  # a run starts and ends on a day at the level

    def test_ordinary_people_unchanged(self):
        self.assertEqual(automated(year(person)), 0)
        self.assertEqual(automated(year(lambda d: d.day * 7 % 60)), 0)
        r = random.Random(1)
        self.assertEqual(automated(year(lambda d: round(r.lognormvariate(4, 0.8)))), 0)  # busy every day, uneven

    def test_run_of_any_length_from_ten_days(self):
        for length in (10, 14, 40, 200):
            self.assertEqual(automated(run(date(2026, 3, 10), length, 700)), 700 * length)
        self.assertEqual(automated(run(date(2026, 3, 10), 9, 700)), 0)

    def test_noisy_script_with_missed_days(self):
        r = random.Random(2)
        days = year(lambda d: 0 if d.day == 17 else round(r.gauss(400, 12)))
        self.assertGreater(automated(days), 0.97 * sum(days.values()))

    def test_level_steps_are_followed(self):
        days = year(lambda d: 1000 if d.month < 4 else 350 if d.month < 6 else 0)
        self.assertEqual(automated(days), sum(days.values()))

    def test_floor_seen_only_at_weekends_needs_five_weeks(self):
        busy = lambda d: 50 if d.weekday() in FREE else 80 + person(d)  # 50 from a script, never alone on a workday
        for weeks, caught in ((4, 0), (6, 50 * (7 * 6 - 5))):
            days = year(lambda d: busy(d) if 0 <= (d - date(2026, 3, 1)).days < 7 * weeks else 0)
            self.assertEqual(automated(days), caught)

    def test_a_week_away_from_the_level_ends_the_run(self):
        days = run(date(2026, 2, 1), 20, 100, lambda d: 200 + d.day * 37 % 300)  # then always far above 100
        self.assertEqual(automated(days), 100 * 20)

    def test_a_second_run_soon_after_the_first_is_found(self):
        gap = ([0] * 6 + [500]) * 7  # back at the level once a week: the first run's score falls but never ends
        rows = [500] * 60 + gap + [500] * 20 + [0] * 236
        days = {str(START + timedelta(i)): n for i, n in enumerate(rows)}
        self.assertEqual(automated(days), 500 * 81)  # 60 days, then 21 from the last day of the gap

    def test_small_steady_numbers_unchanged(self):
        self.assertEqual(automated(year(lambda d: 9)), 0)

    def test_never_removes_more_than_was_done(self):
        r = random.Random(3)
        for _ in range(50):
            level = r.choice([12, 60, 900])
            days = year(lambda d: r.choice([0, level, level, level + 1, r.randrange(2000)]))
            self.assertLessEqual(automated(days), sum(days.values()))

    def test_months_add_up_to_what_is_left(self):
        days = run(date(2026, 3, 10), 60, 700)
        days = {**year(lambda d: d.day * 7 % 60), **{d: c for d, c in days.items() if c}}
        starts = month_starts(min(days), max(days))
        self.assertAlmostEqual(sum(monthly(days, {}, starts)), sum(days.values()) - automated(days), delta=6)
        self.assertEqual(len(monthly(days, {}, starts)), 12)

    def test_bars_are_calendar_months(self):
        def bars(first, last, since=None):
            """Bars for one contribution a day in the 365 days to `last`, with older days held back to `since`."""
            days = {str(first + timedelta(i)): 1 for i in range((last - first).days + 1)}
            older = {str(since + timedelta(i)): 1 for i in range((first - since).days)} if since else {}
            return monthly(days, older, month_starts(str(since or first), str(last)))
        full = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30]
        self.assertEqual(bars(date(2025, 12, 25), date(2026, 12, 24)), [7 + 31, *full[1:], 24])
        self.assertEqual(bars(date(2026, 1, 1), date(2026, 12, 31), date(2025, 12, 25)), [7 + 31, *full[1:], 31])
        self.assertEqual(bars(date(2026, 1, 2), date(2027, 1, 1), date(2026, 1, 1)), [*full, 31, 1])
        self.assertEqual(bars(date(2026, 1, 16), date(2027, 1, 15), date(2026, 1, 1)), [*full, 31, 15])
        self.assertEqual(month_starts('2027-02-01', '2028-02-29')[::12], ['2027-02-01', '2028-02-01'])

    def test_recent_days_end_yesterday(self):
        rows = [0] * 184 + [1] * 90 + [2] * 60 + [3] * 30 + [1000]  # today is incomplete, so its 1000 is left out
        self.assertEqual(recent(rows), [90, 210, 60, 90])
        self.assertEqual(active(rows), [30, 90, 181])


if __name__ == '__main__':
    unittest.main()

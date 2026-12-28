import unittest
from unittest.mock import patch
import scan
from scan import counts_for, is_team


class Orgs(unittest.TestCase):
    def test_who_counts_where(self):
        two = {'a': 1, 'b': 2}
        self.assertEqual(counts_for(None, {'a': 1}, {'a'}), 1)
        self.assertEqual(counts_for('@B', two, {'a', 'b'}), 2)
        self.assertEqual(counts_for('Engineer @a ', {'a': 1}, {'a', 'abroad'}), 1)
        for company in (None, '', 'a', '@a @b', '@a @abroad', '@abroad', 'me@a.com'):
            self.assertIsNone(counts_for(company, two, {'a', 'b', 'abroad'}), company)

    def test_a_real_organization_abroad_wins_over_the_only_membership(self):
        answer = {'o0': {'login': 'Abroad'}, 'o1': None}  # GitHub has no organization called "mistyped"
        with patch.object(scan, 'graphql', return_value=answer) as asked:
            self.assertEqual(scan.real_orgs({'mistyped', 'abroad'}), {'abroad'})
        self.assertIn('o0:organization(login:"abroad"){login} o1:organization(login:"mistyped"){login}', asked.call_args[0][0])
        self.assertIsNone(counts_for('@abroad', {'a': 1}, {'a', 'abroad'}))
        self.assertEqual(counts_for('@mistyped', {'a': 1}, {'a'}), 1)
        self.assertEqual(counts_for('@mistyped @a', {'a': 1, 'b': 2}, {'a', 'b'}), 1)  # it doesn't hide the one that is right

    def test_an_organization_abroad_counts_whoever_else_is_in_it(self):
        for others in ({}, {'q': {'other', 'abroad'}}):  # GitHub is only asked about names nobody is known to be in
            named = {'p': {'a'}} | others
            with patch.object(scan, 'graphql', side_effect=lambda query, _: {'o0': {'login': 'Abroad'}} if '"abroad"' in query else {}):
                scan.add_claims(named, {'p': '@Abroad'})
            self.assertEqual(named['p'], {'a', 'abroad'})
            self.assertIsNone(counts_for('@Abroad', {'a': 1}, named['p']))

    def test_nobody_to_ask_about(self):
        with patch.object(scan, 'graphql') as asked:
            self.assertEqual(scan.real_orgs(set()), set())
        asked.assert_not_called()

    def test_teams(self):
        self.assertTrue(is_team([94, 6]))
        self.assertFalse(is_team([95, 5]))
        self.assertFalse(is_team([100]))
        self.assertFalse(is_team([]))


if __name__ == '__main__':
    unittest.main()

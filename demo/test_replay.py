"""Check live Python scenarios for cost, feasibility and input isolation."""

import unittest

from demo.replay import build_report


class PublicReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {case['id']: case for case in build_report()['cases']}

    def test_rush_case_checks_shared_inventory(self):
        early = self.cases['early']
        initial = early['initial']['objective']
        self.assertEqual(initial['no_action']['cost_cents'], 24_500)
        self.assertEqual(initial['optimized'], dict(cost_cents=2_000, protected=2, unresolved=0))
        mild, severe = early['events']
        self.assertTrue(mild['old_plan_valid'])
        self.assertEqual(mild['revised']['objective']['optimized'], initial['optimized'])
        self.assertFalse(severe['old_plan_valid'])
        self.assertEqual(severe['revised']['objective']['optimized'],
                         dict(cost_cents=16_400, protected=1, unresolved=1))
        self.assertEqual((mild['available_before'], severe['available_before']), (10, 10))

    def test_extended_case_uses_procurement_and_production(self):
        initial = self.cases['extended']['initial']
        self.assertEqual(initial['objective']['optimized']['protected'], 5)
        self.assertLess(initial['objective']['optimized']['cost_cents'],
                        initial['objective']['greedy']['cost_cents'])
        self.assertTrue(initial['procurement'])
        self.assertTrue(initial['production'])

    def test_every_report_balances_orders_and_cost(self):
        for case in self.cases.values():
            for stage in (case['initial'], *(event['revised'] for event in case['events'])):
                with self.subTest(case=case['id'], result=stage['objective']):
                    optimized = stage['objective']['optimized']
                    for counts in stage['objective'].values():
                        self.assertEqual(counts['protected'] + counts['unresolved'], len(stage['order_ids']))
                    self.assertEqual(stage['audit'], 'PASSED')
                    self.assertEqual(sum(stage['cost_breakdown_cents'].values()), optimized['cost_cents'])


if __name__ == '__main__':
    unittest.main()

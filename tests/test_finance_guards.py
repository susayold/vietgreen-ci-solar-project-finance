import unittest

from analytics.debt_sculpting import coverage_ratio, forward_rebuild
from analytics.v4_returns import xirr, xnpv


class FinanceGuards(unittest.TestCase):
    def test_annual_return_is_scale_independent(self):
        for scale in [1e-14, 1, 1e18]:
            self.assertAlmostEqual(xirr([-100 * scale, 110 * scale]), 0.1, places=10)
        self.assertAlmostEqual(xirr([0] + [-100, 110] + [0] * 110), 0.1, places=10)
        flows = [-100] + [0] * 99 + [50]
        self.assertAlmostEqual(xirr(flows), 0.5 ** 0.01 - 1, places=10)
        self.assertIsNone(xirr([-1, 1.1], iterations=1))
        self.assertIsNone(xirr([0, 1, 2]))

    def test_invalid_data_cannot_create_a_return(self):
        for value in [float("nan"), float("inf"), float("-inf")]:
            with self.assertRaises(ValueError):
                xirr([-100, value, 110])
            with self.assertRaises(ValueError):
                xnpv(value, [-100, 110])
            with self.assertRaises(ValueError):
                forward_rebuild(100, [value], 0.1, 1.2)

    def test_coverage_uses_all_periods_and_preserves_losses(self):
        with self.assertRaises(ValueError):
            coverage_ratio([100], [20, 40])
        with self.assertRaises(ValueError):
            coverage_ratio([100, 10], [20, -40])
        with self.assertRaises(ValueError):
            forward_rebuild(100, [60], 0.1, 0)
        row = forward_rebuild(100, [-5], 0.1, 1.2)[0]
        self.assertEqual(row["principal"], 0)
        self.assertEqual(row["dscr"], -0.5)
        self.assertEqual(row["dscr"], coverage_ratio([-5], [row["debt_service"]]))

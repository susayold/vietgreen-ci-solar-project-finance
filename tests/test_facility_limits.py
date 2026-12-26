"""Synthetic counterexamples for the shared facility and lender price tests."""
import unittest

from analytics.debt_sculpting import forward_rebuild
from analytics.run_core_model import facility_size
from analytics.v4_phase1_engine import debt_metrics, evaluate, solve_ppa


class FacilityTests(unittest.TestCase):
    project = {"_capex_vnd": 12_000_000_000, "proposed_capacity_kwp": 1000,
               "weighted_avoided_tariff_vnd_kwh": 2500}
    terms = {"debt_tenor_years": 10, "leverage_cap": 0.65}

    def test_full_leverage_amortizes_at_lender_floor(self):
        zone = solve_ppa(self.project, 1_400_000, 1, 15, self.terms)
        floor = zone["lender_floor_vnd_kwh"]
        target = 7_800_000_000
        self.assertEqual(zone["lender_solver_status"], "ROOT_CONVERGED")
        self.assertLess(abs(zone["lender_solver_residual"]), 1e-10)
        for price in (floor, floor-1, 943):
            result = evaluate(self.project, price, 1_400_000, self.terms)
            if price < floor:
                self.assertLess(result["debt"], target)
                continue
            self.assertAlmostEqual(result["debt"], target, delta=0.01)
            rows = forward_rebuild(target, result["cfads"][:10], result["rate"], 1.30)
            self.assertAlmostEqual(rows[-1]["closing"], 0, delta=0.01)
            self.assertGreaterEqual(result["min_dscr"], 1.30-1e-10)

    def test_cash_limits_apply_in_both_engines(self):
        terms = dict(self.terms, debt_tenor_years=2, sizing_dscr=1.2,
                     sculpting_dscr=1.6, all_in_rate=0)
        for field, floor, expected in [("sculpting_dscr", 1.6, 125),
                                       ("llcr_floor", 2, 100), ("plcr_floor", 2.5, 80),
                                       ("minimum_covenant_dscr", 2, 100)]:
            with self.subTest(field=field):
                case = {**terms, field:floor}
                core = facility_size([100,100], 1000, case)
                v4 = debt_metrics([100,100], 1000, case)
                self.assertAlmostEqual(core["debt"], expected)
                self.assertEqual(v4["debt"], core["debt"])
                self.assertAlmostEqual(core["schedule"][-1]["closing"], 0)

    def test_reject_truncated_or_invalid_terms(self):
        for key,bad in [("debt_tenor_years", 2.5), ("debt_tenor_years", 12),
                        ("llcr_floor", 0), ("plcr_floor", float("nan")),
                        ("leverage_cap", 1.1), ("sculpting_dscr", -1)]:
            for engine in (facility_size, debt_metrics):
                with self.subTest(key=key, engine=engine), self.assertRaises(ValueError):
                    engine([100]*10, 1000, {**self.terms, key:bad})

    def test_zero_debt_has_no_lender_floor(self):
        result = solve_ppa(self.project, 1_400_000, 1, 15, {**self.terms, "leverage_cap":0})
        self.assertEqual(result["lender_floor_vnd_kwh"], 0)
        self.assertEqual(result["lender_solver_status"], "NO_DEBT")

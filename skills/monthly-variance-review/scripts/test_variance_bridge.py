#!/usr/bin/env python3
"""Regression, boundary and metamorphic tests of the shipped calculator."""
import copy
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from variance_bridge import calculate, display

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads((ROOT / "examples/revenue.json").read_text(encoding="utf-8"))


def case(baseline, actual, kind="revenue"):
    data = copy.deepcopy(EXAMPLE)
    data.pop("reported_totals")
    data.update(baseline=baseline, actual=actual, metric_kind=kind)
    return data


def row(item, quantity, price):
    return {"id": item, "quantity": str(quantity), "price": None if price is None else str(price)}


def exact(value):
    return Fraction(value["exact"])


class BridgeTests(unittest.TestCase):
    def assert_closed(self, result):
        self.assertEqual(exact(result["baseline"]) + sum(exact(v) for v in result["drivers"].values()), exact(result["actual"]))
        self.assertTrue(result["reconciliation"]["exact"])
        self.assertEqual(exact(result["reconciliation"]["unexplained"]), 0)

    def test_original_missing_3000_regression(self):
        result = calculate(EXAMPLE)
        self.assertEqual([exact(result["drivers"][k]) for k in ("volume", "mix", "price")], [28000, 12000, 6000])
        self.assertEqual(exact(result["total_variance"]), 46000)
        self.assertEqual(46000 - (28000 + 10000 + 5000), 3000)
        self.assertTrue(result["reconciliation"]["reported_totals_checked"])
        self.assert_closed(result)

    def test_payroll_missing_2000_regression(self):
        data = case([row("FTE", 100, 1000)], [row("FTE", 120, 1100)], "expense")
        data["context"]["quantity_unit"] = "period-average paid FTE"
        result = calculate(data)
        self.assertEqual([exact(result["drivers"][k]) for k in ("volume", "mix", "price")], [20000, 0, 12000])
        self.assertEqual(exact(result["total_variance"]), 32000)
        self.assertEqual(result["favorability"], "unfavorable")
        self.assert_closed(result)

    def test_two_factor_and_favorability(self):
        result = calculate(case([row("A", 10000, 50)], [row("A", 11000, 48)]))
        self.assertEqual([exact(result["drivers"][k]) for k in ("volume", "mix", "price")], [50000, 0, -22000])
        self.assertEqual(result["drivers"]["price"]["favorability"], "unfavorable")
        self.assertEqual(result["favorability"], "favorable")

    def test_729_scenarios_and_invariants(self):
        count = 0
        # 3^6 independent quantity/mix/price settings, including zero item shares.
        for q0, q1, s0, s1, p1a, p1b in itertools.product(
            (40, 80, 120), (40, 80, 120), (0, Fraction(1, 2), 1),
            (0, Fraction(1, 2), 1), (0, 90, 110), (0, 180, 220)
        ):
            rows0 = [row("A", int(q0*s0), 100), row("B", int(q0*(1-s0)), 200)]
            rows1 = [row("A", int(q1*s1), p1a), row("B", int(q1*(1-s1)), p1b)]
            result = calculate(case(rows0, rows1))
            self.assert_closed(result)
            self.assertEqual(exact(result["baseline"]), q0*s0*100 + q0*(1-s0)*200)
            self.assertEqual(exact(result["actual"]), q1*s1*p1a + q1*(1-s1)*p1b)
            if q0 == q1:
                self.assertEqual(exact(result["drivers"]["volume"]), 0)
            if s0 == s1:
                self.assertEqual(exact(result["drivers"]["mix"]), 0)
            # Reordering items must not change the result.
            self.assertEqual(result, calculate(case(rows0[::-1], rows1[::-1])))
            count += 1
        self.assertEqual(count, 729)

    def test_scale_and_product_split_invariance(self):
        original = calculate(EXAMPLE)
        scaled = copy.deepcopy(EXAMPLE)
        scaled.pop("reported_totals")
        for label in ("baseline", "actual"):
            for item in scaled[label]:
                item["price"] = str(int(item["price"]) * 7)
        result = calculate(scaled)
        for key in original["drivers"]:
            self.assertEqual(exact(result["drivers"][key]), 7*exact(original["drivers"][key]))
        split = copy.deepcopy(EXAMPLE)
        for label in ("baseline", "actual"):
            a, b = split[label]
            split[label] = [row("A1", int(a["quantity"])//2, a["price"]), row("A2", int(a["quantity"])//2, a["price"]), b]
        self.assertEqual(original["drivers"], calculate(split)["drivers"])

    def test_zero_new_exited_and_missing_price_fallback(self):
        cases = [
            ([row("A", 0, None)], [row("A", 10, 5)], 50),
            ([row("A", 10, 5)], [row("A", 0, None)], -50),
            ([row("A", 0, None)], [row("A", 0, None)], 0),
            ([row("A", 1, 10)], [row("A", 1, 10), row("B", 2, 20)], 40),
            ([row("A", 1, 10), row("B", 2, 20)], [row("A", 1, 10)], -40),
            ([row("A", 0, None), row("B", 1, 10)], [row("A", 1, 5), row("B", 1, 10)], 5),
        ]
        for b, a, expected in cases:
            with self.subTest(b=b, a=a):
                result = calculate(case(b, a))
                self.assertEqual(result["mode"], "item_amount_bridge")
                self.assertTrue(result["fallback_reasons"])
                self.assertEqual(exact(result["total_variance"]), expected)
                self.assert_closed(result)
                if not exact(result["baseline"]):
                    self.assertIsNone(result["variance_percent"])

    def test_zero_net_variance_has_no_driver_share(self):
        result = calculate(case([row("A", 10, 10)], [row("A", 20, 5)]))
        self.assertEqual(exact(result["total_variance"]), 0)
        self.assertEqual(exact(result["drivers"]["volume"]), 100)
        self.assertEqual(exact(result["drivers"]["price"]), -100)
        self.assertTrue(all(v["share_of_total_percent"] is None for v in result["drivers"].values()))

    def test_rounding_never_becomes_unexplained_or_plug(self):
        result = calculate(case([row("A", 1, "0.004")], [row("A", 2, "0.006")]))
        self.assert_closed(result)
        self.assertEqual(exact(result["total_variance"]), Fraction("0.008"))
        self.assertEqual(result["reconciliation"]["display_rounding_only_difference"]["display"], "0.01")
        self.assertEqual(display(Fraction("-1.005")), "-1.01")
        result = calculate(case([row("A", 1, 1), row("B", 2, 2)], [row("A", 1, 1), row("B", 3, 2)]))
        self.assertEqual(result["drivers"]["volume"]["exact"], "5/3")
        self.assert_closed(result)

    def test_bad_inputs_are_rejected(self):
        mutations = [
            lambda d: d["baseline"].append(copy.deepcopy(d["baseline"][0])),
            lambda d: d["baseline"][0].update(quantity="-1"),
            lambda d: d["baseline"][0].update(price="-1"),
            lambda d: d["baseline"][0].update(price=None),
            lambda d: d["baseline"][0].update(quantity=True),
            lambda d: d["baseline"][0].update(price="NaN"),
            lambda d: d["baseline"][0].update(price="Infinity"),
            lambda d: d["baseline"][0].update(price="wrong"),
            lambda d: d.update(baseline=[]),
            lambda d: d.update(actual=None),
            lambda d: d.update(metric_kind="anything"),
            lambda d: d["context"].pop("currency"),
            lambda d: d["reported_totals"].update(actual="186001"),
            lambda d: d.update(reported_totals={}),
        ]
        for mutate in mutations:
            data = copy.deepcopy(EXAMPLE)
            mutate(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                calculate(data)

    def test_cli_valid_invalid_and_read_only(self):
        source = ROOT / "examples/revenue.json"
        before = source.read_bytes()
        run = subprocess.run([sys.executable, str(ROOT / "scripts/variance_bridge.py"), str(source)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assert_closed(json.loads(run.stdout))
        self.assertEqual(source.read_bytes(), before)
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "bad.json"
            bad.write_text('{"baseline":', encoding="utf-8")
            run = subprocess.run([sys.executable, str(ROOT / "scripts/variance_bridge.py"), str(bad)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertIn("error", json.loads(run.stderr))


if __name__ == "__main__":
    unittest.main(verbosity=2)

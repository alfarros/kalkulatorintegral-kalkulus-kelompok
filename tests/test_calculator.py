"""Pengujian otomatis untuk KalkulusKu (10+ kasus uji fungsional, edge case, dan keamanan)."""

from __future__ import annotations

import os
import sys
import unittest

# Pastikan root project masuk sys.path saat dijalankan langsung
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from app import app


class KalkulusKuTestCase(unittest.TestCase):
    """Suite pengujian endpoint Flask (/api/integrate, /api/preview, /api/plot)."""

    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def _integrate(self, expression: str, mode: str = "indefinite", lower: str = "", upper: str = ""):
        return self.client.post(
            "/api/integrate",
            json={
                "expression": expression,
                "mode": mode,
                "lower": lower,
                "upper": upper,
            },
        )

    # ------------------------------------------------------------------
    # 1-4: Integral Tak Tentu
    # ------------------------------------------------------------------
    def test_01_indefinite_x_squared(self):
        resp = self._integrate("x^2", "indefinite")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertIn("x**3/3 + C", data["plain_result"])
        self.assertEqual(data["steps"][0]["title"], "Identifikasi bentuk integral")
        self.assertTrue(len(data["steps"]) >= 3)

    def test_02_indefinite_sin_x(self):
        resp = self._integrate("sin(x)", "indefinite")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertIn("-cos(x) + C", data["plain_result"])

    def test_03_indefinite_one_over_x(self):
        resp = self._integrate("1/x", "indefinite")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertIn(r"\ln\left|x\right| + C", data["result_latex"])

    def test_04_indefinite_exp_2x(self):
        resp = self._integrate("e^(2x)", "indefinite")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertIn("exp(2*x)/2 + C", data["plain_result"])
        methods = [s["method"] for s in data["steps"]]
        self.assertIn("Substitusi", methods)

    def test_05_indefinite_integration_by_parts_x_sin_x(self):
        resp = self._integrate("x*sin(x)", "indefinite")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        methods = [s["method"] for s in data["steps"]]
        self.assertIn("Integral Parsial", methods)

    def test_06_indefinite_partial_fractions(self):
        resp = self._integrate("1/(x^2 - 1)", "indefinite")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        methods = [s["method"] for s in data["steps"]]
        self.assertIn("Pecahan Parsial", methods)

    # ------------------------------------------------------------------
    # 7-10: Integral Tentu
    # ------------------------------------------------------------------
    def test_07_definite_x_squared_0_to_1(self):
        resp = self._integrate("x^2", "definite", "0", "1")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["numeric_approx"], "0.333333")
        self.assertTrue(len(data["plot"]["shaded_segments"]) >= 1)

    def test_08_definite_sin_x_0_to_pi(self):
        resp = self._integrate("sin(x)", "definite", "0", "pi")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["result_latex"], "2")
        self.assertEqual(data["numeric_approx"], "2.000000")

    def test_09_definite_improper_arctan_neg_oo_to_oo(self):
        resp = self._integrate("1/(1+x^2)", "definite", "-oo", "+oo")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["result_latex"], r"\pi")
        self.assertEqual(data["numeric_approx"], "3.141593")

    def test_10_definite_no_closed_form_gaussian_0_to_1(self):
        resp = self._integrate("e^(-x^2)", "definite", "0", "1")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "no_closed_form")
        self.assertEqual(data["status_label"], "Tidak ada bentuk tertutup")
        self.assertEqual(data["numeric_approx"], "0.746824")

    # ------------------------------------------------------------------
    # 11-15: Edge Cases, Divergen, Keamanan, Preview & Plot
    # ------------------------------------------------------------------
    def test_11_divergent_one_over_x_neg1_to_1(self):
        resp = self._integrate("1/x", "definite", "-1", "1")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "divergent")
        self.assertEqual(data["status_label"], "Divergen")
        self.assertIsNone(data["numeric_approx"])
        self.assertIn(0.0, data["plot"]["asymptotes"])

    def test_12_divergent_infinite_bound(self):
        resp = self._integrate("1/x", "definite", "1", "+oo")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "divergent")

    def test_13_invalid_inputs_return_json_error(self):
        bad_inputs = [
            "",
            "x^^2",
            "sin(",
            "y^2 + 1",
            "__import__('os').system('echo hacked')",
            "eval('2+2')",
            "10^1000",
        ]
        for expr in bad_inputs:
            resp = self._integrate(expr, "indefinite")
            self.assertEqual(resp.status_code, 400, f"Seharusnya 400 untuk input: {expr!r}")
            data = resp.get_json()
            self.assertIn("error", data)
            self.assertTrue(len(data["error"]) > 0)

    def test_14_invalid_bound_with_variable_x(self):
        resp = self._integrate("x^2", "definite", "0", "x+1")
        self.assertEqual(resp.status_code, 400)
        self.assertIn("error", resp.get_json())

    def test_15_preview_and_plot_endpoints(self):
        prev = self.client.post(
            "/api/preview",
            json={"expression": "1/(1+x^2)", "mode": "definite", "lower": "-oo", "upper": "+oo"},
        )
        self.assertEqual(prev.status_code, 200)
        pdata = prev.get_json()
        self.assertTrue(pdata["valid"])
        self.assertIn(r"\int_{-\infty}^{\infty}", pdata["latex"])

        plot_resp = self.client.post(
            "/api/plot",
            json={
                "expression": "sin(x)",
                "mode": "definite",
                "lower": "0",
                "upper": "pi",
                "x_min": -3,
                "x_max": 6,
            },
        )
        self.assertEqual(plot_resp.status_code, 200)
        plot = plot_resp.get_json()["plot"]
        self.assertEqual(plot["x_min"], -3.0)
        self.assertEqual(plot["x_max"], 6.0)
        self.assertTrue(len(plot["x"]) > 100)


if __name__ == "__main__":
    unittest.main(verbosity=2)

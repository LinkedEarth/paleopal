#!/usr/bin/env python3
"""Unit tests for verification.py (standard library only).

Run from the backend directory:

  cd backend
  python agents/code/test_verification.py

verification.py is loaded straight from its file so that importing it does
not pull in the code agent package (and its LangGraph dependencies).
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys
import types
import unittest

_HERE = pathlib.Path(__file__).parent


def _load_verification():
    pkg = types.ModuleType("_verification_pkg")
    pkg.__path__ = [str(_HERE)]
    sys.modules["_verification_pkg"] = pkg
    for name in ("api_validation", "verification"):
        spec = importlib.util.spec_from_file_location(
            f"_verification_pkg.{name}", _HERE / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
    return sys.modules["_verification_pkg.verification"]


v = _load_verification()

# A complete, correct peak-detection pipeline.
GOOD = (
    "psd = ts.standardize().spectral(method='lomb_scargle').signif_test()\n"
    "psd.plot({kwargs})\n"
)


def _finding(findings, rule):
    return next(f for f in findings if f.rule == rule)


class PlotInLoglogTests(unittest.TestCase):
    task = {"objective": "peak_detection", "expects_plot": True}

    def test_default_plot_passes(self):
        findings = v.run_checks(GOOD.format(kwargs=""), self.task)
        self.assertEqual(_finding(findings, "plot_in_loglog").status, "ok")

    def test_explicit_true_passes(self):
        findings = v.run_checks(GOOD.format(kwargs="in_loglog=True"), self.task)
        self.assertEqual(_finding(findings, "plot_in_loglog").status, "ok")

    def test_explicit_false_is_flagged(self):
        findings = v.run_checks(GOOD.format(kwargs="in_loglog=False"), self.task)
        self.assertEqual(_finding(findings, "plot_in_loglog").status, "violated")


class CheckNewCodeTests(unittest.TestCase):
    task = {"objective": "peak_detection", "expects_plot": True}
    good = "b = a.standardize().spectral(method='lomb_scargle').signif_test()\nb.plot()"

    def status(self, cells, code, rule):
        return _finding(v.check_new_code(cells, code, self.task), rule).status

    def test_a_users_earlier_plot_does_not_count_against_new_code(self):
        cells = ["plt.plot(a.time, a.value)"]
        self.assertEqual(self.status(cells, self.good, "object_not_dismantled"), "ok")

    def test_new_code_is_still_checked(self):
        self.assertEqual(self.status([], "plt.plot(a.time, a.value)", "object_not_dismantled"), "violated")

    def test_workflow_checks_see_steps_in_earlier_cells(self):
        cells = ["b = a.standardize()"]
        code = "c = b.spectral(method='lomb_scargle').signif_test()\nc.plot()"
        self.assertEqual(self.status(cells, code, "required_steps_present"), "ok")
        self.assertEqual(self.status([], code, "required_steps_present"), "violated")


class PreprocessingOrderTests(unittest.TestCase):
    """The order is judged along each series' own history, not across the whole notebook."""
    task = {"objective": "exploratory"}
    load = ["import pyleoclim as pyleo", "lr04 = pyleo.utils.load_dataset('LR04')"]

    def status(self, cells, code):
        return _finding(v.check_new_code(self.load + cells, code, self.task),
                        "preprocessing_order")

    def test_a_dead_branch_does_not_mix_with_another_series(self):
        # Seen 2026-12-03: the researcher detrended and standardized; PaleoPAL regridded the
        # detrended series and standardized again. The researcher's standardized series is
        # never used, so the spectrum's history is detrend -> regrid -> standardize.
        cells = ["lr04_detrended = lr04.detrend(method='emd')",
                 "lr04_standardized = lr04_detrended.standardize()",
                 "lr04_regridded = lr04_detrended.interp()",
                 "lr04_restandardized = lr04_regridded.standardize()",
                 "lr04_mtm_psd = lr04_restandardized.spectral(method='mtm')"]
        code = "lr04_mtm_psd_sig = lr04_mtm_psd.signif_test(method='ar1sim', number=1000)"
        self.assertEqual(self.status(cells, code).status, "ok")

    def test_out_of_order_across_cells_is_flagged(self):
        cells = ["lr04_std = lr04.standardize()"]
        finding = self.status(cells, "lr04_even = lr04_std.interp()")
        self.assertEqual(finding.status, "violated")
        self.assertIn("standardize -> regrid", finding.detail)

    def test_out_of_order_in_one_chain_is_flagged(self):
        finding = self.status([], "psd = lr04.standardize().interp().spectral(method='mtm')")
        self.assertEqual(finding.status, "violated")

    def test_two_series_are_judged_separately(self):
        cells = ["a = lr04.detrend().standardize()",
                 "had = pyleo.utils.load_dataset('HadCRUT5')"]
        code = "b = had.interp().standardize()\npsd = b.spectral(method='mtm')"
        self.assertEqual(self.status(cells, code).status, "ok")

    def test_a_plain_alias_keeps_its_history(self):
        cells = ["a = lr04.standardize()", "b = a"]
        self.assertEqual(self.status(cells, "c = b.interp()").status, "violated")


class GateTests(unittest.TestCase):
    def test_clean_code_needs_no_repair(self):
        findings = v.run_checks(GOOD.format(kwargs=""),
                                {"objective": "peak_detection", "expects_plot": True})
        self.assertFalse(v.gate(findings)["repair"])

    def test_every_severity_is_repaired(self):
        findings = [
            v.Finding("a", "prohibited", "violated"),
            v.Finding("b", "discouraged", "violated"),
            v.Finding("c", "advisory", "violated"),
            v.Finding("d", "prohibited", "ok"),
        ]
        result = v.gate(findings)
        self.assertTrue(result["repair"])
        self.assertEqual([f.rule for f in result["violations"]], ["a", "b", "c"])

    def test_user_override_is_not_repaired(self):
        findings = v.run_checks(GOOD.format(kwargs="in_loglog=False"),
                                {"objective": "peak_detection", "expects_plot": True})
        result = v.gate(findings, user_overrides={"plot_in_loglog"})
        self.assertFalse(result["repair"])
        self.assertEqual([f.rule for f in result["overridden"]], ["plot_in_loglog"])


if __name__ == "__main__":
    unittest.main()

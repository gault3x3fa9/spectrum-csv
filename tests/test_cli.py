"""Tests for spectrum_csv.cli."""

import importlib
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from spectrum_csv import cli
from spectrum_csv.plot import SpectrumPlotUnavailable

PEAK_CENTER = 2402500000


def make_hackrf_csv(directory, rows=10):
    """Synthetic hackrf CSV: 10 rows, 8 bins, a -40 dB peak in bins 1-3."""
    lines = []
    for _ in range(rows):
        powers = ["-80.0"] * 8
        powers[1] = powers[2] = powers[3] = "-40.0"
        lines.append("2400000000,2408000000," + ",".join(powers))
    path = Path(directory) / "sweep.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def make_rtl_csv(directory):
    line = (
        "2400000000,2406000000,1000000,6,2026-01-01 10:00:00,"
        "2026-01-01 10:00:10,-80.0,-40.0,-40.0,-40.0,-80.0,-80.0"
    )
    path = Path(directory) / "power.csv"
    path.write_text((line + "\n") * 5, encoding="utf-8")
    return path


def run_cli(argv):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class InfoCommandTests(unittest.TestCase):
    def test_info_hackrf_sweep_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_hackrf_csv(tmp)
            code, out, err = run_cli(["info", str(path)])
            self.assertEqual(code, 0)
            self.assertIn("hackrf_sweep", out)
            self.assertIn("rows: 10", out)

    def test_info_rtl_power_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_rtl_csv(tmp)
            code, out, err = run_cli(["info", str(path)])
            self.assertEqual(code, 0)
            self.assertIn("rtl_power", out)
            self.assertIn("rows: 5", out)

    def test_info_missing_file_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.csv"
            code, out, err = run_cli(["info", str(path)])
            self.assertEqual(code, 1)
            self.assertNotEqual(err, "")


class PeaksCommandTests(unittest.TestCase):
    def test_peaks_table_contains_peak_frequency(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_hackrf_csv(tmp)
            code, out, err = run_cli(["peaks", str(path)])
            self.assertEqual(code, 0)
            self.assertIn(str(PEAK_CENTER), out)

    def test_peaks_above_high_threshold_reports_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_hackrf_csv(tmp)
            code, out, err = run_cli(["peaks", str(path), "--threshold", "500"])
            self.assertEqual(code, 0)
            self.assertIn("no peaks", out)


class WaterfallCommandTests(unittest.TestCase):
    def test_waterfall_writes_png(self):
        try:
            importlib.import_module("matplotlib")
        except ImportError:
            self.skipTest("matplotlib not installed")
        with tempfile.TemporaryDirectory() as tmp:
            path = make_hackrf_csv(tmp)
            out_path = Path(tmp) / "waterfall.png"
            code, out, err = run_cli(["waterfall", str(path), "-o", str(out_path)])
            self.assertEqual(code, 0, msg=err)
            self.assertTrue(out_path.is_file())
            self.assertGreater(out_path.stat().st_size, 0)

    def test_waterfall_exits_2_with_pip_hint_without_matplotlib(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_hackrf_csv(tmp)
            out_path = Path(tmp) / "waterfall.png"
            with mock.patch(
                "spectrum_csv.cli.render_png",
                side_effect=SpectrumPlotUnavailable("pip install matplotlib"),
            ):
                code, out, err = run_cli(
                    ["waterfall", str(path), "-o", str(out_path)]
                )
            self.assertEqual(code, 2)
            self.assertIn("pip install matplotlib", err)


if __name__ == "__main__":
    unittest.main()

"""Tests for spectrum_csv.formats.detect_format."""

import tempfile
import unittest
from pathlib import Path

from spectrum_csv.formats import detect_format

HACKRF_LINE = "2400000000,2408000000,-50.5,-60.0,-55.0,-65.0,-70.0,-75.0,-80.0,-85.0"
HACKRF_TIME_LINE = "10:00:00.123," + HACKRF_LINE
HACKRF_INT_DB_LINE = "2400000000,2408000000,-50,-60,-70,-80,-90,-100"
RTL_LINE = (
    "2400000000,2406000000,1000000,6,2026-01-01 10:00:00,"
    "2026-01-01 10:00:10,-50.5,-60.0,-55.0,-65.0,-70.0,-75.0"
)


class DetectFormatLineTests(unittest.TestCase):
    def test_hackrf_sweep_without_time(self):
        self.assertEqual(detect_format(HACKRF_LINE), "hackrf_sweep")

    def test_hackrf_sweep_with_time(self):
        self.assertEqual(detect_format(HACKRF_TIME_LINE), "hackrf_sweep")

    def test_hackrf_sweep_with_integer_db_is_not_rtl_power(self):
        # All-integer dB fields must not trip the rtl_power rule: field 5
        # of a hackrf row never contains ':'.
        self.assertEqual(detect_format(HACKRF_INT_DB_LINE), "hackrf_sweep")

    def test_rtl_power(self):
        self.assertEqual(detect_format(RTL_LINE), "rtl_power")

    def test_first_non_empty_line_is_classified(self):
        self.assertEqual(
            detect_format("\n\n" + HACKRF_TIME_LINE + "\n" + RTL_LINE),
            "hackrf_sweep",
        )

    def test_garbage_raises_value_error(self):
        for bad in ("hello,world,foo", "a,b,c,d,e,f", "   ",
                    "not,a,number,here,ok,then"):
            with self.assertRaises(ValueError) as ctx:
                detect_format(bad)
            self.assertTrue(
                str(ctx.exception).startswith("unknown spectrum CSV format: "),
                msg=str(ctx.exception),
            )


class DetectFormatPathTests(unittest.TestCase):
    def test_detects_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sweep.csv"
            path.write_text("\n\n" + HACKRF_TIME_LINE + "\n", encoding="utf-8")
            self.assertEqual(detect_format(path), "hackrf_sweep")
            self.assertEqual(detect_format(str(path)), "hackrf_sweep")

    def test_garbage_file_raises_value_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "garbage.csv"
            path.write_text("hello,world\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                detect_format(path)

    def test_missing_file_raises_os_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(OSError):
                detect_format(Path(tmp) / "missing.csv")


if __name__ == "__main__":
    unittest.main()

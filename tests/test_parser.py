"""Tests for spectrum_csv.parser."""

import tempfile
import unittest
from pathlib import Path

from spectrum_csv.parser import SweepRow, parse, parse_hackrf, parse_rtl_power

LOW = 2400000000
HIGH = 2408000000
POWERS = [-50.5, -60.25, -70.0, -80.125, -90.0, -85.5, -75.75, -65.0]
EXPECTED_CENTERS = [
    2400500000, 2401500000, 2402500000, 2403500000,
    2404500000, 2405500000, 2406500000, 2407500000,
]
RTL_LINE = (
    "2400000000,2406000000,1000000,6,2026-01-01 10:00:00,"
    "2026-01-01 10:00:10,-50.5,,-60.0,0,-55.25,-70.0"
)


def hackrf_lines(rows=10, with_time=False):
    """Synthetic hackrf_sweep -w lines: 8 bins of 1 MHz over 2400-2408 MHz."""
    lines = []
    for index in range(rows):
        body = f"{LOW},{HIGH}," + ",".join(str(power) for power in POWERS)
        if with_time:
            body = f"10:00:{index:02d}.000," + body
        lines.append(body)
    return lines


def write_csv(directory, name, lines):
    path = Path(directory) / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class ParseHackrfSweepTests(unittest.TestCase):
    def test_row_count_centers_and_powers(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = parse_hackrf(write_csv(tmp, "sweep.csv", hackrf_lines()))
            self.assertEqual(len(rows), 10)
            row = rows[0]
            self.assertIsInstance(row, SweepRow)
            self.assertEqual(row.low_hz, LOW)
            self.assertEqual(row.high_hz, HIGH)
            self.assertEqual([center for center, _ in row.bins],
                             EXPECTED_CENTERS)
            self.assertEqual([power for _, power in row.bins], POWERS)

    def test_leading_time_fields_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = parse_hackrf(write_csv(tmp, "plain.csv", hackrf_lines()))
            timed = parse_hackrf(
                write_csv(tmp, "timed.csv", hackrf_lines(with_time=True))
            )
            self.assertEqual(plain, timed)

    def test_blank_lines_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = hackrf_lines(rows=3)
            lines.insert(1, "")
            lines.append("")
            rows = parse_hackrf(write_csv(tmp, "blank.csv", lines))
            self.assertEqual(len(rows), 3)

    def test_empty_power_field_raises_with_line_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = hackrf_lines(rows=2)
            lines.insert(2, f"{LOW},{HIGH},")
            with self.assertRaises(ValueError) as ctx:
                parse_hackrf(write_csv(tmp, "bad.csv", lines))
            self.assertIn("line 3", str(ctx.exception))

    def test_non_integer_frequency_raises_with_line_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = hackrf_lines(rows=2)
            lines.insert(2, "2400000000,2408000000.5,-50.0")
            with self.assertRaises(ValueError) as ctx:
                parse_hackrf(write_csv(tmp, "bad.csv", lines))
            self.assertIn("line 3", str(ctx.exception))


class ParseRtlPowerTests(unittest.TestCase):
    def test_centers_and_cells(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = parse_rtl_power(write_csv(tmp, "power.csv", [RTL_LINE] * 4))
            self.assertEqual(len(rows), 4)
            row = rows[0]
            self.assertEqual(row.low_hz, 2400000000)
            self.assertEqual(row.high_hz, 2406000000)
            self.assertEqual(
                [center for center, _ in row.bins],
                [2400000000 + index * 1000000 for index in range(6)],
            )
            self.assertEqual(
                [power for _, power in row.bins],
                [-50.5, None, -60.0, None, -55.25, -70.0],
            )

    def test_non_integer_leading_field_raises_with_line_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = (
                "2400000000,2406000000,step,6,2026-01-01 10:00:00,"
                "2026-01-01 10:00:10,-50.5"
            )
            path = write_csv(tmp, "bad.csv", [RTL_LINE, RTL_LINE, bad])
            with self.assertRaises(ValueError) as ctx:
                parse_rtl_power(path)
            self.assertIn("line 3", str(ctx.exception))

    def test_missing_cells_raise_with_line_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = (
                "2400000000,2406000000,1000000,6,2026-01-01 10:00:00,"
                "2026-01-01 10:00:10,-50.5,-60.0,-55.0"
            )
            with self.assertRaises(ValueError) as ctx:
                parse_rtl_power(write_csv(tmp, "bad.csv", [bad]))
            self.assertIn("line 1", str(ctx.exception))


class ParseAutoDetectTests(unittest.TestCase):
    def test_parse_hackrf_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_csv(tmp, "sweep.csv", hackrf_lines())
            self.assertEqual(parse(path), parse_hackrf(path))

    def test_parse_rtl_power_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_csv(tmp, "power.csv", [RTL_LINE] * 3)
            self.assertEqual(parse(path), parse_rtl_power(path))

    def test_parse_unknown_format_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_csv(tmp, "garbage.csv", ["hello,world"])
            with self.assertRaises(ValueError):
                parse(path)


if __name__ == "__main__":
    unittest.main()

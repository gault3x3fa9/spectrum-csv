"""Tests for spectrum_csv.stats."""

import unittest

from spectrum_csv import (
    SweepRow,
    band_summary,
    find_peaks,
    merged_bins,
    noise_floor,
)

LOW = 2400000000
BIN_WIDTH = 1000000
FIRST_CENTER = 2400500000  # low + (0 + 0.5) * bin width


def make_row(powers):
    """Build a SweepRow shaped like a hackrf row: 1 MHz bins from LOW."""
    centers = [FIRST_CENTER + index * BIN_WIDTH for index in range(len(powers))]
    high = LOW + len(powers) * BIN_WIDTH
    return SweepRow(LOW, high, list(zip(centers, powers)))


class MergedBinsTests(unittest.TestCase):
    def test_none_bins_are_dropped(self):
        row = make_row([-80.0, None, -70.0, -90.0])
        self.assertEqual(
            merged_bins([row]),
            [
                (FIRST_CENTER, -80.0),
                (FIRST_CENTER + 2 * BIN_WIDTH, -70.0),
                (FIRST_CENTER + 3 * BIN_WIDTH, -90.0),
            ],
        )

    def test_rows_are_flattened_in_order(self):
        rows = [make_row([-80.0, -81.0]), make_row([-82.0])]
        self.assertEqual(
            merged_bins(rows),
            [
                (FIRST_CENTER, -80.0),
                (FIRST_CENTER + BIN_WIDTH, -81.0),
                (FIRST_CENTER, -82.0),
            ],
        )


class NoiseFloorTests(unittest.TestCase):
    def test_median(self):
        self.assertEqual(noise_floor([-80.0, -80.0, -70.0]), -80.0)

    def test_floor_ignores_empty_bins(self):
        row = make_row([-80.0, None, -70.0, -90.0])
        powers = [power for _, power in merged_bins([row])]
        self.assertEqual(len(powers), 3)
        self.assertAlmostEqual(noise_floor(powers), -80.0)


class FindPeaksTests(unittest.TestCase):
    def test_single_peak_of_three_adjacent_bins(self):
        row = make_row([-80.0, -40.0, -40.0, -40.0,
                        -80.0, -80.0, -80.0, -80.0])
        rows = [row]
        floor = noise_floor([power for _, power in merged_bins(rows)])
        self.assertAlmostEqual(floor, -80.0)
        peaks = find_peaks(rows)
        self.assertEqual(len(peaks), 1)
        peak = peaks[0]
        self.assertAlmostEqual(peak.max_db, -40.0)
        self.assertLessEqual(abs(peak.center_hz - 2402500000), BIN_WIDTH)
        self.assertEqual(peak.center_hz, 2402500000)
        self.assertEqual(peak.span_hz, 3 * BIN_WIDTH)
        self.assertEqual(peak.row_index, 0)

    def test_center_is_power_weighted(self):
        # The -35 dB bin is hottest; with a -40 dB bin on one side and a
        # -45 dB bin on the other, the weighted center must sit between
        # the hot bin and the stronger neighbor.
        row = make_row([-80.0, -45.0, -35.0, -40.0,
                        -80.0, -80.0, -80.0, -80.0])
        peaks = find_peaks([row])
        self.assertEqual(len(peaks), 1)
        self.assertGreater(peaks[0].center_hz, 2402500000)
        self.assertLess(peaks[0].center_hz, 2403500000)
        self.assertAlmostEqual(peaks[0].max_db, -35.0)

    def test_two_separated_peaks(self):
        row = make_row([-80.0, -40.0, -40.0, -80.0,
                        -80.0, -80.0, -35.0, -35.0])
        peaks = find_peaks([row])
        self.assertEqual(len(peaks), 2)
        self.assertEqual(peaks[0].center_hz, 2402000000)
        self.assertAlmostEqual(peaks[0].max_db, -40.0)
        self.assertEqual(peaks[1].center_hz, 2407000000)
        self.assertAlmostEqual(peaks[1].max_db, -35.0)

    def test_threshold_controls_detection(self):
        row = make_row([-80.0, -60.0, -60.0, -60.0,
                        -80.0, -80.0, -80.0, -80.0])
        self.assertEqual(len(find_peaks([row])), 1)
        self.assertEqual(find_peaks([row], threshold_db=30.0), [])

    def test_dedupe_across_duplicate_rows_keeps_strongest(self):
        weak = make_row([-80.0, -40.0, -40.0, -40.0,
                         -80.0, -80.0, -80.0, -80.0])
        strong = make_row([-80.0, -30.0, -30.0, -30.0,
                           -80.0, -80.0, -80.0, -80.0])
        peaks = find_peaks([weak, strong])
        self.assertEqual(len(peaks), 1)
        self.assertAlmostEqual(peaks[0].max_db, -30.0)
        self.assertEqual(peaks[0].row_index, 1)

    def test_no_valid_bins_means_no_peaks(self):
        self.assertEqual(find_peaks([make_row([None, None])]), [])
        self.assertEqual(find_peaks([]), [])


class BandSummaryTests(unittest.TestCase):
    def test_summary_over_valid_bins(self):
        row = make_row([-80.0, -40.0, None, -90.0,
                        -80.0, -80.0, -80.0, -80.0])
        self.assertEqual(
            band_summary([row]),
            (FIRST_CENTER, FIRST_CENTER + 7 * BIN_WIDTH, -90.0, -40.0, 7),
        )

    def test_no_valid_bins_raises(self):
        self.assertRaises(ValueError, band_summary, [make_row([None])])


if __name__ == "__main__":
    unittest.main()

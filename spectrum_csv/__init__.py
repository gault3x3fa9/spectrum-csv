"""spectrum-csv: parse and analyze hackrf_sweep and rtl_power spectrum CSVs.

A stdlib-only library for the two CSV formats every SDR workflow emits,
plus a thin command line interface (``spectrum-csv``).

Quick start::

    from spectrum_csv import band_summary, find_peaks, parse

    rows = parse("sweep.csv")            # auto-detects the format
    print(band_summary(rows))
    for peak in find_peaks(rows):
        print(peak.center_hz, peak.max_db)
"""

from spectrum_csv.formats import detect_format
from spectrum_csv.parser import SweepRow, parse, parse_hackrf, parse_rtl_power
from spectrum_csv.plot import SpectrumPlotUnavailable, render_png
from spectrum_csv.stats import Peak, band_summary, find_peaks, merged_bins, noise_floor

__version__ = "0.1.0"

__all__ = [
    "Peak",
    "SweepRow",
    "SpectrumPlotUnavailable",
    "band_summary",
    "detect_format",
    "find_peaks",
    "merged_bins",
    "noise_floor",
    "parse",
    "parse_hackrf",
    "parse_rtl_power",
    "render_png",
]

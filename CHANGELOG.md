# Changelog

## 0.1.0 - 2026-12-31

Initial release.

- Format auto-detection: `detect_format` classifies a file (or first line)
  as `hackrf_sweep` or `rtl_power` from the leading-fields shape.
- Parsers: `parse`, `parse_hackrf`, `parse_rtl_power` returning `SweepRow`
  objects. Blank lines are skipped, malformed rows raise `ValueError`
  with the line number, and rtl_power empty/`0` cells parse as `None`.
- Analysis: `merged_bins`, `noise_floor` (median), `find_peaks`
  (threshold, adjacent-bin clustering, cross-row dedupe) and
  `band_summary`.
- Optional matplotlib waterfall: `render_png` and the
  `spectrum-csv waterfall` CLI command; matplotlib is imported lazily.
- CLI: `info`, `peaks` and `waterfall` subcommands.

# spectrum-csv

Parse and analyze the two CSV formats every SDR workflow ends up emitting:
`hackrf_sweep -w` and `rtl_power`. One small stdlib-only library (plus a
thin CLI) instead of the copy-pasted ad-hoc scripts that otherwise accrete
around every capture session.

- **Zero required dependencies** — parsing and analysis use only the
  Python standard library.
- **Both wire formats**, auto-detected, including the optional leading
  timestamp of `hackrf_sweep` and the empty/`0` "no data" cells of
  `rtl_power`.
- **Analysis built in**: noise floor, peak detection with clustering and
  dedupe, band summary.
- **Optional waterfall plot** via matplotlib (imported lazily; everything
  else works without it).

## Supported formats

### hackrf_sweep (`hackrf_sweep -w`)

Each row is one sweep over a frequency span, with an optional leading
timestamp:

```
[HH:MM:SS.mmm,]low_hz,high_hz,db,db,db,...
```

| Field | Type | Meaning |
| --- | --- | --- |
| `HH:MM:SS.mmm` (optional) | time | Leading time field, present unless timestamp output is disabled (e.g. with `-1`). Recognized by its `:`. |
| `low_hz` | int | Lower edge of the swept span, Hz |
| `high_hz` | int | Upper edge of the swept span, Hz |
| remaining fields | float | One power value in dB per FFT bin |

With `N` power bins the bin width is `(high_hz - low_hz) / N` and bin `i`
is centered at `low_hz + (i + 0.5) * bin_width` (rounded to integer Hz).

Example row without a timestamp (1 MHz bins):

```
2400000000,2408000000,-50.5,-60.0,-55.0,-65.0,-70.0,-75.0,-80.0,-85.0
```

Example row with a leading timestamp:

```
10:00:00.123,2400000000,2408000000,-50.5,-60.0,-55.0,-65.0,-70.0,-75.0,-80.0,-85.0
```

### rtl_power

Each row is one integration over a frequency span:

```
freq_low,freq_high,step,count,time_start,time_stop,db,db,...
```

| Field | Type | Meaning |
| --- | --- | --- |
| `freq_low` | int | Lower frequency, Hz |
| `freq_high` | int | Upper frequency, Hz |
| `step` | int | Bin spacing, Hz |
| `count` | int | Number of power cells that follow |
| `time_start` | `YYYY-MM-DD HH:MM:SS` | Integration start |
| `time_stop` | `YYYY-MM-DD HH:MM:SS` | Integration stop |
| `count` cells | float, empty, or `0` | Power in dB. An empty cell or `0` means "no data" (rtl_power emits `0` for bins it could not fix up) and parses as `None`. |

Bin `i` is centered at `freq_low + i * step`.

Example row (the empty cell and the `0` cell both parse as `None`):

```
2400000000,2406000000,1000000,6,2026-01-01 10:00:00,2026-01-01 10:00:10,-50.5,,-60.0,0,-55.25,-70.0
```

## Capturing data

Real capture commands producing exactly these formats:

```console
$ hackrf_sweep -f 2400:2500 -w 1000000 -1 > sweep.csv
$ rtl_power -f 2400M:2500M:1M -i 10 -1 > power.csv
```

## Library usage

```python
from spectrum_csv import band_summary, find_peaks, parse

rows = parse("sweep.csv")          # auto-detects hackrf_sweep vs rtl_power
print(band_summary(rows))          # (freq_min, freq_max, db_min, db_max, valid_bins)

for peak in find_peaks(rows, threshold_db=10.0):
    print(peak.center_hz, peak.max_db, peak.span_hz, peak.row_index)
```

`parse_hackrf(path)` and `parse_rtl_power(path)` parse a known format
directly, and `detect_format(path_or_first_line)` exposes the
auto-detection. Rows are `SweepRow(low_hz, high_hz, bins)` where `bins`
is a list of `(center_hz, power_db)` tuples and `power_db` is `None` for
empty/`0` rtl_power cells. Peaks are `Peak(center_hz, max_db, span_hz,
row_index)` with a power-weighted center. `render_png(rows, out_path,
peaks=None, title=None)` draws the waterfall (requires matplotlib).

## CLI

```console
$ spectrum-csv info sweep.csv
$ spectrum-csv peaks sweep.csv --threshold 12
$ spectrum-csv waterfall sweep.csv -o sweep.png
```

`info` prints the detected format, band summary and row count. `peaks`
prints a table of detected peaks. `waterfall` renders a PNG waterfall
(frequency vs row index) with peaks annotated in red; it requires
matplotlib and exits with status 2 and a `pip install matplotlib` hint if
matplotlib is missing. Without installing the package the CLI is also
runnable as `python -m spectrum_csv.cli`.

## Status

Parser and analysis are validated against synthetic CSVs matching the
documented formats, and auto-detection is covered by tests. NOT yet run
against live captures — malformed lines raise `ValueError` with the line
number. Plotting needs matplotlib (optional); everything else is
stdlib-only.

## Development

```console
$ python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).

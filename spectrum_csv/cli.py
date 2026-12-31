"""Command line interface: spectrum-csv info|peaks|waterfall FILE."""

import argparse
import sys
from pathlib import Path

from spectrum_csv.formats import detect_format
from spectrum_csv.parser import parse
from spectrum_csv.plot import SpectrumPlotUnavailable, render_png
from spectrum_csv.stats import band_summary, find_peaks

__all__ = ["main"]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spectrum-csv",
        description="Parse and analyze hackrf_sweep and rtl_power spectrum CSVs.",
    )
    subcommands = parser.add_subparsers(
        dest="command", required=True, metavar="COMMAND"
    )

    info = subcommands.add_parser(
        "info", help="show the detected format, band summary and row count"
    )
    info.add_argument("file", help="spectrum CSV file")

    peaks = subcommands.add_parser("peaks", help="list detected peaks")
    peaks.add_argument("file", help="spectrum CSV file")
    peaks.add_argument(
        "--threshold",
        type=float,
        default=10.0,
        help="dB above the noise floor that counts as a peak (default: 10)",
    )

    waterfall = subcommands.add_parser(
        "waterfall", help="render a waterfall PNG (requires matplotlib)"
    )
    waterfall.add_argument("file", help="spectrum CSV file")
    waterfall.add_argument(
        "-o",
        "--output",
        default=None,
        help="output PNG path (default: FILE with a .png suffix)",
    )
    waterfall.add_argument(
        "--threshold",
        type=float,
        default=10.0,
        help="dB above the noise floor for annotated peaks (default: 10)",
    )
    return parser


def _cmd_info(args: argparse.Namespace) -> int:
    fmt = detect_format(Path(args.file))
    rows = parse(args.file)
    freq_min, freq_max, db_min, db_max, valid_bins = band_summary(rows)
    print(f"format: {fmt}")
    print(f"rows: {len(rows)}")
    print(f"band: {freq_min / 1e6:.4f} - {freq_max / 1e6:.4f} MHz")
    print(f"power: {db_min:.1f} to {db_max:.1f} dB")
    print(f"valid bins: {valid_bins}")
    return 0


def _cmd_peaks(args: argparse.Namespace) -> int:
    rows = parse(args.file)
    peaks = find_peaks(rows, threshold_db=args.threshold)
    if not peaks:
        print("no peaks above threshold")
        return 0
    print(f"{'center_hz':>12} {'max_db':>8} {'span_hz':>10} {'row':>4}")
    for peak in peaks:
        print(
            f"{peak.center_hz:>12} {peak.max_db:>8.1f} "
            f"{peak.span_hz:>10} {peak.row_index:>4}"
        )
    return 0


def _cmd_waterfall(args: argparse.Namespace) -> int:
    rows = parse(args.file)
    peaks = find_peaks(rows, threshold_db=args.threshold)
    out_path = args.output or str(Path(args.file).with_suffix(".png"))
    try:
        render_png(rows, out_path, peaks=peaks,
                   title=f"{args.file} ({len(rows)} rows)")
    except SpectrumPlotUnavailable:
        print(
            "spectrum-csv: cannot render waterfall: pip install matplotlib",
            file=sys.stderr,
        )
        return 2
    print(f"wrote {out_path} ({len(peaks)} peaks annotated)")
    return 0


_COMMANDS = {
    "info": _cmd_info,
    "peaks": _cmd_peaks,
    "waterfall": _cmd_waterfall,
}


def main(argv: "list[str] | None" = None) -> int:
    """Run the CLI and return the process exit code."""
    args = _build_parser().parse_args(argv)
    try:
        return _COMMANDS[args.command](args)
    except (OSError, ValueError) as exc:
        print(f"spectrum-csv: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

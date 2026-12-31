"""Row parsers for hackrf_sweep -w and rtl_power CSV output.

Both parsers share the :class:`SweepRow` result type: a frequency span
plus one ``(center_hz, power_db)`` tuple per bin, where ``power_db`` is
``None`` for bins without a measurement (empty or ``0`` cells in
rtl_power output). Blank lines are skipped; malformed rows raise
:class:`ValueError` with the 1-based line number.
"""

import math
from pathlib import Path

from spectrum_csv.formats import HACKRF_SWEEP, RTL_POWER, detect_format

__all__ = ["SweepRow", "parse", "parse_hackrf", "parse_rtl_power"]


class SweepRow:
    """One parsed sweep row.

    Attributes:
        low_hz: lower edge of the row's frequency span (int, Hz).
        high_hz: upper edge of the row's frequency span (int, Hz).
        bins: list of ``(center_hz, power_db)`` tuples; ``power_db`` is
            ``None`` for bins with no measurement.
    """

    __slots__ = ("low_hz", "high_hz", "bins")

    def __init__(self, low_hz: int, high_hz: int,
                 bins: "list[tuple[int, float | None]]") -> None:
        self.low_hz = low_hz
        self.high_hz = high_hz
        self.bins = bins

    def __repr__(self) -> str:
        return (
            f"SweepRow(low_hz={self.low_hz}, high_hz={self.high_hz}, "
            f"bins={len(self.bins)})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SweepRow):
            return NotImplemented
        return (
            self.low_hz == other.low_hz
            and self.high_hz == other.high_hz
            and self.bins == other.bins
        )


def parse_hackrf(path: "str | Path") -> list:
    """Parse a hackrf_sweep -w CSV file into a list of SweepRow.

    Each row is ``[HH:MM:SS.mmm,]low_hz,high_hz,db,db,...``: an optional
    leading time field (any field containing ``:``) is skipped, then the
    span edges are read as integers, then every remaining field is one
    power value in dB. With ``N`` power bins the bin width is
    ``(high_hz - low_hz) / N`` and bin ``i`` is centered at
    ``low_hz + (i + 0.5) * bin_width`` (rounded to integer Hz).

    Args:
        path: CSV file to read; blank lines are skipped.

    Returns:
        List of :class:`SweepRow`, one per data line.

    Raises:
        ValueError: on a malformed row; the message contains the line
            number.
    """
    rows = []
    with Path(path).open("r", encoding="utf-8-sig") as handle:
        for lineno, raw in enumerate(handle, start=1):
            line = raw.strip()
            if not line:
                continue
            rows.append(_hackrf_row(line, lineno))
    return rows


def parse_rtl_power(path: "str | Path") -> list:
    """Parse a rtl_power CSV file into a list of SweepRow.

    Each row is ``freq_low,freq_high,step,count,time_start,time_stop``
    followed by ``count`` power cells. Cells that are empty or ``0``
    mean "no data" (rtl_power emits 0 for bins it could not fix up) and
    parse as ``None``. Bin ``i`` is centered at ``freq_low + i * step``.

    Args:
        path: CSV file to read; blank lines are skipped.

    Returns:
        List of :class:`SweepRow`, one per data line.

    Raises:
        ValueError: on a malformed row; the message contains the line
            number.
    """
    rows = []
    with Path(path).open("r", encoding="utf-8-sig") as handle:
        for lineno, raw in enumerate(handle, start=1):
            line = raw.strip()
            if not line:
                continue
            rows.append(_rtl_power_row(line, lineno))
    return rows


def parse(path: "str | Path") -> list:
    """Parse a spectrum CSV, auto-detecting the format.

    Equivalent to :func:`parse_hackrf` or :func:`parse_rtl_power`
    depending on what :func:`spectrum_csv.formats.detect_format` reports
    for the file.

    Raises:
        ValueError: if the format cannot be detected or a row is
            malformed.
    """
    fmt = detect_format(Path(path))
    if fmt == HACKRF_SWEEP:
        return parse_hackrf(path)
    return parse_rtl_power(path)


def _hackrf_row(line: str, lineno: int) -> SweepRow:
    """Parse one hackrf_sweep line (already stripped) into a SweepRow."""
    fields = [field.strip() for field in line.split(",")]
    start = 1 if fields and ":" in fields[0] else 0
    if len(fields) < start + 3:
        raise ValueError(
            f"malformed hackrf_sweep row at line {lineno}: expected "
            "[time,] low_hz, high_hz and at least one power bin"
        )
    try:
        low_hz = int(fields[start])
        high_hz = int(fields[start + 1])
    except ValueError as exc:
        raise ValueError(
            f"malformed hackrf_sweep row at line {lineno}: frequency "
            "fields must be integers"
        ) from exc
    if high_hz <= low_hz:
        raise ValueError(
            f"malformed hackrf_sweep row at line {lineno}: high_hz must "
            "be greater than low_hz"
        )
    powers = [_parse_power(field, "hackrf_sweep", lineno)
              for field in fields[start + 2:]]
    bin_width = (high_hz - low_hz) / len(powers)
    bins = [
        (int(round(low_hz + (i + 0.5) * bin_width)), power)
        for i, power in enumerate(powers)
    ]
    return SweepRow(low_hz, high_hz, bins)


def _rtl_power_row(line: str, lineno: int) -> SweepRow:
    """Parse one rtl_power line (already stripped) into a SweepRow."""
    fields = [field.strip() for field in line.split(",")]
    if len(fields) < 6:
        raise ValueError(
            f"malformed rtl_power row at line {lineno}: expected six "
            "leading fields"
        )
    try:
        low_hz = int(fields[0])
        high_hz = int(fields[1])
        step_hz = int(fields[2])
        count = int(fields[3])
    except ValueError as exc:
        raise ValueError(
            f"malformed rtl_power row at line {lineno}: the four "
            "frequency fields must be integers"
        ) from exc
    if high_hz <= low_hz:
        raise ValueError(
            f"malformed rtl_power row at line {lineno}: freq_high must "
            "be greater than freq_low"
        )
    if count < 0:
        raise ValueError(
            f"malformed rtl_power row at line {lineno}: negative bin count"
        )
    if count and step_hz <= 0:
        raise ValueError(
            f"malformed rtl_power row at line {lineno}: step must be "
            "positive"
        )
    cells = fields[6:6 + count]
    if len(cells) < count:
        found = max(len(fields) - 6, 0)
        raise ValueError(
            f"malformed rtl_power row at line {lineno}: count announces "
            f"{count} power cells but only {found} follow"
        )
    powers = []
    for cell in cells:
        if cell == "" or cell == "0":
            # No data: rtl_power marks unfixed bins as 0.
            powers.append(None)
            continue
        powers.append(_parse_power(cell, "rtl_power", lineno))
    bins = [(low_hz + i * step_hz, power) for i, power in enumerate(powers)]
    return SweepRow(low_hz, high_hz, bins)


def _parse_power(text: str, fmt: str, lineno: int) -> float:
    """Parse one power cell, or raise ValueError with the line number."""
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError(
            f"malformed {fmt} row at line {lineno}: invalid power value "
            f"{text!r}"
        ) from exc
    if not math.isfinite(value):
        raise ValueError(
            f"malformed {fmt} row at line {lineno}: non-finite power "
            f"value {text!r}"
        )
    return value

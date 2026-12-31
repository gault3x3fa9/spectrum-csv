"""Format detection for spectrum CSV files.

Two wire formats are supported:

* ``hackrf_sweep -w`` rows:
  ``[HH:MM:SS.mmm,]low_hz,high_hz,db,db,...``
  an optional leading time field (recognized by its ``:``), then two
  integer frequency edges, then one float power value per FFT bin.
* ``rtl_power`` rows:
  ``freq_low,freq_high,step,count,time_start,time_stop,db,db,...``

Disambiguation uses only the leading-fields shape: a row with six leading
fields whose field 0, 2 and 3 are integers and whose field 5 (time_stop)
contains ``:`` is rtl_power; anything shaped like (optional time) + two
integers + float power fields is hackrf_sweep. The ``:`` in field 5 is
what keeps all-integer hackrf rows from being misread as rtl_power.
"""

import math
import os
from pathlib import Path

HACKRF_SWEEP = "hackrf_sweep"
RTL_POWER = "rtl_power"

__all__ = ["HACKRF_SWEEP", "RTL_POWER", "detect_format"]


def detect_format(path_or_first_line: "str | Path") -> str:
    """Classify a spectrum CSV as 'hackrf_sweep' or 'rtl_power'.

    ``path_or_first_line`` is either a path to a CSV file (an
    ``os.PathLike``, or a ``str`` without commas or newlines) -- in which
    case the file's first non-empty line is classified -- or the first
    line itself (any other ``str``; for multi-line text the first
    non-empty line is used).

    Returns:
        'hackrf_sweep' or 'rtl_power'.

    Raises:
        ValueError: if the line matches neither format (the message
            starts with 'unknown spectrum CSV format:').
        OSError: if a path is given and the file cannot be read.
    """
    if isinstance(path_or_first_line, os.PathLike):
        line = _first_line(Path(path_or_first_line))
    elif isinstance(path_or_first_line, str):
        text = path_or_first_line
        if "," in text or "\n" in text or not text.strip():
            line = _first_line_of_text(text)
        else:
            line = _first_line(Path(text))
    else:
        raise TypeError(
            "expected a file path or a first line, got "
            f"{type(path_or_first_line).__name__}"
        )
    return _classify(line)


def _first_line(path: Path) -> "str | None":
    """Return the first non-empty (stripped) line of ``path``, or None."""
    with path.open("r", encoding="utf-8-sig") as handle:
        for raw in handle:
            stripped = raw.strip()
            if stripped:
                return stripped
    return None


def _first_line_of_text(text: str) -> "str | None":
    """Return the first non-empty (stripped) line of ``text``, or None."""
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped:
            return stripped
    return None


def _classify(line: "str | None") -> str:
    """Classify one CSV line, or raise ValueError."""
    if line is None:
        raise ValueError("unknown spectrum CSV format: no non-empty lines")
    fields = [field.strip() for field in line.split(",")]
    if _looks_like_rtl_power(fields):
        return RTL_POWER
    if _looks_like_hackrf_sweep(fields):
        return HACKRF_SWEEP
    raise ValueError(f"unknown spectrum CSV format: {line!r}")


def _looks_like_rtl_power(fields: list) -> bool:
    """True for six leading fields shaped like a rtl_power row."""
    if len(fields) < 6:
        return False
    try:
        int(fields[0])
        int(fields[2])
        int(fields[3])
    except ValueError:
        return False
    return ":" in fields[5]


def _looks_like_hackrf_sweep(fields: list) -> bool:
    """True for (optional time) + two ints + finite float power fields."""
    start = 1 if fields and ":" in fields[0] else 0
    if len(fields) < start + 3:
        return False
    try:
        int(fields[start])
        int(fields[start + 1])
    except ValueError:
        return False
    return all(_is_finite_float(field) for field in fields[start + 2:])


def _is_finite_float(text: str) -> bool:
    try:
        return math.isfinite(float(text))
    except ValueError:
        return False

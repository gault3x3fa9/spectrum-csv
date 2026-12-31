"""Statistics over parsed sweep rows.

Provides the noise floor (median of all valid bin powers), peak detection
with per-row clustering and cross-row dedupe, and a band summary.
"""

import statistics
from typing import Iterable

from spectrum_csv.parser import SweepRow

__all__ = ["Peak", "band_summary", "find_peaks", "merged_bins", "noise_floor"]


class Peak:
    """A spectral peak detected by :func:`find_peaks`.

    Attributes:
        center_hz: power-weighted center of the peak's hot bins, rounded
            to integer Hz.
        max_db: strongest power in the peak, dB.
        span_hz: frequency span from the first hot bin's lower edge to
            the last hot bin's upper edge, Hz.
        row_index: index of the row the peak was found in.
    """

    __slots__ = ("center_hz", "max_db", "span_hz", "row_index")

    def __init__(self, center_hz: int, max_db: float, span_hz: int,
                 row_index: int) -> None:
        self.center_hz = center_hz
        self.max_db = max_db
        self.span_hz = span_hz
        self.row_index = row_index

    def __repr__(self) -> str:
        return (
            f"Peak(center_hz={self.center_hz}, max_db={self.max_db}, "
            f"span_hz={self.span_hz}, row_index={self.row_index})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Peak):
            return NotImplemented
        return (
            self.center_hz == other.center_hz
            and self.max_db == other.max_db
            and self.span_hz == other.span_hz
            and self.row_index == other.row_index
        )


def merged_bins(rows: list) -> list:
    """All valid bins of all rows as ``(center_hz, power_db)`` tuples.

    Bins whose power is ``None`` are dropped. The order is row-major:
    row 0's bins in order, then row 1's, and so on.
    """
    return [
        (center_hz, power)
        for row in rows
        for center_hz, power in row.bins
        if power is not None
    ]


def noise_floor(powers: Iterable) -> float:
    """Return the noise floor as the median of ``powers``.

    The median is robust against peaks, which is why it serves as the
    floor. Raises ``statistics.StatisticsError`` (a ``ValueError``
    subclass) for empty input.
    """
    return float(statistics.median(powers))


def find_peaks(rows: list, threshold_db: float = 10.0) -> list:
    """Find peaks in ``rows`` above the noise floor.

    The floor is the median of all valid bin powers. A bin is hot when
    its power is greater than ``floor + threshold_db``. Consecutive hot
    bins in the same row whose centers are within 1.5 bin widths of each
    other are clustered into one :class:`Peak`. Peaks from different rows
    whose centers are within one bin width are deduplicated, keeping the
    strongest.

    Args:
        rows: parsed :class:`~spectrum_csv.parser.SweepRow` objects.
        threshold_db: dB above the floor that counts as hot.

    Returns:
        Peaks sorted by center frequency; empty when there are no valid
        bins or nothing exceeds the threshold.
    """
    valid_powers = [power for _, power in merged_bins(rows)]
    if not valid_powers:
        return []
    floor = noise_floor(valid_powers)
    hot_level = floor + threshold_db

    candidates = []  # (peak, bin width of the row it came from)
    for row_index, row in enumerate(rows):
        bin_width = _row_bin_width(row)
        cluster = []
        for center_hz, power in row.bins:
            hot = power is not None and power > hot_level
            if not hot:
                if cluster:
                    candidates.append(
                        (_peak(cluster, row_index, bin_width), bin_width)
                    )
                    cluster = []
                continue
            if (
                cluster
                and bin_width > 0
                and center_hz - cluster[-1][0] > 1.5 * bin_width
            ):
                candidates.append(
                    (_peak(cluster, row_index, bin_width), bin_width)
                )
                cluster = []
            cluster.append((center_hz, power))
        if cluster:
            candidates.append((_peak(cluster, row_index, bin_width), bin_width))

    # Dedupe across rows: strongest first, skip anything within one bin
    # width of an already-kept peak.
    candidates.sort(key=lambda item: item[0].max_db, reverse=True)
    kept = []
    for peak, bin_width in candidates:
        duplicate = any(
            abs(peak.center_hz - other.center_hz) <= max(bin_width, other_width)
            for other, other_width in kept
        )
        if not duplicate:
            kept.append((peak, bin_width))
    kept.sort(key=lambda item: item[0].center_hz)
    return [peak for peak, _ in kept]


def band_summary(rows: list) -> tuple:
    """Summarize the valid bins of ``rows``.

    Returns:
        ``(freq_min, freq_max, db_min, db_max, valid_bin_count)``
        computed over the merged valid bins.

    Raises:
        ValueError: if there is no valid bin at all.
    """
    bins = merged_bins(rows)
    if not bins:
        raise ValueError("no valid bins: rows are empty or all bins are None")
    freqs = [center for center, _ in bins]
    powers = [power for _, power in bins]
    return (min(freqs), max(freqs), min(powers), max(powers), len(bins))


def _row_bin_width(row: SweepRow) -> float:
    """Nominal bin width of a row: (high_hz - low_hz) / bin count."""
    count = len(row.bins)
    if count == 0:
        return 0.0
    width = (row.high_hz - row.low_hz) / count
    return width if width > 0 else 0.0


def _peak(cluster: list, row_index: int, bin_width: float) -> Peak:
    """Build one Peak from a run of adjacent hot (center, power) bins."""
    weights = [10.0 ** (power / 10.0) for _, power in cluster]  # linear power
    total = sum(weights)
    if total > 0.0:
        center = round(
            sum(center * weight for (center, _), weight in zip(cluster, weights))
            / total
        )
    else:  # only reachable if every weight underflows to zero
        center = sum(center for center, _ in cluster) / len(cluster)
    max_db = max(power for _, power in cluster)
    span_hz = int(round(cluster[-1][0] - cluster[0][0] + bin_width))
    return Peak(int(center), max_db, span_hz, row_index)

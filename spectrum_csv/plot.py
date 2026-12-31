"""Optional waterfall rendering (requires matplotlib).

matplotlib is imported lazily inside :func:`render_png`; everything else
in the package works without it.
"""

from pathlib import Path

from spectrum_csv.parser import SweepRow
from spectrum_csv.stats import Peak

__all__ = ["SpectrumPlotUnavailable", "render_png"]


class SpectrumPlotUnavailable(ImportError):
    """Raised by :func:`render_png` when matplotlib is not installed."""


def render_png(rows: list, out_path: "str | Path", peaks: "list | None" = None,
               title: "str | None" = None) -> Path:
    """Render the sweeps as a waterfall PNG.

    The x axis is frequency in MHz, the y axis is the row index, and the
    image intensity is the bin power in dB (bins with no measurement stay
    blank). Peak centers, when given, are marked with red dashed lines
    labeled with their frequency and power.

    Args:
        rows: parsed :class:`~spectrum_csv.parser.SweepRow` objects.
        out_path: destination PNG path.
        peaks: optional list of :class:`~spectrum_csv.stats.Peak`.
        title: optional plot title.

    Returns:
        The output path as a :class:`~pathlib.Path`.

    Raises:
        SpectrumPlotUnavailable: if matplotlib is missing (message:
            'pip install matplotlib').
        ValueError: if there is nothing to plot.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")  # headless-safe backend
        from matplotlib import pyplot as plt
    except ImportError as exc:
        raise SpectrumPlotUnavailable("pip install matplotlib") from exc

    centers = sorted({center for row in rows for center, _ in row.bins})
    if not centers:
        raise ValueError("nothing to plot: no bins in any row")
    column_of = {center: index for index, center in enumerate(centers)}
    grid = [[float("nan")] * len(centers) for _ in rows]
    powers = []
    for row_index, row in enumerate(rows):
        for center, power in row.bins:
            if power is None:
                continue
            grid[row_index][column_of[center]] = power
            powers.append(power)
    if powers:
        vmin, vmax = min(powers), max(powers)
    else:
        vmin, vmax = -100.0, 0.0
    if vmin == vmax:
        vmax = vmin + 1.0

    fig, ax = plt.subplots(figsize=(10, max(4.0, 0.25 * len(rows) + 2)))
    image = ax.imshow(
        grid,
        aspect="auto",
        origin="upper",
        interpolation="nearest",
        extent=(centers[0] / 1e6, centers[-1] / 1e6, len(rows), 0),
        vmin=vmin,
        vmax=vmax,
        cmap="viridis",
    )
    fig.colorbar(image, ax=ax, label="power (dB)")
    ax.set_xlabel("frequency (MHz)")
    ax.set_ylabel("row index")
    ax.set_title(title or "Spectrum waterfall")
    for peak in peaks or []:
        x = peak.center_hz / 1e6
        ax.axvline(x, color="red", linestyle="--", linewidth=1.0, alpha=0.9)
        ax.text(
            x,
            0.97,
            f"{x:.1f} MHz {peak.max_db:.0f} dB",
            color="red",
            fontsize=8,
            rotation=90,
            ha="right",
            va="top",
            transform=ax.get_xaxis_transform(),
        )
    output = Path(out_path)
    fig.savefig(str(output), dpi=150, bbox_inches="tight")
    plt.close(fig)
    return output

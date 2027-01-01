"""Draw the two charts of the README."""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.figure import Figure

INK, MUTED, GRID = "#191919", "#666666", "#d9d9d9"
BLUE, ORANGE = "#2a6fbb", "#e07b39"
# Blue = under budget, grey = on budget, red = over budget.
DIVERGING = LinearSegmentedColormap.from_list("budget", ["#5b93cf", "#f1f1f1", "#dd6f62"])
STYLE = {
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "text.color": INK,
    "axes.edgecolor": GRID,
    "axes.labelcolor": MUTED,
    "xtick.color": MUTED,
    "ytick.color": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
}


def _start(width: float, height: float, title: str, subtitle: str) -> tuple[Figure, plt.Axes]:
    """Empty chart with its title. The "Agg" backend draws files without opening a window."""
    plt.switch_backend("Agg")
    plt.rcParams.update(STYLE)
    figure, axes = plt.subplots(figsize=(width, height), layout="constrained")
    figure.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold")
    axes.set_title(subtitle, loc="left", fontsize=9.5, color=MUTED, pad=12)
    return figure, axes


def label(value: float) -> str:
    """Signed whole number, without a sign on zero."""
    return f"{value:+.0f}" if round(value) else "0"


def _save(figure: Figure, path: Path) -> None:
    """Write the image without the version of matplotlib: same data, same file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, facecolor="white", metadata={"Software": None})
    plt.close(figure)


def draw_recurrence(results: dict, path: Path, smallest: float = 50e6) -> None:
    """Heat map of the variance by chapter and year, for the chapters above `smallest`."""
    recurrence = [r for r in results["recurrence"] if r["section"] == "operating"]
    cells, size = {}, {}
    for row in results["chapter_variance"]:
        if row["section"] == "operating":
            cells[row["chapter"], row["year"]] = float(row["variance_initial"]) / 1e6
            size[row["chapter"]] = max(size.get(row["chapter"], 0), float(row["initial_budget"]))
    rows = [r for r in recurrence if size[r["chapter"]] >= smallest]
    years = sorted({year for _, year in cells})
    figure, axes = _start(
        9.5,
        6.2,
        "Other taxes and social care go over the initial budget almost every year",
        "Operating spending minus initial budget, EUR million. Red: over, blue: under.",
    )
    table = [[cells[r["chapter"], y] for y in years] for r in rows]
    axes.imshow(table, cmap=DIVERGING, norm=TwoSlopeNorm(0, -80, 80), aspect="auto")
    for i, line in enumerate(table):
        for j, value in enumerate(line):
            axes.text(j, i, label(value), ha="center", va="center_baseline", fontsize=9.5)
        total = float(rows[i]["cumulated_variance"]) / 1e6
        axes.text(
            len(years), i, f"{total:+.0f}", ha="center", va="center_baseline", fontweight="bold"
        )
    axes.set_xlim(-0.5, len(years) + 0.5)
    axes.set_xticks([*range(len(years)), len(years)], [*map(str, years), "Total"])
    axes.set_yticks(range(len(rows)), [f"{r['name']}  {r['chapter']}" for r in rows])
    axes.xaxis.tick_top()
    axes.tick_params(length=0)
    # White lines between the cells.
    axes.set_xticks([x - 0.5 for x in range(1, len(years) + 1)], minor=True)
    axes.set_yticks([y - 0.5 for y in range(1, len(rows))], minor=True)
    axes.grid(which="minor", color="white", linewidth=2)
    axes.tick_params(which="minor", length=0)
    for spine in axes.spines.values():
        spine.set_visible(False)
    _save(figure, path)


def draw_landing(results: dict, landing: dict[str, float], year: int, path: Path) -> None:
    """Distance to the initial budget: final budget and actual, then the forecast."""
    totals = [r for r in results["yearly_totals"] if r["section"] == "operating"]
    closed = [r for r in totals if r["actual"] is not None]
    figure, axes = _start(
        9.5,
        4.9,
        "Credits are added every year, and part of them is not spent",
        "Operating budget, distance to the initial budget, EUR million",
    )
    axes.axhline(0, color=MUTED, linewidth=1)
    axes.text(2018.45, -8, "Initial budget = 0", color=MUTED, fontsize=9, va="top")
    for row in totals:
        final = float(row["added_during_year"]) / 1e6
        axes.text(row["year"], final + 13, f"{final:+.0f}", ha="center", fontsize=9.5)
        if row["actual"] is not None:
            actual = float(row["variance_initial"]) / 1e6
            axes.plot([row["year"]] * 2, [actual, final], color=GRID, linewidth=3, zorder=1)
            axes.text(row["year"] + 0.13, actual, f"{actual:+.0f}", va="center", fontsize=9.5)
    axes.scatter(
        [r["year"] for r in totals],
        [float(r["added_during_year"]) / 1e6 for r in totals],
        s=75,
        color=BLUE,
        label="Budget after amendments",
        zorder=3,
    )
    axes.scatter(
        [r["year"] for r in closed],
        [float(r["variance_initial"]) / 1e6 for r in closed],
        s=75,
        color=ORANGE,
        marker="D",
        label="Actual spending",
        zorder=3,
    )
    middle, low, high = (
        (landing[k] - landing["initial_budget"]) / 1e6 for k in ("forecast", "low", "high")
    )
    axes.errorbar(
        [year],
        [middle],
        yerr=[[middle - low], [high - middle]],
        fmt="D",
        color=ORANGE,
        markerfacecolor="white",
        markersize=8,
        capsize=5,
        label="Forecast, plus or minus the largest past error",
        zorder=3,
    )
    axes.text(year + 0.13, middle, f"{middle:+.0f}", va="center", fontsize=9.5)
    axes.set_xlim(2018.4, year + 0.6)
    axes.set_ylim(min(low, 0) - 35, 430)
    axes.set_xticks([r["year"] for r in totals])
    axes.grid(axis="y", color=GRID, linewidth=0.6)
    axes.set_axisbelow(True)
    axes.tick_params(length=0)
    axes.spines["left"].set_visible(False)
    axes.legend(frameon=False, loc="lower left", ncols=1, fontsize=9)
    _save(figure, path)

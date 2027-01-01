"""Command line: `python -m budget_variance run` rebuilds every table, chart and the workbook."""

import argparse
import csv
from pathlib import Path

from budget_variance.charts import draw_landing, draw_recurrence
from budget_variance.pipeline import RUNNING_YEAR, analyse, landing_range, write_reports
from budget_variance.workbook import write_workbook

ROOT = Path(__file__).resolve().parents[2]


def run(root: Path) -> None:
    """Rebuild everything from the files of data/."""
    results = analyse(root / "data")
    write_reports(results, root / "reports")
    with (root / "data/reference/comments.csv").open(encoding="utf-8", newline="") as file:
        comments = list(csv.DictReader(file))
    write_workbook(results, comments, root / "docs/budget_control.xlsx")
    draw_recurrence(results, root / "docs/variance_by_chapter.png")
    landing = landing_range(results, "operating")
    draw_landing(results, landing, RUNNING_YEAR, root / "docs/landing.png")
    print(f"{len(results['checks'])} quality checks passed")
    for section in ("operating", "investment"):
        m = {k: v / 1e6 for k, v in landing_range(results, section).items()}
        print(
            f"{RUNNING_YEAR} {section}: budget {m['final_budget']:,.1f}, forecast "
            f"{m['forecast']:,.1f}, range {m['low']:,.1f} to {m['high']:,.1f} (EUR million)"
        )


def main() -> None:
    """Read the command line."""
    parser = argparse.ArgumentParser(prog="budget_variance", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="rebuild tables, charts and workbook from data/")
    commands.add_parser("download", help="download the sources again and rewrite data/")
    command = parser.parse_args().command
    if command == "download":
        # pdfplumber is slow to import and only needed here.
        from budget_variance.download import download_open_data
        from budget_variance.extract import extract_documents

        extract_documents(ROOT / "cache", ROOT / "data/official")
        download_open_data(ROOT / "cache", ROOT / "data/open_data")
    else:
        run(ROOT)


if __name__ == "__main__":
    main()

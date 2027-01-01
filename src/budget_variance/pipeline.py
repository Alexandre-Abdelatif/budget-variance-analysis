"""Run the SQL files, stop if a check fails, test the forecast and write the tables."""

import csv
import json
from importlib import resources
from pathlib import Path

import duckdb

from budget_variance import forecast

RUNNING_YEAR = 2026
SQL_FILES = ("01_load.sql", "02_budget_lines.sql", "03_quality_checks.sql", "04_variances.sql")
TABLES = (
    "checks",
    "yearly_totals",
    "chapter_variance",
    "nature_variance",
    "contributors",
    "recurrence",
    "functions_2019",
    "account_changes",
)


class CheckError(RuntimeError):
    """The data breaks a quality rule."""


def build_database(data: Path) -> duckdb.DuckDBPyConnection:
    """Load the files, build every table and verify the quality checks."""
    database = duckdb.connect()
    database.execute("SET VARIABLE data = ?", [data.as_posix()])
    folder = resources.files("budget_variance") / "sql"
    for name in SQL_FILES:
        database.execute((folder / name).read_text(encoding="utf-8"))
        if name == "03_quality_checks.sql":
            failed = database.execute("SELECT number, rule FROM checks WHERE failures <> 0")
            if problems := failed.fetchall():
                raise CheckError(f"Failed checks: {problems}")
    return database


def fetch(database: duckdb.DuckDBPyConnection, query: str) -> list[dict]:
    """Return the rows of a query as dictionaries."""
    cursor = database.execute(query)
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def write_table(path: Path, rows: list[dict]) -> None:
    """Write a table as CSV, with the same line endings on every system."""
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def analyse(data: Path) -> dict[str, list[dict]]:
    """Return every result table of the project."""
    database = build_database(data)
    results = {name: fetch(database, f"FROM {name}") for name in TABLES}
    results["budget_lines"] = fetch(database, "FROM budget_lines")
    tests, landings = [], []
    for section in ("operating", "investment"):
        rows = [row for row in results["budget_lines"] if row["section"] == section]
        for basis in ("final_budget", "initial_budget"):
            tests += [{"section": section, **r} for r in forecast.backtest(rows, basis)]
        landings += forecast.landing(rows, RUNNING_YEAR)
    results["backtest"] = tests
    results["backtest_summary"] = forecast.summarise(tests)
    results["landing_2026"] = landings
    return results


def landing_range(results: dict, section: str) -> dict[str, float]:
    """Central forecast, plus or minus the largest error seen in the backtest.

    Six years are too few for a probability, or to trust the sign of the past errors.
    """
    column = forecast.CHOSEN.replace(" ", "_")
    rows = [r for r in results["landing_2026"] if r["section"] == section]
    budget = sum(r["final_budget"] for r in rows)
    central = sum(r[column] for r in rows)
    score = next(
        r
        for r in results["backtest_summary"]
        if (r["section"], r["basis"], r["method"]) == (section, "final_budget", forecast.CHOSEN)
    )
    margin = max(abs(score["lowest_error"]), abs(score["highest_error"]))
    return {
        "initial_budget": sum(r["initial_budget"] for r in rows),
        "final_budget": budget,
        "forecast": central,
        "low": central - margin,
        # Spending cannot exceed the credits voted.
        "high": min(central + margin, budget),
    }


def landing_if_spent(results: dict, chapter: str) -> float:
    """Operating forecast if one chapter spends all its credits, the others staying as forecast."""
    return sum(
        r["final_budget"] if r["chapter"] == chapter else r[forecast.CHOSEN.replace(" ", "_")]
        for r in results["landing_2026"]
        if r["section"] == "operating"
    )


def write_reports(results: dict[str, list[dict]], folder: Path) -> None:
    """Write one CSV file per table and a short summary in EUR million."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in results.items():
        write_table(folder / f"{name}.csv", rows)
    summary = {
        section: {k: round(v / 1e6, 1) for k, v in landing_range(results, section).items()}
        for section in ("operating", "investment")
    }
    summary["operating_if_chapter_940_is_fully_spent"] = round(
        landing_if_spent(results, "940") / 1e6, 1
    )
    text = json.dumps({"landing_2026_eur_million": summary}, indent=2)
    (folder / "summary.json").write_text(text + "\n", encoding="utf-8", newline="\n")

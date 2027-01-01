import csv
import shutil
from collections import defaultdict

import pytest

from budget_variance.pipeline import CheckError, build_database


def test_all_quality_checks_pass(results):
    assert len(results["checks"]) == 7
    assert all(row["failures"] == 0 for row in results["checks"])


def test_totals_match_a_calculation_without_sql(results, root):
    """Same totals from the CSV files, in plain Python."""
    actual, final, initial = defaultdict(float), defaultdict(float), defaultdict(float)
    with (root / "data/official/year_end_accounts.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            key = int(row["year"]), row["section"]
            actual[key] += float(row["paid"]) + float(row["accrued"])
            final[key] += float(row["final_budget"])
    with (root / "data/official/budgets.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if row["stage"] == "initial":
                initial[int(row["year"]), row["section"]] += float(row["amount"])
    for row in results["yearly_totals"]:
        key = row["year"], row["section"]
        if row["year"] < 2026:
            assert float(row["actual"]) == pytest.approx(actual[key], abs=0.01)
            assert float(row["final_budget"]) == pytest.approx(final[key], abs=0.01)
        if row["year"] > 2019:
            assert float(row["initial_budget"]) == pytest.approx(initial[key], abs=0.01)


def test_nature_and_chapter_give_the_same_variance(results):
    by_nature, by_chapter = defaultdict(float), defaultdict(float)
    for row in results["nature_variance"]:
        by_nature[row["year"]] += float(row["variance_initial"])
    for row in results["chapter_variance"]:
        if row["section"] == "operating" and row["year"] >= 2020:
            by_chapter[row["year"]] += float(row["variance_initial"])
    assert by_nature == pytest.approx(by_chapter, abs=0.01)


def test_credits_of_2026_match_the_council_decision(results):
    """Article 1 of the November 2026 amendment: EUR 10,412,573,321.13 with transfers."""
    real = sum(
        row["final_budget"]
        for row in results["budget_lines"]
        if row["year"] == 2026 and row["section"] == "operating"
    )
    # Chapters 946 and 953, transfers to the investment section, before and after the amendment.
    transfers = 539_970_000 + 900_000 + 330_812_688 + 12_360_000
    assert float(real) + transfers == pytest.approx(10_412_573_321.13, abs=0.01)


def test_a_changed_amount_is_caught(root, tmp_path):
    shutil.copytree(root / "data", tmp_path / "data")
    path = tmp_path / "data/open_data/actuals.csv"
    lines = path.read_text(encoding="utf-8").splitlines()
    lines.append("2024,operating,938,611,Extra,80,Extra,1.00")
    path.write_text("\n".join(lines), encoding="utf-8")
    with pytest.raises(CheckError, match="open data"):
        build_database(tmp_path / "data")

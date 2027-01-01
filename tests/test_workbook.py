"""Recalculate the workbook with the `formulas` library, then compare with Python."""

import csv

import formulas
import openpyxl
import pytest

from budget_variance.workbook import write_workbook

NAME = "control.xlsx"


@pytest.fixture(scope="module")
def workbook(results, root, tmp_path_factory):
    path = tmp_path_factory.mktemp("workbook") / NAME
    with (root / "data/reference/comments.csv").open(encoding="utf-8", newline="") as file:
        expected = write_workbook(results, list(csv.DictReader(file)), path)
    return path, expected, formulas.ExcelModel().loads(str(path)).finish()


def cell(solution, sheet: str, address: str):
    return solution[f"'[{NAME}]{sheet.upper()}'!{address}"].value[0, 0]


def test_every_formula_gives_the_value_computed_by_python(workbook):
    path, expected, model = workbook
    solution = model.calculate()
    stored = openpyxl.load_workbook(path, data_only=True)
    count = 0
    for sheet, cells in expected.items():
        for address, value in cells.items():
            found = cell(solution, sheet, address)
            if isinstance(value, str):
                assert found == value == stored[sheet][address].value, (sheet, address)
            else:
                wanted = pytest.approx(value, abs=1e-6)
                assert float(found) == wanted, (sheet, address)
                assert float(stored[sheet][address].value) == wanted, (sheet, address)
            count += 1
    formulas_in_file = sum(
        1
        for sheet in openpyxl.load_workbook(path)
        for row in sheet.iter_rows()
        for c in row
        if isinstance(c.value, str) and c.value.startswith("=")
    )
    assert count == formulas_in_file > 800


def test_changing_the_year_changes_the_chapter_sheet(workbook, results):
    path, _, model = workbook
    solution = model.calculate(inputs={f"'[{NAME}]SUMMARY'!C4": 2020})
    sheet = openpyxl.load_workbook(path)["Chapters"]
    row = next(r for r in range(6, 40) if sheet.cell(r, 1).value == "934")
    wanted = next(
        r
        for r in results["chapter_variance"]
        if (r["year"], r["section"], r["chapter"]) == (2020, "operating", "934")
    )
    assert float(cell(solution, "Chapters", f"F{row}")) == pytest.approx(
        float(wanted["variance_initial"]) / 1e6, abs=1e-6
    )
    # 4.6% over: below the 5% of an alert, above the 2% of a watch.
    assert cell(solution, "Chapters", f"H{row}") == "Watch"

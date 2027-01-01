import pytest

from budget_variance.extract import amounts, chapter_rows, read_accounts, read_cross_table
from budget_variance.sources import Document

ACCOUNTS = Document(2030, "CA", "x.pdf", 1, 2, (3, 4))


def test_amounts_split_on_cents_not_on_spaces():
    line = "Transports 739 693 486,18 0,00 -202 236 803,74 1 594 824,90"
    assert amounts(line) == [739693486.18, 0.0, -202236803.74, 1594824.90]


def test_chapter_rows_keep_sub_chapters_and_skip_empty_rows():
    text = "934 Santé 1,00 2,00\n934-3 APA 3,00\n939 Fonction en réserve\nRMI 934"
    assert chapter_rows(text) == {"934": [1.0, 2.0], "934-3": [3.0]}


def test_a_misread_digit_stops_the_reading():
    chapters = ["900", "900-5", "901", "902", "903", "904", "904-4", "905", "906", "907", "908"]
    row = [10.0, 8.0, 1.0, 1.0]
    rows = {c: list(row) for c in chapters} | {"90": [x * 11 for x in row]}
    assert len(read_accounts(rows, "investment", ACCOUNTS)) == 11
    rows["905"][0] = 11.0
    with pytest.raises(ValueError, match="do not add up"):
        read_accounts(rows, "investment", ACCOUNTS)


def test_cross_table_puts_amounts_without_function_in_function_0():
    first = "DEPENSES 1,00 0,00 0,00 0,00 0,00 0,00 0,00\n66 Charges 1,00" + " 0,00" * 6
    second = "DEPENSES 0,00 0,00 0,00 0,00 0,00 9,00\n66 Charges" + " 0,00" * 5 + " 9,00"
    rows = read_cross_table(first, second, ACCOUNTS)
    assert {r["function"]: r["amount"] for r in rows}["0"] == 9.0
    assert sum(r["amount"] for r in rows) == 9.0

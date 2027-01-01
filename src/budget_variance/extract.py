"""Read the chapter tables of the official PDF documents and check that they add up.

Each table is checked against its own printed totals, so a misread digit stops the run.
"""

import csv
import re
import urllib.request
from pathlib import Path

import pdfplumber

from budget_variance.sources import DOCUMENTS, Document

AMOUNT = re.compile(r"-?\d{1,3}(?: \d{3})*,\d{2}(?!\d)")
CHAPTER_ROW = re.compile(r"^(9\d{1,2}(?:-\d)?) ")
NATURE_ROW = re.compile(r"^(011|012|014|65|6586|66|67|68|DEPENSES) ")

OPERATING = {
    *("930", "930-5", "931", "932", "933", "934", "934-3", "934-4", "935", "936", "937", "938"),
    *("940", "941", "942", "943", "944"),
}
INVESTMENT = {
    *("900", "900-5", "901", "902", "903", "904", "904-4", "905", "906", "907", "908"),
}
# Column order of the two pages of the cross table. The first page has one more column on the left
# in the older documents ("01", what cannot be split by function).
FIRST_PAGE = ("0", "0-5", "1", "2", "3", "4", "4-3")
SECOND_PAGE = ("4-4", "5", "6", "7", "8", "total")


def amounts(line: str) -> list[float]:
    """Return the amounts of a table row, in euros."""
    return [float(a.replace(" ", "").replace(",", ".")) for a in AMOUNT.findall(line)]


def same(a: float, b: float) -> bool:
    """Compare two amounts to the cent."""
    return abs(a - b) < 0.01


def chapter_rows(text: str) -> dict[str, list[float]]:
    """Return the amounts of every chapter row found in a page."""
    rows = {}
    for line in text.splitlines():
        found = CHAPTER_ROW.match(line)
        if found and (values := amounts(line[found.end() :])):
            rows.setdefault(found[1], values)
    return rows


def check_total(rows: dict[str, list[float]], column: int, total: str, where: str) -> None:
    """Check that the chapters (93x, 94x, 90x) add up to the subtotal printed in the document."""
    parts = sum(v[column] for k, v in rows.items() if len(k) > 2 and k.startswith(total))
    if not same(parts, rows[total][column]):
        raise ValueError(f"{where}: chapters {total}x do not add up to the printed total")


def read_accounts(rows: dict, section: str, document: Document) -> list[dict]:
    """Year-end accounts: credits open, paid, accrued, carried forward and unused."""
    wanted, subtotal = (OPERATING, "93") if section == "operating" else (INVESTMENT, "90")
    for column in range(5 if section == "operating" else 4):
        check_total(rows, column, subtotal, document.filename)
    if section == "operating":
        check_total(rows, 0, "94", document.filename)
    result = []
    for chapter in sorted(wanted):
        values = rows[chapter]
        if section == "operating":
            final, paid, accrued, carried, unused = values[:5]
        else:
            final, paid, carried, unused = values[:4]
            accrued = 0.0
        if not same(final, paid + accrued + carried + unused):
            raise ValueError(f"{document.filename}: chapter {chapter} does not add up")
        result.append(
            {
                "year": document.year,
                "section": section,
                "chapter": chapter,
                "final_budget": final,
                "paid": paid,
                "accrued": accrued,
                "carried_forward": carried,
                "unused": unused,
            }
        )
    return result


def read_budget(rows: dict, section: str, document: Document) -> list[dict]:
    """Initial budget, or budget after the last amendment: one amount per chapter."""
    wanted = OPERATING if section == "operating" else INVESTMENT
    for total in ("93", "94") if section == "operating" else ("90",):
        for column in (0, -1):
            check_total(rows, column, total, document.filename)
    amended = document.kind == "DM"
    return [
        {
            "year": document.year,
            "stage": "amended" if amended else "initial",
            "section": section,
            "chapter": chapter,
            # An amendment prints the budget before it (first column) and the change (last column).
            "amount": round(rows[chapter][-1] + (rows[chapter][0] if amended else 0.0), 2),
        }
        for chapter in sorted(wanted)
    ]


def read_cross_table(first: str, second: str, document: Document) -> list[dict]:
    """Spending by nature (rows) and function (columns).

    Taxes, interest and other amounts with no function are shown apart in some years, mixed with
    function 0 in others and left out of the columns in the rest. They always go here in "0", which
    is therefore the printed total minus the other functions.
    """
    pages = []
    for text, columns in ((first, FIRST_PAGE), (second, SECOND_PAGE)):
        rows = {}
        for line in text.splitlines():
            found = NATURE_ROW.match(line)
            if found and (values := amounts(line[found.end() :])):
                extra = len(values) - len(columns)
                if extra not in (0, 1) or (extra and columns is SECOND_PAGE):
                    raise ValueError(f"{document.filename}: cross table row {found[1]}")
                row = dict(zip(columns, values[extra:], strict=True))
                row["printed_0"] = values[0] + (values[1] if extra else 0.0)
                row["complete"] = bool(extra)
                rows.setdefault(found[1], row)
        pages.append(rows)
    table = {nature: pages[1][nature] | pages[0][nature] for nature in pages[0]}
    for nature, row in table.items():
        total, printed, complete = row.pop("total"), row.pop("printed_0"), row.pop("complete")
        row["0"] = round(total - sum(v for k, v in row.items() if k != "0"), 2)
        if complete and not same(row["0"], printed):
            raise ValueError(f"{document.filename}: nature {nature} does not add up")
    printed = table.pop("DEPENSES")
    for function, amount in printed.items():
        if not same(sum(row[function] for row in table.values()), amount):
            raise ValueError(f"{document.filename}: function {function} does not add up")
    return [
        {
            "year": document.year,
            "stage": "actual" if document.kind == "CA" else "initial",
            "nature": nature,
            "function": function,
            "amount": row[function],
        }
        for nature, row in table.items()
        for function in sorted(row)
    ]


def write_csv(path: Path, rows: list[dict]) -> None:
    """Write rows with a header, always with the same line endings."""
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def extract_documents(cache: Path, output: Path) -> None:
    """Download the missing PDF files, read their tables and write four small CSV files."""
    cache.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    accounts, budgets, cross, sources = [], [], [], []
    for document in DOCUMENTS:
        local = cache / document.filename
        if not local.exists():
            print(f"Downloading {document.url}")
            urllib.request.urlretrieve(document.url, local)
        with pdfplumber.open(local) as pdf:

            def page(number: int, pdf=pdf) -> str:
                # Some rows are printed twice, slightly shifted, to look bold.
                return pdf.pages[number - 1].dedupe_chars().extract_text()

            # The operating table continues on the next page in some documents.
            for section, text in (
                ("investment", page(document.investment)),
                ("operating", page(document.operating) + "\n" + page(document.operating + 1)),
            ):
                rows = chapter_rows(text)
                if document.kind == "CA":
                    accounts += read_accounts(rows, section, document)
                else:
                    budgets += read_budget(rows, section, document)
            if document.cross_table:
                cross += read_cross_table(*map(page, document.cross_table), document)
        sources.append(
            {
                "file": document.filename,
                "investment_page": document.investment,
                "operating_page": document.operating,
                "cross_table_pages": " ".join(map(str, document.cross_table or ())),
                "url": document.url,
            }
        )
        print(f"Read {document.filename}")
    write_csv(output / "year_end_accounts.csv", accounts)
    write_csv(output / "budgets.csv", budgets)
    write_csv(output / "cross_table.csv", cross)
    write_csv(output / "sources.csv", sources)

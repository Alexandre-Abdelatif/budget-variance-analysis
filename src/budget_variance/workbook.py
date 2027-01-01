"""Write the budget control workbook: live Excel formulas on top of the data sheets.

Every formula is stored with the value Python computed for it, so the file also reads well in a
viewer that does not calculate. Excel calculates everything again when it opens the file, and a
test recalculates the formulas with another engine and compares the two.
"""

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

CLOSED_YEARS = tuple(range(2019, 2026))
REPORT_YEAR = 2025
# Default alert thresholds. They can be changed in the Summary sheet.
ALERT = (0.05, 10.0)
WATCH = (0.02, 5.0)

MILLION = "#,##0.0;[Red]-#,##0.0;0.0"
SIGNED = "+#,##0.0;-#,##0.0;0.0"
PERCENT = "0.0%"
SIGNED_PERCENT = "+0.0%;-0.0%;0.0%"

HEADER = PatternFill("solid", fgColor="1F3A5F")
INPUT = PatternFill("solid", fgColor="FFF6D6")
TOTAL = PatternFill("solid", fgColor="EEF1F5")
RED, AMBER, GREEN = (PatternFill("solid", bgColor=c) for c in ("F8CBC6", "FCE4B6", "D5EBD8"))
LINE = Side(style="thin", color="D0D5DB")

# Headers of the columns that hold text. The others are aligned with their numbers.
LEFT = {"Status", "Unused credits", "Finding", "Cause", "Source", "Proposed action"}
LEFT |= {"Section", "Chapter", "Name", "Nature"}

Value = str | float | int


@dataclass
class Book:
    """The workbook being written and the expected value of each formula."""

    workbook: Workbook = field(default_factory=Workbook)
    values: dict[str, dict[str, Value]] = field(default_factory=dict)

    def sheet(self, title: str, widths: list[float]) -> Worksheet:
        """Add a sheet with its column widths."""
        sheet = self.workbook.create_sheet(title)
        sheet.sheet_view.showGridLines = False
        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        return sheet

    def formula(
        self, sheet: Worksheet, cell: str, text: str, value: Value, style: str = ""
    ) -> None:
        """Write a formula and remember the value it must give."""
        sheet[cell] = text
        if style:
            sheet[cell].number_format = style
        self.values.setdefault(sheet.title, {})[cell] = value


def title(sheet: Worksheet, text: str, note: str) -> None:
    """First two lines of a sheet."""
    sheet["A1"] = text
    sheet["A1"].font = Font(bold=True, size=14)
    sheet["A2"] = note
    sheet["A2"].font = Font(color="666666")


def header(sheet: Worksheet, row: int, names: list[str]) -> None:
    """Header row of a table."""
    for column, name in enumerate(names, start=1):
        cell = sheet.cell(row, column, name)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEADER
        side = "left" if name in LEFT or column <= 2 else "right"
        cell.alignment = Alignment(horizontal=side, wrap_text=True, vertical="center")
    sheet.row_dimensions[row].height = 32


def total_row(sheet: Worksheet, row: int, columns: int) -> None:
    """Style of a total."""
    for column in range(1, columns + 1):
        cell = sheet.cell(row, column)
        cell.font = Font(bold=True)
        cell.fill = TOTAL
        cell.border = Border(top=LINE, bottom=LINE)


def status(variance: float, share: float) -> str:
    """Alert level of a variance: both the percentage and the amount must be large."""
    if abs(share) >= ALERT[0] and abs(variance) >= ALERT[1]:
        return "Alert"
    if abs(share) >= WATCH[0] and abs(variance) >= WATCH[1]:
        return "Watch"
    return "OK"


def status_formula(variance: str, share: str) -> str:
    """Same rule in Excel, with the thresholds of the Summary sheet."""
    return (
        f"=IF(AND(ABS({share})>=Summary!$C$6,ABS({variance})>=Summary!$D$6),"
        f'"Alert",IF(AND(ABS({share})>=Summary!$C$7,ABS({variance})>=Summary!$D$7),'
        f'"Watch","OK"))'
    )


def colour_status(sheet: Worksheet, area: str) -> None:
    """Conditional formatting of the alert column."""
    for text, fill in (("Alert", RED), ("Watch", AMBER), ("OK", GREEN)):
        rule = CellIsRule(operator="equal", formula=[f'"{text}"'], fill=fill)
        sheet.conditional_formatting.add(area, rule)


def write_data(book: Book, results: dict) -> tuple[int, int]:
    """Sheets that hold the numbers, in euros. Returns the last row of each."""
    sheet = book.sheet("Data", [26, 8, 12, 10, 36, 18, 18, 18, 16, 16])
    names = ["Key", "Year", "Section", "Chapter", "Name", "Initial budget", "Final budget"]
    header(sheet, 1, [*names, "Actual", "Carried forward", "Unused"])
    for row, line in enumerate(results["budget_lines"], start=2):
        key = f"{line['year']}|{line['section']}|{line['chapter']}"
        amounts = ("initial_budget", "final_budget", "actual", "carried_forward", "unused")
        sheet.append(
            [key, line["year"], line["section"], line["chapter"], line["name"]]
            + [None if line[a] is None else float(line[a]) for a in amounts]
        )
        for column in range(6, 11):
            sheet.cell(row, column).number_format = "#,##0.00"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    nature = book.sheet("Data nature", [16, 8, 10, 36, 18, 18])
    header(nature, 1, ["Key", "Year", "Nature", "Name", "Initial budget", "Actual"])
    for row, line in enumerate(results["nature_variance"], start=2):
        nature.append(
            [f"{line['year']}|{line['nature']}", line["year"], line["nature"], line["name"]]
            + [float(line["initial_budget"]), float(line["actual"])]
        )
        for column in (5, 6):
            nature.cell(row, column).number_format = "#,##0.00"
    nature.freeze_panes = "A2"
    return sheet.max_row, nature.max_row


def lookup(sheet: str, column: str, last: int, key: str) -> str:
    """Amount of one key in a data sheet, in EUR million."""
    return f"SUMIFS('{sheet}'!${column}$2:${column}${last},'{sheet}'!$A$2:$A${last},{key})/10^6"


def write_summary(book: Book, lines: dict, years: dict, last: int) -> None:
    """Inputs (year and thresholds) and totals of every year."""
    sheet = book.sheet("Summary", [30, 14, 14, 14, 16, 16, 14, 16, 14])
    title(
        sheet,
        "City of Paris: budget against actual spending",
        "EUR million, real operations. Yellow cells can be changed: every sheet follows.",
    )
    sheet["A4"], sheet["C4"] = "Year shown in Chapters and Nature", REPORT_YEAR
    sheet["A5"], sheet["C5"], sheet["D5"] = "Thresholds (both must be reached)", "Share", "EUR m"
    sheet["A6"], sheet["C6"], sheet["D6"] = "Alert", *ALERT
    sheet["A7"], sheet["C7"], sheet["D7"] = "Watch", *WATCH
    for cell in ("C4", "C6", "C7", "D6", "D7"):
        sheet[cell].fill = INPUT
        sheet[cell].border = Border(left=LINE, right=LINE, top=LINE, bottom=LINE)
    sheet["C6"].number_format = sheet["C7"].number_format = "0%"
    choice = DataValidation(type="list", formula1=f'"{",".join(map(str, CLOSED_YEARS))}"')
    sheet.add_data_validation(choice)
    choice.add("C4")

    row = 9
    for section, label in (("operating", "Operating"), ("investment", "Investment projects")):
        sheet.cell(row, 1, label).font = Font(bold=True, size=12)
        row += 1
        names = ["Year", "Initial budget", "Final budget", "Actual", "Added during the year"]
        names += ["Actual - initial", "% of initial", "Actual - final", "Execution rate"]
        header(sheet, row, names)
        for year in CLOSED_YEARS:
            row += 1
            sheet.cell(row, 1, year).alignment = Alignment(horizontal="left")
            initial, final, actual = (years[year, section][k] for k in range(3))
            for column, data, value in (("B", "F", initial), ("C", "G", final), ("D", "H", actual)):
                text = (
                    f"=SUMIFS(Data!${data}$2:${data}${last},Data!$B$2:$B${last},$A{row},"
                    f'Data!$C$2:$C${last},"{section}")/10^6'
                )
                book.formula(sheet, f"{column}{row}", text, value, MILLION)
            r = row
            book.formula(sheet, f"E{r}", f"=C{r}-B{r}", final - initial, SIGNED)
            book.formula(sheet, f"F{r}", f"=D{r}-B{r}", actual - initial, SIGNED)
            book.formula(sheet, f"G{r}", f"=D{r}/B{r}-1", actual / initial - 1, SIGNED_PERCENT)
            book.formula(sheet, f"H{r}", f"=D{r}-C{r}", actual - final, SIGNED)
            book.formula(sheet, f"I{r}", f"=D{r}/C{r}", actual / final, PERCENT)
        row += 3
    sheet.freeze_panes = "A4"


def write_chapters(book: Book, lines: dict, chapters: list, last: int) -> None:
    """Variance of each chapter for the chosen year."""
    sheet = book.sheet("Chapters", [10, 36, 13, 13, 13, 13, 12, 10, 13, 12, 10])
    title(
        sheet,
        "Variance by chapter",
        "EUR million. Status: against the initial budget. Unused credits: against the final one.",
    )
    year = REPORT_YEAR
    book.formula(sheet, "B3", '="Year "&Summary!$C$4', f"Year {year}")
    sheet["B3"].font = Font(bold=True)
    row = 4
    for section, label in (("operating", "Operating"), ("investment", "Investment projects")):
        row += 1
        header(
            sheet,
            row,
            ["Chapter", label, "Initial budget", "Final budget", "Actual", "Actual - initial"]
            + ["% of initial", "Status", "Actual - final", "Execution rate", "Unused credits"],
        )
        first = row + 1
        for chapter, name in ((c, n) for s, c, n in chapters if s == section):
            row += 1
            sheet.cell(row, 1, chapter)
            sheet.cell(row, 2, name)
            initial, final, actual = lines[year, section, chapter]
            key = f'Summary!$C$4&"|{section}|"&$A{row}'
            for column, data, value in (("C", "F", initial), ("D", "G", final), ("E", "H", actual)):
                text = "=" + lookup("Data", data, last, key)
                book.formula(sheet, f"{column}{row}", text, value, MILLION)
            variance_columns(book, sheet, row, initial, final, actual)
        row += 1
        sheet.cell(row, 2, "Total")
        sums = [
            sum(lines[year, section, c][k] for s, c, _ in chapters if s == section)
            for k in range(3)
        ]
        for column, value in zip("CDE", sums, strict=True):
            text = f"=SUM({column}{first}:{column}{row - 1})"
            book.formula(sheet, f"{column}{row}", text, value, MILLION)
        variance_columns(book, sheet, row, *sums)
        total_row(sheet, row, 11)
        row += 1
    colour_status(sheet, f"H6:H{row}")
    colour_status(sheet, f"K6:K{row}")
    sheet.freeze_panes = "C5"


def variance_columns(
    book: Book, sheet: Worksheet, row: int, initial: float, final: float, actual: float
) -> None:
    """Variances, percentages and alerts of a chapter row."""
    share = actual / initial - 1 if initial else 0.0
    book.formula(sheet, f"F{row}", f"=E{row}-C{row}", actual - initial, SIGNED)
    text = f"=IF(C{row}=0,0,E{row}/C{row}-1)"
    book.formula(sheet, f"G{row}", text, share, SIGNED_PERCENT)
    text = status_formula(f"F{row}", f"G{row}")
    book.formula(sheet, f"H{row}", text, status(actual - initial, share))
    book.formula(sheet, f"I{row}", f"=E{row}-D{row}", actual - final, SIGNED)
    text = f"=IF(D{row}=0,0,E{row}/D{row})"
    book.formula(sheet, f"J{row}", text, actual / final if final else 0.0, PERCENT)
    # Same thresholds for the credits voted and not spent.
    unused = status(actual - final, actual / final - 1 if final else 0.0)
    share = f"IF(D{row}=0,0,J{row}-1)"
    book.formula(sheet, f"K{row}", status_formula(f"I{row}", share), unused)


def write_natures(book: Book, results: dict, last: int) -> None:
    """Variance by nature of operating spending for the chosen year."""
    sheet = book.sheet("Nature", [10, 36, 14, 14, 14, 12, 10])
    title(
        sheet,
        "Operating variance by nature",
        "EUR million, against the initial budget. Available from 2020: 2019 shows zero.",
    )
    header(sheet, 4, ["Nature", "Name", "Initial budget", "Actual", "Variance", "%", "Status"])
    rows = [r for r in results["nature_variance"] if r["year"] == REPORT_YEAR]
    sums = [0.0, 0.0]
    for row, line in enumerate(rows, start=5):
        sheet.cell(row, 1, line["nature"])
        sheet.cell(row, 2, line["name"])
        pair = float(line["initial_budget"]) / 1e6, float(line["actual"]) / 1e6
        for index, (column, data) in enumerate((("C", "E"), ("D", "F"))):
            text = "=" + lookup("Data nature", data, last, f'Summary!$C$4&"|"&$A{row}')
            book.formula(sheet, f"{column}{row}", text, pair[index], MILLION)
            sums[index] += pair[index]
        nature_columns(book, sheet, row, *pair)
    row = 5 + len(rows)
    sheet.cell(row, 2, "Total")
    for column, value in zip("CD", sums, strict=True):
        book.formula(sheet, f"{column}{row}", f"=SUM({column}5:{column}{row - 1})", value, MILLION)
    nature_columns(book, sheet, row, *sums)
    total_row(sheet, row, 7)
    colour_status(sheet, f"G5:G{row}")


def nature_columns(book: Book, sheet: Worksheet, row: int, initial: float, actual: float) -> None:
    """Variance, percentage and status of a nature row."""
    share = actual / initial - 1 if initial else 0.0
    book.formula(sheet, f"E{row}", f"=D{row}-C{row}", actual - initial, SIGNED)
    text = f"=IF(C{row}=0,0,D{row}/C{row}-1)"
    book.formula(sheet, f"F{row}", text, share, SIGNED_PERCENT)
    text = status_formula(f"E{row}", f"F{row}")
    book.formula(sheet, f"G{row}", text, status(actual - initial, share))


def write_recurrence(book: Book, lines: dict, chapters: list, last: int) -> None:
    """Variance of each chapter, every year, to see what comes back."""
    sheet = book.sheet("Recurrence", [10, 36, *[10] * 7, 12, 12, 12])
    title(
        sheet,
        "Does the variance come back every year?",
        "Actual - initial budget, EUR million. Colour: red over budget, blue under budget.",
    )
    row = 3
    for section, label in (("operating", "Operating"), ("investment", "Investment projects")):
        row += 1
        header(sheet, row, ["Chapter", label, *CLOSED_YEARS, "Total", "Years over", "Years under"])
        head, first = row, row + 1
        for chapter, name in ((c, n) for s, c, n in chapters if s == section):
            row += 1
            sheet.cell(row, 1, chapter)
            sheet.cell(row, 2, name)
            variances = []
            for index, year in enumerate(CLOSED_YEARS, start=3):
                column = get_column_letter(index)
                key = f'{column}${head}&"|{section}|"&$A{row}'
                text = f"={lookup('Data', 'H', last, key)}-{lookup('Data', 'F', last, key)}"
                initial, _, actual = lines[year, section, chapter]
                variances.append(actual - initial)
                book.formula(sheet, f"{column}{row}", text, variances[-1], SIGNED)
            book.formula(sheet, f"J{row}", f"=SUM(C{row}:I{row})", sum(variances), SIGNED)
            over = sum(v > 0 for v in variances)
            under = sum(v < 0 for v in variances)
            book.formula(sheet, f"K{row}", f'=COUNTIF(C{row}:I{row},">0")', over)
            book.formula(sheet, f"L{row}", f'=COUNTIF(C{row}:I{row},"<0")', under)
        area = f"C{first}:I{row}"
        red, blue = (PatternFill("solid", bgColor=c) for c in ("F6CFCB", "CFE0F5"))
        for test, fill in ((f"C{first}>=5", red), (f"C{first}<=-5", blue)):
            sheet.conditional_formatting.add(area, FormulaRule(formula=[test], fill=fill))
        row += 1
    sheet.freeze_panes = "C4"


def write_landing(book: Book, results: dict, lines: dict, last: int) -> None:
    """Forecast of the running year, with a column for the controller's own corrections."""
    sheet = book.sheet("Landing 2026", [10, 36, 14, 14, 13, 14, 14, 14, 14])
    title(
        sheet,
        "Forecast of 2026 spending",
        "EUR million. Budget after the November 2026 amendment x execution rate of 2025. "
        "Add what you know in the yellow column.",
    )
    row = 3
    for section, label in (("operating", "Operating"), ("investment", "Investment projects")):
        row += 1
        header(
            sheet,
            row,
            ["Chapter", label, "Initial budget", "Amended budget", "2025 rate", "Forecast"]
            + ["Your correction", "Corrected forecast", "Left unspent"],
        )
        first = row + 1
        sums = [0.0, 0.0, 0.0]
        for line in (r for r in results["landing_2026"] if r["section"] == section):
            row += 1
            sheet.cell(row, 1, line["chapter"])
            sheet.cell(row, 2, line["name"])
            initial, budget = line["initial_budget"] / 1e6, line["final_budget"] / 1e6
            _, past_budget, past_actual = lines[2025, section, line["chapter"]]
            past_rate = past_actual / past_budget if past_budget else 1.0
            now, before = (f'"{year}|{section}|"&$A{row}' for year in (2026, 2025))
            past = lookup("Data", "G", last, before)
            book.formula(sheet, f"C{row}", "=" + lookup("Data", "F", last, now), initial, MILLION)
            book.formula(sheet, f"D{row}", "=" + lookup("Data", "G", last, now), budget, MILLION)
            text = f"=IF({past}=0,1,{lookup('Data', 'H', last, before)}/({past}))"
            book.formula(sheet, f"E{row}", text, past_rate, PERCENT)
            forecast = budget * past_rate
            book.formula(sheet, f"F{row}", f"=D{row}*E{row}", forecast, MILLION)
            sheet[f"G{row}"] = 0
            sheet[f"G{row}"].fill = INPUT
            sheet[f"G{row}"].number_format = SIGNED
            book.formula(sheet, f"H{row}", f"=F{row}+G{row}", forecast, MILLION)
            book.formula(sheet, f"I{row}", f"=D{row}-H{row}", budget - forecast, MILLION)
            sums = [a + b for a, b in zip(sums, (initial, budget, forecast), strict=True)]
        row += 1
        sheet.cell(row, 2, "Total")
        initial, budget, forecast = sums
        values = {"C": initial, "D": budget, "F": forecast, "G": 0.0, "H": forecast}
        for column, value in {**values, "I": budget - forecast}.items():
            text = f"=SUM({column}{first}:{column}{row - 1})"
            book.formula(sheet, f"{column}{row}", text, value, MILLION)
        book.formula(sheet, f"E{row}", f"=F{row}/D{row}", forecast / budget, PERCENT)
        total_row(sheet, row, 9)
        row += 1
    sheet.freeze_panes = "C4"


def write_comments(book: Book, lines: dict, comments: list[dict], last: int) -> None:
    """Management comments: finding, cause, source and proposed action."""
    sheet = book.sheet("Comments", [10, 24, 13, 13, 42, 46, 34, 42])
    title(
        sheet,
        "Management comments",
        "EUR million. Causes come from the published documents, unless marked as my reading.",
    )
    header(
        sheet,
        4,
        ["Chapter", "Name", "2025: actual - initial", "2019-2025, total"]
        + ["Finding", "Cause", "Source", "Proposed action"],
    )
    for row, line in enumerate(comments, start=5):
        section, chapter = line["section"], line["chapter"]
        sheet.cell(row, 1, chapter)
        sheet.cell(row, 2, line["name"])
        key = f'"2025|{section}|"&$A{row}'
        initial, _, actual = lines[2025, section, chapter]
        text = f"={lookup('Data', 'H', last, key)}-{lookup('Data', 'F', last, key)}"
        book.formula(sheet, f"C{row}", text, actual - initial, SIGNED)
        where = (
            f'Data!$C$2:$C${last},"{section}",Data!$D$2:$D${last},$A{row},'
            f'Data!$B$2:$B${last},"<2026"'
        )
        text = f"=(SUMIFS(Data!$H$2:$H${last},{where})-SUMIFS(Data!$F$2:$F${last},{where}))/10^6"
        total = sum(
            lines[y, section, chapter][2] - lines[y, section, chapter][0] for y in CLOSED_YEARS
        )
        book.formula(sheet, f"D{row}", text, total, SIGNED)
        for column, name in enumerate(("finding", "cause", "source", "action"), start=5):
            sheet.cell(row, column, line[name])
        for column in range(1, 9):
            sheet.cell(row, column).alignment = Alignment(wrap_text=True, vertical="top")
            sheet.cell(row, column).border = Border(bottom=LINE)
        sheet.row_dimensions[row].height = 80
    sheet.freeze_panes = "C5"


def store_values(path: Path, book: Book) -> None:
    """Put the expected values next to the formulas in the file, and drop the save time."""
    sheets = {f"xl/worksheets/sheet{i}.xml": s for i, s in enumerate(book.workbook.sheetnames, 1)}
    with zipfile.ZipFile(path) as source:
        parts = {name: source.read(name) for name in source.namelist()}
    for part, name in sheets.items():
        values = book.values.get(name, {})
        text = parts[part].decode("utf-8")

        def fill(found: re.Match, values: dict = values) -> str:
            value = values[found["cell"]]
            kind, shown = (' t="str"', escape(value)) if isinstance(value, str) else ("", value)
            return f"<c{found['attributes']}{kind}>{found['formula']}<v>{shown}</v></c>"

        pattern = (
            r'<c(?P<attributes> r="(?P<cell>[A-Z]+\d+)"(?: s="\d+")?)>'
            r"(?P<formula><f>[^<]*</f>)<v ?/?>(?:</v>)?</c>"
        )
        text, count = re.subn(pattern, fill, text)
        if count != len(values):
            raise RuntimeError(f"{name}: {count} formulas found, {len(values)} expected")
        parts[part] = text.encode("utf-8")
    core = parts["docProps/core.xml"].decode("utf-8")
    core = re.sub(r"<dcterms:(created|modified).*?</dcterms:\1>", "", core)
    parts["docProps/core.xml"] = core.encode("utf-8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as target:
        for name, content in parts.items():
            # A fixed entry date: the same data gives the same file.
            target.writestr(zipfile.ZipInfo(name), content, zipfile.ZIP_DEFLATED)


def write_workbook(results: dict, comments: list[dict], path: Path) -> dict[str, dict[str, Value]]:
    """Create the workbook. Returns the value expected in each formula cell."""
    book = Book()
    book.workbook.remove(book.workbook.active)
    book.workbook.properties.creator = "Alexandre Abdelatif"
    book.workbook.properties.title = "City of Paris: budget control"
    order = ("initial_budget", "final_budget", "actual")
    closed = [r for r in results["budget_lines"] if r["actual"] is not None]
    lines = {
        (r["year"], r["section"], r["chapter"]): tuple(float(r[k]) / 1e6 for k in order)
        for r in closed
    }
    years = {
        (r["year"], r["section"]): tuple(float(r[k]) / 1e6 for k in order)
        for r in results["yearly_totals"]
        if r["actual"] is not None
    }
    names = {(r["section"], r["chapter"]): r["name"] for r in closed}
    chapters = [
        (section, r["chapter"], r["name"])
        for section in ("operating", "investment")
        for r in closed
        if r["year"] == REPORT_YEAR and r["section"] == section
    ]
    last, last_nature = write_data(book, results)
    write_summary(book, lines, years, last)
    write_chapters(book, lines, chapters, last)
    write_natures(book, results, last_nature)
    write_recurrence(book, lines, chapters, last)
    write_landing(book, results, lines, last)
    named = [{**c, "name": names[c["section"], c["chapter"]]} for c in comments]
    write_comments(book, lines, named, last)
    # The data sheets go last.
    for sheet_name in ("Data", "Data nature"):
        sheet = book.workbook[sheet_name]
        book.workbook.move_sheet(sheet, offset=len(book.workbook.sheetnames))
    book.workbook.active = 0
    book.workbook.calculation.fullCalcOnLoad = True
    path.parent.mkdir(parents=True, exist_ok=True)
    book.workbook.save(path)
    store_values(path, book)
    return book.values

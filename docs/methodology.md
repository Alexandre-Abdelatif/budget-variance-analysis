# Methodology

Figures come from the last full run; the tables are in `reports/`. Amounts are in EUR million.

## Which data, and why two sources

The City publishes its voted budgets and its year-end accounts as open data. I checked them before using them.

| | Open data "voted budgets" | Open data "year-end accounts" |
|---|---|---|
| 2019 | complete | complete |
| 2020 | rows present, amounts empty | complete |
| 2021 | one amendment only | complete |
| 2022 to 2024 | nothing | complete |
| 2025 | nothing | nothing |

The open data alone gives a comparison for 2019 only. The missing budgets come from the official PDF documents, read by `extract.py`: seven year-end accounts, seven initial budgets and the last amendment of 2026. Older files (2009 to 2017) exist in another accounting plan, with the city and the department in separate budgets. They are not used.

Every table read in a PDF is compared with the totals printed on the same page. A misread digit stops the run.

## Scope

- General budget of the City of Paris, which is both a city and a department.
- Real operations only. Accounting transfers between the two sections are left out.
- Operating: chapters 930 to 944. Investment: projects only, chapters 900 to 908, without debt repayment.
- In the 2019 open data, chapters 001, 011 and 65 (EUR 156.9m) repeat amounts given to the districts that are already in the other chapters. They are left out.

## Three budgets, two variances

- **Initial budget** (*budget primitif*): voted before the year starts.
- **Final budget**: after the amendments of the year (*budget supplémentaire* and *décisions modificatives*).
- **Actual**: paid plus accrued.

Actual minus initial says whether the first plan was right. Actual minus final says whether the credits opened were used. The two often have opposite signs, so a table that shows only one of them is misleading.

## At which level can budget and actual be compared?

- **Chapter** (function, such as health or transport): yes, every year.
- **Nature** (staff, grants, taxes...) crossed with function: yes, 2020 to 2025, from the cross tables of the PDF documents.
- **Detailed function**: 2019 only. 127 functions match, EUR 0.1m does not (`reports/functions_2019.csv`).
- **Detailed account**: no. Budgets are voted on accounts of six or seven digits and spending is published on five. In 2019, EUR 2,750m of budget has no account with the same number on the spending side. `reports/account_changes.csv` therefore compares spending with the year before, never with the budget.

## Quality checks

The run stops if one of these fails (`sql/03_quality_checks.sql`).

1. One row per year, section and chapter.
2. No chapter missing.
3. Final budget = paid + accrued + carried forward + unused.
4. PDF accounts = open data, by chapter, 2019 to 2024, to the cent.
5. Spending by nature = spending by chapter.
6. Initial budget by nature = initial budget by chapter.
7. Operating total = figure published in the City's financial report: 9,214.7 in 2024 and 9,273.1 in 2025. The report leaves out the regional tourist tax (150.9 and 24.8) and a deferred rent (11.7 each year). Once they are added back, the totals agree within 0.1.

## Forecast

Four methods, each applied to the budget of the year:

- spending = budget;
- budget x last year's overall execution rate;
- budget x last year's rate of each chapter (**the one used**);
- budget x average past rate of each chapter.

Each year from 2020 to 2025 is forecast from the years before it only. Average absolute error on the total:

| | Operating, final budget | Operating, initial budget | Investment, final budget |
|---|---|---|---|
| Spending = budget | 156.5 | 97.6 | 178.1 |
| Last year's overall rate | 50.9 | 88.9 | **74.5** |
| Last year's rate by chapter | **39.0** | 87.9 | 75.5 |
| Average rate by chapter | 52.9 | **79.0** | 76.9 |

What this supports:

- On the final operating budget, the rate by chapter beats "spending = budget" in all six years. Against last year's overall rate the gain comes from 2025 alone (error of 1.8 against -71.7). The other five years are within 7 of each other. Six years do not prove that one rate is better than the other.
- On the initial budget, in January, no method is clearly better than the budget itself, and the error by chapter is larger than with the budget (331.9 against 258.2).
- On investment, the rate by chapter does not beat the overall rate. It is kept for a single method in the workbook, and the two forecasts must be read as equivalent.

The range around the forecast is plus or minus the largest past error, capped at the credits voted. It is not a probability.

Two chapters distort the 2026 forecast. Chapter 940 spent 92.5% of its credits in 2025 but more than 99.9% from 2019 to 2022, and its 2026 credits are already below its 2025 spending: with all credits spent, the total is 9,428.5 instead of 9,330.1. Chapter 936 spent 65% of its credits in 2025 because of the tourist tax, a rate that may not apply to 2026. I left both as the method gives them, so that the backtest still describes the forecast.

## Alert thresholds

Alert: 5% and EUR 10m. Watch: 2% and EUR 5m. Both must be reached, so that neither a large chapter with a small percentage nor a tiny chapter with a large one raises an alert. These are my choices and can be changed in the Summary sheet.

## Workbook

`workbook.py` writes the formulas and the value Python expects for each of them. `tests/test_workbook.py` recalculates the whole file with the `formulas` library, compares every cell, then changes the year and checks that the chapter sheet follows.

## Causes

A cause is given only when a City document states it, with the source next to it. My own reading is marked as such, and "not explained" is written where I found nothing. Variances are measured; most causes are not.

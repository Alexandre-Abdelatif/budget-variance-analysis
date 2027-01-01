# Budget variance analysis: City of Paris

[![tests](https://github.com/Alexandre-Abdelatif/budget-variance-analysis/actions/workflows/tests.yml/badge.svg)](https://github.com/Alexandre-Abdelatif/budget-variance-analysis/actions/workflows/tests.yml)

**Question.** Where does the City of Paris spend more or less than the budget voted, on what, does it come back every year, and where will 2026 land?

**Data.** Budgets and year-end accounts of the City of Paris, 2019 to 2026: two open data files and 15 official documents. About EUR 9.3bn of operating spending and EUR 1.6bn of investment projects in 2025.

## Answer

Operating budget, EUR million:

| | Initial budget | Final budget | Actual | Actual - initial | Share of final budget spent |
|---|---|---|---|---|---|
| 2019 | 7,924.8 | 8,053.4 | 7,952.3 | +27.4 (+0.3%) | 98.7% |
| 2020 | 8,034.0 | 8,343.3 | 8,247.0 | +212.9 (+2.7%) | 98.8% |
| 2021 | 8,205.6 | 8,401.3 | 8,300.6 | +95.0 (+1.2%) | 98.8% |
| 2022 | 8,578.2 | 8,794.8 | 8,707.2 | +129.0 (+1.5%) | 99.0% |
| 2023 | 8,746.9 | 8,907.5 | 8,783.2 | +36.3 (+0.4%) | 98.6% |
| 2024 | 9,293.3 | 9,680.3 | 9,377.2 | +83.9 (+0.9%) | 96.9% |
| 2025 | 9,281.3 | 9,536.5 | 9,309.5 | +28.3 (+0.3%) | 97.6% |

Spending is above the initial budget every year and below the final one every year, because EUR 129m to 387m of credits are added along the way. The final budget is a legal ceiling, so the initial budget is the real test. The total is close to plan. The gaps are in a few chapters:

| Chapter | 2025, against initial budget | 2019-2025 | Over budget | What is behind it |
|---|---|---|---|---|
| 941 Other taxes passed on | +72.1 | +206.5 | 7 years of 7 | Mostly the levy that shares property transfer duties between departments |
| 934 Health and social care | +35.3 | +183.3 | 6 of 7 | Grants and social benefits: child protection, disability |
| 936 Economic development | +23.6 | +170.5 | 5 of 7 | Tourist tax collected for the region and passed on |
| 943 Interest on debt | -9.6 | -45.8 | 0 of 7 | Not stated by the City; probably prudent assumptions |
| 940 Direct taxes passed on | -13.8 | -90.9 | 3 of 7 | EUR 107.7m of credits unused in 2025, reason not found |

Staff costs, 31% of spending, stay within 1% of the initial budget every year from 2020 to 2025.

![Variance by chapter and year](docs/variance_by_chapter.png)

Investment projects behave differently: 81% to 97% of the final budget is spent. Over seven years, urban planning and housing is EUR 371m under its initial budgets and transport EUR 241m over.

**2026 landing.** Operating spending of about EUR 9,330m, between 9,169m and 9,491m, for 9,529m of credits. The method applies last year's execution rate of each chapter to the amended budget. Tested on 2020 to 2025, it misses the total by EUR 39m on average, against 157m for "spending = budget" and 51m for "same overall rate as last year". The gain over that last rule comes from 2025 alone, and the method missed 2024 by 161m. The forecast is more likely too low than too high because of chapter 940: its 2026 credits (1,311.7m) were already cut below its 2025 spending (1,327.3m), yet the method still applies the low 2025 rate. If 940 spends all its credits, the forecast becomes EUR 9,429m.

![Credits added, actual spending and 2026 forecast](docs/landing.png)

**Recommendation.**

1. Budget chapter 941 from last year's spending. The 2026 initial budget (EUR 258.0m) is again below the 2025 actual (305.8m).
2. Budget social care on the number of people supported and the cost per person, and follow both every month.
3. Show money that only passes through, such as the regional tourist tax, on its own line. It hides the real trend: that line alone is +125.8m in 2024, more than the whole variance of the year.
4. Ask why chapter 940 left EUR 71.8m unused in 2024 and 107.7m in 2025 before the next budget.

## Deliverables

- [Budget control workbook](docs/budget_control.xlsx) (Excel): choice of year, variances in live formulas, alert thresholds, recurrence, 2026 landing with a column for corrections, management comments.
- [One-page note for a budget committee](docs/note_comite_budgetaire.md), in French.
- [Methodology](docs/methodology.md): data problems, checks and choices.

## Run it

Python 3.12.

```
python -m venv .venv
.venv\Scripts\activate          # Linux or macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m budget_variance run   # a few seconds, no download
pytest
```

`run` rebuilds every table in `reports/`, the charts and the workbook. `python -m budget_variance download` fetches the original documents again and rewrites `data/`, in about one minute.

## How it works

1. **Sources** (`download.py`, `extract.py`): open data files, and tables read in the PDF documents. Each table must add up to the totals printed on the page.
2. **SQL** (`sql/`, DuckDB): one table of initial budget, final budget and actual by chapter, then variances, contributors and recurrence. Seven quality checks stop the run if one fails. Spending matches the open data to the cent and the City's financial report within EUR 0.1m.
3. **Forecast** (`forecast.py`): four simple methods, each tested on past years only.
4. **Workbook** (`workbook.py`, openpyxl): a test recalculates every formula with a separate library and compares it with Python.

## Limits

- The open data holds the voted budget for 2019 only. The other years are read in PDF documents, whose layout may change.
- Budget and spending cannot be compared account by account: they are not published on the same accounts. The analysis stops at chapter, and nature by function.
- Seven years, including 2020 and its health crisis, are few. The range of the forecast is the largest past error, not a probability.
- In January, on the initial budget, no method is clearly better than the budget itself. On investment, the rate by chapter does no better than the overall rate.
- Causes come from the City's documents when they give one. I have no access to commitments or monthly spending, which a controller would use first.

Next steps: add revenue, and compare the forecast with the 2026 accounts once they are published (expected in mid-2027).

## Source and licence

City of Paris: [voted budgets](https://opendata.paris.fr/explore/dataset/budgets-votes-principaux-a-partir-de-2019-m57-ville-departement/) and [year-end accounts](https://opendata.paris.fr/explore/dataset/comptes-administratifs-budgets-principaux-a-partir-de-2019-m57-ville-departement/), Open Database License (ODbL), and budget documents published on paris.fr. The list of files and pages is in [`data/`](data/README.md). The code is under the MIT licence. This is a personal project, not a publication of the City.

## Résumé en français

Ce projet compare le budget voté et les dépenses réelles de la Ville de Paris de 2019 à 2025 (environ 9,3 Md€ de fonctionnement en 2025).
Chaque année, la dépense dépasse le budget primitif (de 0,3 % à 2,7 %) et reste sous le budget modifié.
Les dépassements qui reviennent viennent surtout des reversements de fiscalité et de l'action sociale ; la masse salariale est tenue à 1 % près.
L'atterrissage 2026 est estimé à 9 330 M€ (entre 9 169 et 9 491). Testée sur six ans, la méthode se trompe de 39 M€ en moyenne, contre 157 M€ si l'on suppose tout le budget dépensé.
Le classeur Excel contient les écarts en formules, les seuils d'alerte et les commentaires de gestion.

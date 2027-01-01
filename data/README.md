# Data

Everything here is rebuilt by `python -m budget_variance download`. Amounts are in euros.

| File | Content | Source |
|---|---|---|
| `open_data/actuals.csv` | Spending 2019 to 2024 by chapter, account and function | Open data, City of Paris |
| `open_data/voted_2019.csv` | Budget voted for 2019, same axes | Open data, City of Paris |
| `official/year_end_accounts.csv` | 2019 to 2025 by chapter: final budget, paid, accrued, carried forward, unused | Year-end accounts (*compte administratif*), PDF |
| `official/budgets.csv` | Initial budgets 2020 to 2026, and the 2026 budget after the November amendment | Budget documents, PDF |
| `official/cross_table.csv` | Operating spending by nature and function | Same PDF documents |
| `official/sources.csv` | Address of each PDF and the pages read | |
| `reference/` | Names of chapters and natures in French and English, management comments | Written for this project |

## Licences

- `open_data/` is an extract of two datasets of the City of Paris, [voted budgets](https://opendata.paris.fr/explore/dataset/budgets-votes-principaux-a-partir-de-2019-m57-ville-departement/) and [year-end accounts](https://opendata.paris.fr/explore/dataset/comptes-administratifs-budgets-principaux-a-partir-de-2019-m57-ville-departement/), under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/1-0/). The extract keeps the lines used here and renames the columns. It stays under the ODbL.
- `official/` holds figures copied from public administrative documents published on paris.fr. The PDF files themselves are not included.
- The MIT licence of the repository covers the code, not these files.

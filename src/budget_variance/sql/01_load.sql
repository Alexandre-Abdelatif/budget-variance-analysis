-- Load the files of data/. Codes such as 011 or 934-3 stay text.
CREATE TABLE chapters AS
SELECT * FROM read_csv(getvariable('data') || '/reference/chapters.csv', all_varchar = true);

CREATE TABLE natures AS
SELECT * FROM read_csv(getvariable('data') || '/reference/natures.csv', all_varchar = true);

CREATE TABLE accounts AS
SELECT
    year::INTEGER AS year, section, chapter,
    final_budget::DECIMAL(18, 2) AS final_budget,
    paid::DECIMAL(18, 2) AS paid,
    accrued::DECIMAL(18, 2) AS accrued,
    carried_forward::DECIMAL(18, 2) AS carried_forward,
    unused::DECIMAL(18, 2) AS unused
FROM read_csv(getvariable('data') || '/official/year_end_accounts.csv', all_varchar = true);

CREATE TABLE budgets AS
SELECT year::INTEGER AS year, stage, section, chapter, amount::DECIMAL(18, 2) AS amount
FROM read_csv(getvariable('data') || '/official/budgets.csv', all_varchar = true);

CREATE TABLE cross_table AS
SELECT year::INTEGER AS year, stage, nature, "function", amount::DECIMAL(18, 2) AS amount
FROM read_csv(getvariable('data') || '/official/cross_table.csv', all_varchar = true);

CREATE TABLE open_actuals AS
SELECT
    year::INTEGER AS year, section, chapter, account, account_name,
    "function", function_name, amount::DECIMAL(18, 2) AS amount
FROM read_csv(getvariable('data') || '/open_data/actuals.csv', all_varchar = true);

CREATE TABLE open_voted AS
SELECT
    year::INTEGER AS year, section, stage, chapter, account, account_name,
    "function", function_name, amount::DECIMAL(18, 2) AS amount
FROM read_csv(getvariable('data') || '/open_data/voted_2019.csv', all_varchar = true);

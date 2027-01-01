-- Variance = actual - budget. Above zero, the City spent more than planned.
CREATE TABLE yearly_totals AS
SELECT
    year, section,
    sum(initial_budget) AS initial_budget,
    sum(final_budget) AS final_budget,
    sum(actual) AS actual,
    sum(final_budget) - sum(initial_budget) AS added_during_year,
    sum(actual) - sum(initial_budget) AS variance_initial,
    sum(actual) - sum(final_budget) AS variance_final,
    round(100 * (sum(actual) / sum(initial_budget) - 1), 2) AS variance_initial_pct,
    round(100 * sum(actual) / sum(final_budget), 2) AS execution_rate_pct
FROM budget_lines
GROUP BY ALL
ORDER BY section DESC, year;

CREATE TABLE chapter_variance AS
SELECT
    year, section, chapter, name, initial_budget, final_budget, actual,
    actual - initial_budget AS variance_initial,
    round(100 * (actual / nullif(initial_budget, 0) - 1), 2) AS variance_initial_pct,
    actual - final_budget AS variance_final,
    round(100 * actual / nullif(final_budget, 0), 2) AS execution_rate_pct
FROM budget_lines
WHERE actual IS NOT NULL
ORDER BY year, section DESC, abs(variance_initial) DESC;

CREATE TABLE nature_variance AS
SELECT
    year, nature, natures.name,
    sum(amount) FILTER (stage = 'initial') AS initial_budget,
    sum(amount) FILTER (stage = 'actual') AS actual,
    sum(amount) FILTER (stage = 'actual') - sum(amount) FILTER (stage = 'initial')
        AS variance_initial,
    round(100 * (
        sum(amount) FILTER (stage = 'actual')
        / nullif(sum(amount) FILTER (stage = 'initial'), 0) - 1
    ), 2) AS variance_initial_pct
FROM cross_table
INNER JOIN natures USING (nature)
WHERE year BETWEEN 2020 AND 2025
GROUP BY ALL
ORDER BY year, nature;

-- Where nature and function meet: the smallest level that can be compared every year.
CREATE TABLE contributors AS
SELECT
    year, "function",
    -- Taxes, interest and other central items have no function of their own.
    CASE WHEN "function" = '0' THEN 'General services and central items' ELSE chapters.name END
        AS function_name,
    nature, natures.name AS nature_name,
    sum(amount) FILTER (stage = 'initial') AS initial_budget,
    sum(amount) FILTER (stage = 'actual') AS actual,
    sum(amount) FILTER (stage = 'actual') - sum(amount) FILTER (stage = 'initial')
        AS variance_initial
FROM cross_table
INNER JOIN natures USING (nature)
INNER JOIN chapters ON chapters.section = 'operating' AND chapters.chapter = '93' || "function"
WHERE year BETWEEN 2020 AND 2025
GROUP BY ALL
HAVING variance_initial <> 0
ORDER BY year, abs(variance_initial) DESC;

-- Is the variance recurrent? Same sign in at least six years out of seven.
CREATE TABLE recurrence AS
SELECT
    section, chapter, name,
    count(*) AS years,
    count(*) FILTER (variance_initial > 0) AS years_over,
    count(*) FILTER (variance_initial < 0) AS years_under,
    sum(variance_initial) AS cumulated_variance,
    round(100 * sum(variance_initial) / sum(initial_budget), 2) AS cumulated_variance_pct,
    min(execution_rate_pct) AS lowest_execution_rate_pct,
    CASE
        WHEN count(*) FILTER (variance_initial > 0) >= 6 THEN 'always over'
        WHEN count(*) FILTER (variance_initial < 0) >= 6 THEN 'always under'
        ELSE 'mixed'
    END AS pattern
FROM chapter_variance
WHERE initial_budget > 0
GROUP BY section, chapter, name
ORDER BY section DESC, cumulated_variance DESC;

-- 2019 is the only year with a voted budget by detailed function in the open data.
CREATE TABLE functions_2019 AS
WITH voted AS (
    SELECT
        "function", max(function_name) AS function_name,
        coalesce(sum(amount) FILTER (stage = 'initial'), 0) AS initial_budget
    FROM open_voted
    WHERE section = 'operating'
    GROUP BY "function"
),

spent AS (
    SELECT "function", max(function_name) AS function_name, sum(amount) AS actual
    FROM open_actuals
    WHERE section = 'operating' AND year = 2019
    GROUP BY "function"
)

SELECT
    "function", coalesce(spent.function_name, voted.function_name) AS official_name,
    coalesce(initial_budget, 0) AS initial_budget, coalesce(actual, 0) AS actual,
    coalesce(actual, 0) - coalesce(initial_budget, 0) AS variance_initial
FROM voted
FULL JOIN spent USING ("function")
ORDER BY abs(variance_initial) DESC;

-- Accounts that moved most from one year to the next, to look for causes.
CREATE TABLE account_changes AS
WITH yearly AS (
    SELECT year, chapter, account, max(account_name) AS account_name, sum(amount) AS amount
    FROM open_actuals
    WHERE section = 'operating'
    GROUP BY year, chapter, account
),

-- Every account in every year, so that one that disappears counts as a fall.
grid AS (
    SELECT years.year, keys.chapter, keys.account, keys.account_name
    FROM (SELECT DISTINCT year FROM yearly) AS years
    CROSS JOIN (
        SELECT chapter, account, max(account_name) AS account_name FROM yearly GROUP BY ALL
    ) AS keys
),

moves AS (
    SELECT
        grid.year, grid.chapter, grid.account, grid.account_name,
        coalesce(before.amount, 0) AS previous_year, coalesce(now.amount, 0) AS amount,
        coalesce(now.amount, 0) - coalesce(before.amount, 0) AS change
    FROM grid
    LEFT JOIN yearly AS now USING (year, chapter, account)
    LEFT JOIN yearly AS before
        ON before.year = grid.year - 1 AND before.chapter = grid.chapter
        AND before.account = grid.account
    WHERE grid.year > 2019
)

SELECT * FROM moves
QUALIFY row_number() OVER (PARTITION BY year ORDER BY abs(change) DESC, chapter, account) <= 10
ORDER BY year, abs(change) DESC;

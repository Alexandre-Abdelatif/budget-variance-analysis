-- One row per year, section and chapter: initial budget, final budget, actual spending.
-- Actual spending = invoices paid + accrued expenses (received in the year, invoiced later).
CREATE TABLE budget_lines AS
WITH initial AS (
    SELECT year, section, chapter, amount FROM budgets WHERE stage = 'initial'
    UNION ALL
    -- The 2019 budget document is not online: its amounts come from the open data file.
    SELECT year, section, chapter, sum(amount)
    FROM open_voted
    WHERE stage = 'initial'
    GROUP BY ALL
),

closed_or_amended AS (
    SELECT
        year, section, chapter, final_budget, paid + accrued AS actual,
        carried_forward, unused
    FROM accounts
    UNION ALL
    -- The running year: budget after the last amendment, no spending known yet.
    SELECT year, section, chapter, amount, NULL, NULL, NULL
    FROM budgets
    WHERE stage = 'amended'
)

SELECT
    year, section, chapter, chapters.name, chapters.official_name,
    coalesce(initial.amount, 0)::DECIMAL(18, 2) AS initial_budget,
    final_budget, actual, carried_forward, unused
FROM closed_or_amended
INNER JOIN chapters USING (section, chapter)
LEFT JOIN initial USING (year, section, chapter)
ORDER BY year, section, chapter;

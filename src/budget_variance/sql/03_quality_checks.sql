-- Each check counts the rows that break a rule. The run stops if one of them is not zero.
CREATE TABLE checks AS
SELECT 1 AS number, 'One row per year, section and chapter' AS rule, (
    SELECT count(*) FROM (
        SELECT 1 FROM budget_lines GROUP BY year, section, chapter HAVING count(*) > 1
    )
) AS failures
UNION ALL
SELECT 2, 'No chapter missing in any year', (
    SELECT (SELECT count(*) FROM chapters) * (SELECT count(DISTINCT year) FROM budget_lines)
        - (SELECT count(*) FROM budget_lines)
)
UNION ALL
SELECT 3, 'Final budget = paid + accrued + carried forward + unused', (
    SELECT count(*) FROM accounts
    WHERE final_budget <> paid + accrued + carried_forward + unused
)
UNION ALL
SELECT 4, 'Official accounts = open data file, by chapter, 2019 to 2024, to the cent', (
    SELECT count(*)
    FROM (SELECT * FROM budget_lines WHERE year BETWEEN 2019 AND 2024) AS official
    LEFT JOIN (
        SELECT year, section, chapter, sum(amount) AS amount FROM open_actuals GROUP BY ALL
    ) AS open_data USING (year, section, chapter)
    WHERE official.actual <> coalesce(open_data.amount, 0)
)
UNION ALL
SELECT 5, 'Spending by nature = spending by chapter, by function', (
    SELECT count(*)
    FROM (
        SELECT
            year,
            -- 94x has no function of its own: the cross table puts it in function 0.
            CASE WHEN chapter LIKE '94%' THEN '0' ELSE substr(chapter, 3) END AS "function",
            sum(actual) AS amount
        FROM budget_lines
        WHERE section = 'operating' AND actual IS NOT NULL
        GROUP BY ALL
    ) AS by_chapter
    FULL JOIN (
        SELECT year, "function", sum(amount) AS amount
        FROM cross_table WHERE stage = 'actual' GROUP BY ALL
    ) AS by_nature USING (year, "function")
    WHERE by_chapter.amount IS DISTINCT FROM by_nature.amount
)
UNION ALL
SELECT 6, 'Initial budget by nature = initial budget by chapter, by function', (
    SELECT count(*)
    FROM (
        SELECT
            year,
            CASE WHEN chapter LIKE '94%' THEN '0' ELSE substr(chapter, 3) END AS "function",
            sum(initial_budget) AS amount
        FROM budget_lines
        WHERE section = 'operating' AND year >= 2020
        GROUP BY ALL
    ) AS by_chapter
    FULL JOIN (
        SELECT year, "function", sum(amount) AS amount
        FROM cross_table WHERE stage = 'initial' GROUP BY ALL
    ) AS by_nature USING (year, "function")
    WHERE by_chapter.amount IS DISTINCT FROM by_nature.amount
)
UNION ALL
-- The City's financial report publishes operating spending without two amounts that only pass
-- through its accounts: the regional tourist tax and a deferred rent (EUR million).
SELECT 7, 'Operating total = published financial report, 2024 and 2025', (
    SELECT count(*)
    FROM (VALUES (2024, 9214.7, 150.9, 11.7), (2025, 9273.1, 24.8, 11.7))
        AS report (year, published, tourist_tax, rent)
    INNER JOIN (
        SELECT year, sum(actual) / 1e6 AS actual
        FROM budget_lines WHERE section = 'operating' GROUP BY year
    ) USING (year)
    WHERE abs(actual - tourist_tax - rent - published) > 0.1
);

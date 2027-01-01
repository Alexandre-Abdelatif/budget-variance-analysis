"""Year-end landing: what will be spent out of the credits voted, tested on past years."""

from collections import defaultdict
from statistics import mean

Amounts = dict[str, float]

METHODS = {
    "budget": "Spending = budget",
    "overall rate": "Budget x last year's overall execution rate",
    "chapter rate": "Budget x last year's execution rate of each chapter",
    "average chapter rate": "Budget x average past execution rate of each chapter",
}
CHOSEN = "chapter rate"


def rate(actual: float, budget: float) -> float:
    """Execution rate. A chapter with no budget is taken as fully spent."""
    return actual / budget if budget else 1.0


def forecast(
    method: str, budget: Amounts, past_budgets: list[Amounts], past_actuals: list[Amounts]
) -> Amounts:
    """Forecast of each chapter. The past lists go from the oldest year to last year."""
    if method == "budget":
        return dict(budget)
    if method == "overall rate":
        overall = rate(sum(past_actuals[-1].values()), sum(past_budgets[-1].values()))
        return {chapter: amount * overall for chapter, amount in budget.items()}
    if method == "chapter rate":
        past_budgets, past_actuals = past_budgets[-1:], past_actuals[-1:]
    elif method != "average chapter rate":
        raise ValueError(f"Unknown method: {method}")
    years = list(zip(past_actuals, past_budgets, strict=True))
    return {
        chapter: amount * mean(rate(actual[chapter], voted[chapter]) for actual, voted in years)
        for chapter, amount in budget.items()
    }


def by_year(rows: list[dict], column: str) -> dict[int, Amounts]:
    """Turn rows into {year: {chapter: amount}}, without the years where the amount is unknown."""
    result: dict[int, Amounts] = defaultdict(dict)
    for row in rows:
        if row[column] is not None:
            result[row["year"]][row["chapter"]] = float(row[column])
    return dict(result)


def backtest(rows: list[dict], basis: str) -> list[dict]:
    """Forecast each closed year from the years before it only, then measure the error.

    `basis` is the budget the rates apply to: `initial_budget` (known in January) or
    `final_budget` (known after the last amendment, in November or December).
    """
    budgets, actuals = by_year(rows, basis), by_year(rows, "actual")
    years = sorted(actuals)
    results = []
    for index, year in enumerate(years[1:], start=1):
        past = years[:index]
        actual = actuals[year]
        for method in METHODS:
            estimate = forecast(
                method, budgets[year], [budgets[y] for y in past], [actuals[y] for y in past]
            )
            results.append(
                {
                    "basis": basis,
                    "year": year,
                    "method": method,
                    "forecast": round(sum(estimate.values()), 2),
                    "actual": round(sum(actual.values()), 2),
                    "error": round(sum(estimate.values()) - sum(actual.values()), 2),
                    # Errors of opposite sign do not cancel here.
                    "chapter_errors": round(sum(abs(estimate[c] - actual[c]) for c in actual), 2),
                }
            )
    return results


def summarise(results: list[dict]) -> list[dict]:
    """Average absolute error of each method over the years tested."""
    groups = defaultdict(list)
    for row in results:
        groups[row["section"], row["basis"], row["method"]].append(row)
    return [
        {
            "section": section,
            "basis": basis,
            "method": method,
            "years": len(rows),
            "mean_absolute_error": round(mean(abs(r["error"]) for r in rows), 2),
            "mean_chapter_errors": round(mean(r["chapter_errors"] for r in rows), 2),
            "lowest_error": min(r["error"] for r in rows),
            "highest_error": max(r["error"] for r in rows),
        }
        for (section, basis, method), rows in groups.items()
    ]


def landing(rows: list[dict], year: int) -> list[dict]:
    """Forecast of the running year, chapter by chapter, with every method."""
    budgets, actuals = by_year(rows, "final_budget"), by_year(rows, "actual")
    past = sorted(actuals)
    estimates = {
        method: forecast(
            method, budgets[year], [budgets[y] for y in past], [actuals[y] for y in past]
        )
        for method in METHODS
    }
    return [
        {
            "year": year,
            "section": row["section"],
            "chapter": row["chapter"],
            "name": row["name"],
            "initial_budget": float(row["initial_budget"]),
            "final_budget": float(row["final_budget"]),
            **{
                method.replace(" ", "_"): round(estimates[method][row["chapter"]], 2)
                for method in METHODS
                if method != "budget"
            },
        }
        for row in rows
        if row["year"] == year
    ]

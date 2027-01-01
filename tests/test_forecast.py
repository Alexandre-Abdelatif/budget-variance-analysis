import pytest

from budget_variance.forecast import METHODS, backtest, forecast, summarise
from budget_variance.pipeline import landing_range

PAST_BUDGETS = [{"a": 100.0, "b": 100.0}, {"a": 100.0, "b": 300.0}]
PAST_ACTUALS = [{"a": 80.0, "b": 100.0}, {"a": 90.0, "b": 150.0}]
BUDGET = {"a": 200.0, "b": 200.0}


@pytest.mark.parametrize(
    ("method", "expected"),
    [
        ("budget", {"a": 200, "b": 200}),
        ("overall rate", {"a": 120, "b": 120}),
        ("chapter rate", {"a": 180, "b": 100}),
        ("average chapter rate", {"a": 170, "b": 150}),
    ],
)
def test_methods_by_hand(method, expected):
    assert forecast(method, BUDGET, PAST_BUDGETS, PAST_ACTUALS) == pytest.approx(expected)


def make_rows(last_actual: float) -> list[dict]:
    values = {2001: (100, 90), 2002: (100, 80), 2003: (100, last_actual)}
    return [
        {"year": year, "chapter": "a", "final_budget": budget, "actual": actual}
        for year, (budget, actual) in values.items()
    ]


def test_backtest_never_uses_the_year_it_forecasts():
    def of_2003(last: float) -> list[float]:
        rows = backtest(make_rows(last), "final_budget")
        return [r["forecast"] for r in rows if r["year"] == 2003]

    assert of_2003(70) == of_2003(10) == pytest.approx([100, 80, 80, 85])


def test_error_is_forecast_minus_actual():
    rows = backtest(make_rows(70), "final_budget")
    score = summarise([{"section": "s", **r} for r in rows if r["method"] == "chapter rate"])[0]
    assert (score["years"], score["mean_absolute_error"]) == (2, 10)


def test_published_conclusions_still_hold(results):
    """The README says which reference the forecast beats, and which it does not."""
    scores = {
        (r["section"], r["basis"], r["method"]): r["mean_absolute_error"]
        for r in results["backtest_summary"]
    }
    assert len(scores) == 4 * len(METHODS)
    operating = {m: scores["operating", "final_budget", m] for m in METHODS}
    assert operating["chapter rate"] == min(operating.values())
    investment = {m: scores["investment", "final_budget", m] for m in METHODS}
    assert investment["chapter rate"] > investment["overall rate"]


def test_range_never_exceeds_the_credits(results):
    for section in ("operating", "investment"):
        landing = landing_range(results, section)
        assert landing["low"] < landing["forecast"] < landing["high"] <= landing["final_budget"]

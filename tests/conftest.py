from pathlib import Path

import pytest

from budget_variance.pipeline import analyse

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def root() -> Path:
    return ROOT


@pytest.fixture(scope="session")
def results() -> dict:
    return analyse(ROOT / "data")

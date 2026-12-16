"""Every row of the in-app Engineering Validation page is also a pytest test (single source of truth)."""
import pytest

from engine.validation import run_all

ROWS = run_all()


@pytest.mark.parametrize("row", ROWS, ids=[r["name"] for r in ROWS])
def test_validation_row(row):
    assert row["passed"], f"{row['name']}: expected {row['expected']}, got {row['calculated']} — {row['explanation']}"

"""Test code for rent_trend.py."""

import sys
import numpy as np
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "seattle-renting-dashboard"))
from rent_trend import get_rent_trend, index_rent_trend, plot_rent_trend

def test_trend_plotting():
    """
    Test that the rent trend plotting function produces a Plotly figure with the expected elements.

    author: ShuhuaXu
    reviewer: DonaldUW
    category: smoke test
    """
    zip_code = "98105"
    trend = [("2026-01-31", 2000), ("2026-02-28", 2100), ("2026-03-31", 2200)]

    fig = plot_rent_trend(trend, zip_code, indexed=False)
    # The figure has one trace
    assert len(fig.data) == 1
    # The length of y values matches the trend length
    assert len(fig.data[0].y) == len(trend)
    # lines and markers are plotted
    assert fig.data[0].mode == "lines+markers"

def test_indexing():
    """
    Test that indexing works correctly and produces expected values.

    author: ShuhuaXu
    reviewer: DonaldUW
    category: one-shot test
    """
    trend = [("2026-01-31", 2000), ("2026-02-28", 2100), ("2026-03-31", 2200)]

    indexed_trend = index_rent_trend(trend)
    # the indexing is correct
    numbers = np.array([rent for _, rent in indexed_trend])
    assert np.allclose(numbers, [100, 105, 110])

@pytest.mark.parametrize(
    "zip_code, months, expected_error, message",
    [
        (None, 12, KeyError, "ZIP code None was not found"),           # Invalid ZIP code
        ("98105", -1, ValueError, "months must be a positive integer"),           # Below min months
    ],
)
def test_invalid_inputs_for_trend(zip_code, months, expected_error, message):
    """
    Test that get_rent_trend raises appropriate errors for invalid inputs.

    author: ShuhuaXu
    reviewer: DonaldUW
    category: edge test
    """
    data = {
        "dates": ["2026-01-31"],
        "locations": [{"zip": "98105", "rents": [2000]}],
    }
    with pytest.raises(expected_error) as exc_info:
        get_rent_trend(data, zip_code, months)
    assert exc_info.value.args[0] == message

@pytest.mark.parametrize("scale", [0.5, 2, 10])
def test_indexing_scale_invariance(scale):
    """
    Test that indexing is scale-invariant.

    author: ShuhuaXu
    reviewer: DonaldUW
    category: pattern test
    """
    trend1 = [("2026-01-31", 2000), ("2026-02-28", 2100), ("2026-03-31", 2200)]
    trend2 = [(date, rent * scale) for date, rent in trend1]
    indexed1 = index_rent_trend(trend1)
    indexed2 = index_rent_trend(trend2)
    # The indexed trends should be the same
    assert all(np.isclose(rent1, rent2) for (_, rent1), (_, rent2) in zip(indexed1, indexed2))
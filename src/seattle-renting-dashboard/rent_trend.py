"""Test code for rent_trend.py."""

import argparse
import json
from pathlib import Path

import plotly.graph_objects as go

DATA_PATH = Path(__file__).with_name("data") / "zori_seattle.json"


def load_rent_data(path=DATA_PATH):
    """Load the bundled dashboard data or a compatible JSON fixture."""
    with Path(path).open(encoding="utf-8") as source:
        return json.load(source)


def get_rent_trend(data, zip_code, months=12):
    """Return (date, rent) pairs for the last N dataset months.

    ZIP codes are strings. The window includes missing months as None.
    A window larger than the dataset returns the full history.
    """
    if type(months) is not int or months < 1:
        raise ValueError("months must be a positive integer")

    for location in data["locations"]:
        if location["zip"] == zip_code:
            dates = data["dates"][-months:]
            rents = location["rents"][-months:]
            return list(zip(dates, rents, strict=True))

    raise KeyError(f"ZIP code {zip_code} was not found")


def index_rent_trend(trend):
    """Set the first observed rent to 100 and express later rents relative to it."""
    baseline = next((rent for _, rent in trend if rent is not None), None)
    if baseline is None or baseline <= 0:
        raise ValueError("An indexed trend needs a positive starting rent")

    return [
        (date, None if rent is None else rent / baseline * 100)
        for date, rent in trend
    ]


def plot_rent_trend(trend, zip_code, *, indexed=False):
    """Return a Plotly figure with gaps where rent observations are missing."""
    if indexed:
        trend = index_rent_trend(trend)

    figure = go.Figure(
        go.Scatter(
            x=[date for date, _ in trend],
            y=[rent for _, rent in trend],
            mode="lines+markers",
            connectgaps=False,
        )
    )
    figure.update_layout(
        title=f"Monthly rent trend for ZIP {zip_code}",
        xaxis_title="Month",
        yaxis_title="Rent index (start = 100)" if indexed else "ZORI (USD)",
        xaxis_type="date",
        yaxis_tickprefix="" if indexed else "$",
    )
    return figure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip_code", help="Five-digit ZIP code, e.g. 98105")
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--output", type=Path, default=Path("rent_trend.html"))
    parser.add_argument("--indexed", action="store_true", help="Set the starting rent to 100")
    args = parser.parse_args()

    data = load_rent_data()
    try:
        trend = get_rent_trend(data, args.zip_code, args.months)
        figure = plot_rent_trend(trend, args.zip_code, indexed=args.indexed)
    except (KeyError, ValueError) as error:
        parser.error(error.args[0])

    figure.write_html(args.output)
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()

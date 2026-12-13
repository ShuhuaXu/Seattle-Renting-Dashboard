"""Calculate and draw rent changes over time."""

import argparse
import json
from datetime import date
from pathlib import Path
from statistics import median
from sysconfig import get_path

import plotly.graph_objects as go

# This folder holds the rent data made by refresh_data.py.
_CHECKOUT_DATA = Path(__file__).resolve().parents[2] / "data"
_INSTALLED_DATA = Path(get_path("data")) / "share" / "seattle-renting-dashboard"
DATA_PATH = (
    _CHECKOUT_DATA
    if (_CHECKOUT_DATA / "zori_seattle.json").is_file()
    else _INSTALLED_DATA
) / "zori_seattle.json"
MONTHLY_YOY = "Monthly YoY change (%)"


# These helpers make dates and prices easy to read.
def month_label(value):
    """Format a date as a short month and year.

    Args:
        value: ISO date string, e.g. "2026-09-30".

    Returns:
        str such as "Sep 2026".

    Raises:
        ValueError: Invalid ISO date.
    """
    # Stored dates use YYYY-MM-DD, which date.fromisoformat understands.
    return date.fromisoformat(value).strftime("%b %Y")


def dollars(value):
    """Format rent as whole dollars.

    Args:
        value: int, float, or None. Rent in $.

    Returns:
        str such as "$1,800", or "No data" for None.
    """
    # Missing rents need a label instead of a dollar amount.
    return "No data" if value is None else f"${value:,.0f}"


def load_rent_data(path=DATA_PATH):
    """Read ZIP-level rent data from JSON.

    Args:
        path: str or Path. Defaults to the bundled dataset.

    Returns:
        dict with dates, locations, and source metadata. Each ZIP record's
        rents[i] is the rent in $ for dates[i], or None.

    Raises:
        OSError: File cannot be read.
        ValueError: Invalid JSON.
    """
    # UTF-8 keeps city names and punctuation safe.
    with Path(path).open(encoding="utf-8") as source:
        return json.load(source)


def get_rent_trend(data, zip_code, months=12):
    """Return the latest rent history for one ZIP.

    Args:
        data: dict with ISO dates and locations containing zip and rents.
            Each rents[i] is the rent in $ for dates[i], or None.
        zip_code: str, with leading zeros preserved.
        months: Positive int.

    Returns:
        List of (date, rent) pairs, oldest first. Short histories are returned in full.

    Raises:
        ValueError: Invalid month count.
        KeyError: Missing ZIP or required key.

    Examples:
        >>> data = {"dates": ["2026-02-28", "2026-03-31"],
        ...         "locations": [{"zip": "98103", "rents": [None, 1900.0]}]}
        >>> get_rent_trend(data, "98103", months=1)
        [('2026-03-31', 1900.0)]
    """
    # Booleans and decimal values should not count as month numbers.
    if type(months) is not int or months < 1:
        raise ValueError("months must be a positive integer")

    # Search the small location list for the requested ZIP.
    for location in data["locations"]:
        if location["zip"] == zip_code:
            dates = data["dates"][-months:]
            rents = location["rents"][-months:]
            return list(zip(dates, rents))

    raise KeyError(f"ZIP code {zip_code} was not found")


def index_rent_trend(trend):
    """Set the first observed rent to 100 and scale the rest.

    Args:
        trend: Sequence of (ISO date, rent in $ or None) pairs.

    Returns:
        List of (date, index) pairs. Missing values stay None.

    Raises:
        ValueError: The first observed rent is absent or nonpositive.
    """
    # Use the first known rent, even if the history starts with blanks.
    baseline = next((rent for _, rent in trend if rent is not None), None)
    if baseline is None or baseline <= 0:
        raise ValueError("An indexed trend needs a positive starting rent")

    # Keep missing months as gaps in the final chart.
    return [
        (date, None if rent is None else rent / baseline * 100) for date, rent in trend
    ]


def plot_rent_trend(trend, zip_code, indexed=False):
    """Plot one ZIP's rent by month. Missing rents leave gaps.

    The x-axis shows months. The y-axis shows rent in $ or an index that
    starts at 100 for the first recorded rent.

    Args:
        trend: Sequence of (ISO date, rent in $ or None) pairs.
        zip_code: ZIP string for the chart title.
        indexed: bool. Use an index starting at 100 instead of rent in $.

    Returns:
        Plotly Figure.

    Raises:
        ValueError: Indexed mode needs a positive first recorded rent.
    """
    # Indexing is optional because some users want real dollar values.
    if indexed:
        trend = index_rent_trend(trend)

    # Plotly keeps dates and rents paired in one line trace.
    figure = go.Figure(
        go.Scatter(
            x=[date for date, _ in trend],
            y=[rent for _, rent in trend],
            mode="lines+markers",
            connectgaps=False,
        )
    )
    # Axis labels change when the chart shows an index instead of dollars.
    figure.update_layout(
        title=f"Monthly rent trend for ZIP {zip_code}",
        xaxis_title="Month",
        yaxis_title="Rent index (start = 100)" if indexed else "ZORI (USD)",
        xaxis_type="date",
        yaxis_tickprefix="" if indexed else "$",
    )
    return figure


# These helpers compare several ZIP codes on one chart.
def annual_change(rents, month):
    """Compare a month's rent with the same month one year earlier.

    Args:
        rents: Sequence of monthly rents in $ or None, oldest first.
        month: Zero-based month index.

    Returns:
        float, e.g. 10.0 for +10%, or None if data is missing or the prior rent is zero.
    """
    # A year-over-year change needs rents in both months and a nonzero prior rent.
    if month < 12 or rents[month] is None or not rents[month - 12]:
        return None
    return (rents[month] / rents[month - 12] - 1) * 100


def make_trend(locations, dates, selected_zips, month, span, metric):
    """Plot monthly rent trends for selected ZIPs or a regional median.

    The x-axis shows months. Each line shows rent in $, change from the same
    month last year (%), or rent indexed to 100 at its first observed month.
    For example, $1,800 followed by $1,980 plots as 100 and 110 in indexed mode.

    Args:
        locations: Dict keyed by ZIP or series ID. Each record has rents in $
            or None, plus a display label or city.
        dates: ISO dates. dates[i] is the month for rents[i].
        selected_zips: Keys in locations to plot, one line per key.
        month: Index in dates of the last month shown.
        span: Maximum months shown, including the last month.
        metric: Rent ($), Monthly YoY change, Annual change (%), or Indexed (100).

    Returns:
        Plotly Figure. Missing values leave gaps. Lines with no values are omitted.
    """
    # Build a shared date window for all lines.
    figure = go.Figure()
    # Include the selected end month in the date window.
    stop = month + 1
    start = max(0, stop - span)
    chart_dates = dates[start:stop]
    indexed = metric == "Indexed (100)"
    is_yoy = metric in {MONTHLY_YOY, "Annual change (%)"}
    # Turn each ZIP's monthly rents into the values for one line.
    for zip_code in selected_zips:
        location = locations[zip_code]
        rents = location["rents"]
        values = (
            [annual_change(rents, i) for i in range(start, stop)]
            if is_yoy else rents[start:stop]
        )
        observations = [value for value in values if value is not None]
        if not observations or (indexed and observations[0] <= 0):
            continue
        if indexed:
            values = [value for _, value in index_rent_trend(list(zip(chart_dates, values)))]
        figure.add_trace(
            go.Scatter(
                x=chart_dates,
                y=values,
                name=location.get("label") or f"{zip_code} · {location['city']}",
                mode="lines+markers"
                if len(observations) == 1
                else "lines",
                connectgaps=False,
            )
        )
    # Format the y-axis as dollars, percentages, or index values.
    figure.update_layout(
        height=370,
        margin={"l": 12, "r": 16, "t": 36, "b": 12},
        colorway=["#126388", "#087b6a", "#7245a0", "#ad4d36", "#2b518c", "#9b660e"],
        hovermode="x unified",
        xaxis={"type": "date", "showgrid": False},
        yaxis={
            "title": MONTHLY_YOY if is_yoy else metric,
            "tickprefix": "$" if metric == "Rent ($)" else "",
            "ticksuffix": "%" if is_yoy else "",
            "gridcolor": "#e4ebef",
        },
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom"},
    )
    return figure


def snapshot_comparison(locations, selected_zips, month):
    """Compare each ZIP with the cheapest selected rent that month.

    Args:
        locations: Dict keyed by ZIP, with city and rents.
        selected_zips: ZIP strings in display order.
        month: Index of the month to compare.

    Returns:
        Rows with ZIP, city, monthly rent, monthly difference, and annualized
        difference (12 × rounded monthly difference). Missing rents stay None.
    """
    # Use the lowest known rent among the selected ZIPs as the comparison price.
    selected_rents = [(code, locations[code]["rents"][month]) for code in selected_zips]
    cheapest = min((rent for _, rent in selected_rents if rent is not None), default=None)

    # Show the monthly gap and what it adds up to over 12 months.
    rows = []
    for code, rent in selected_rents:
        difference = None if rent is None else round(rent - cheapest, 2)
        annualized = None if difference is None else round(12 * difference, 2)
        rows.append({
            "ZIP": code,
            "City": locations[code]["city"],
            "Monthly rent": rent,
            "Monthly difference": difference,
            "Annualized difference": annualized,
        })
    return rows


def show_metric_info():
    """Explain the trend chart metrics in a popover."""
    import streamlit as st

    # A popover keeps the explanation nearby without taking much space.
    with st.popover(
        "ⓘ", type="tertiary", help="About these metrics", key="rent_metric_info"
    ):
        st.markdown("""
- **Rent ($):** Typical monthly rent. With no ZIPs selected, the chart shows the median across matching ZIPs.
- **Monthly YoY change:** How much rent changed compared with the same month one year earlier.
- **Indexed (100):** Starts each line at 100 so you can compare relative changes.
""")


def show_rent_trends(regional, dates, start, month, budget, *, compare_zips):
    """Render the trends and selected-ZIP comparison.

    With ZIPs selected, draw one line per ZIP and show a comparison table.
    Otherwise, plot the median of available ZIP rents for each month. On the
    dollar chart, a dashed line shows the budget when one is set.

    Args:
        regional: List of ZIP records with zip, city, and rents.
        dates: List of ISO month-end dates.
        start: Index in dates of the first month on the trend chart.
        month: Index in dates marked on the chart and used in the comparison.
        budget: int in $ or None.
        compare_zips: bool. Plot ZIPs individually instead of the regional median.
    """
    import streamlit as st

    # Let the user choose what the trend chart measures.
    heading, metric_control = st.columns([1, 1], vertical_alignment="center")
    with heading.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.subheader("Rent trends", width="content")
        show_metric_info()
    metric = metric_control.selectbox(
        "Trend metric",
        ["Rent ($)", MONTHLY_YOY, "Indexed (100)"],
        label_visibility="collapsed",
    )
    # Draw separate lines for selected ZIPs or one line for the regional median.
    if compare_zips:
        locations = {location["zip"]: location for location in regional}
    else:
        periods = zip(*(location["rents"] for location in regional))
        rents = []
        for period in periods:
            values = [value for value in period if value is not None]
            rents.append(median(values) if values else None)
        locations = (
            {"median": {"label": "Median ZIP rent", "rents": rents}} if rents else {}
        )

    # Plot through the latest month and mark the selected month if it differs.
    end = len(dates) - 1
    chart = make_trend(locations, dates, locations, end, end - start + 1, metric)
    if chart.data:
        if budget is not None and metric == "Rent ($)":
            chart.add_hline(
                y=budget,
                line_dash="dash",
                line_color="#536578",
                annotation_text="Budget",
                annotation_position="top right",
            )
        if month != end:
            chart.add_vline(x=dates[month], line_dash="dot", line_color="#536578")
        st.plotly_chart(chart, width="stretch")
    else:
        st.info("No observations are available for this metric and date range.")

    # Show the comparison table only for explicitly selected ZIPs.
    if not compare_zips or not locations:
        return
    with st.expander("Rent comparison"):
        st.markdown(f"**Monthly rent comparison · {month_label(dates[month])}**")
        st.dataframe(
            snapshot_comparison(locations, locations, month),
            hide_index=True,
            column_config={
                column: st.column_config.NumberColumn(format="dollar")
                for column in (
                    "Monthly rent",
                    "Monthly difference",
                    "Annualized difference",
                )
            },
        )


def main():
    """Save a ZIP's rent chart as HTML using CLI arguments.

    Use --months to choose the history length, --indexed to start at 100,
    and --output to set the HTML path.
    """
    # Read the ZIP, time range, and output options for the standalone chart.
    parser = argparse.ArgumentParser()
    parser.add_argument("zip_code", help="Five-digit ZIP code, e.g. 98105")
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--output", type=Path, default=Path("rent_trend.html"))
    parser.add_argument(
        "--indexed", action="store_true", help="Set the starting rent to 100"
    )
    args = parser.parse_args()

    # Reuse the same calculations as the dashboard.
    data = load_rent_data()
    trend = get_rent_trend(data, args.zip_code, args.months)
    figure = plot_rent_trend(trend, args.zip_code, indexed=args.indexed)

    # HTML keeps the Plotly chart interactive outside Streamlit.
    figure.write_html(args.output)
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()

"""Calculate and draw rent changes over time."""

import argparse
import json
from datetime import date
from pathlib import Path
from statistics import median, pstdev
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
    """Write a saved date as a short month and year."""
    # Stored dates use YYYY-MM-DD, which date.fromisoformat understands.
    return date.fromisoformat(value).strftime("%b %Y")


def dollars(value):
    """Write a rent value as dollars."""
    # Missing rents need a label instead of a dollar amount.
    return "No data" if value is None else f"${value:,.0f}"


def load_rent_data(path=DATA_PATH):
    """Read rent data from a JSON file."""
    # UTF-8 keeps city names and punctuation safe.
    with Path(path).open(encoding="utf-8") as source:
        return json.load(source)


def get_rent_trend(data, zip_code, months=12):
    """Return recent dates and rents for one ZIP code.

    ZIP codes are strings. The window includes missing months as None.
    A window larger than the dataset returns the full history.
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
    """Compare every rent with a starting value of 100."""
    # Use the first known rent, even if the history starts with blanks.
    baseline = next((rent for _, rent in trend if rent is not None), None)
    if baseline is None or baseline <= 0:
        raise ValueError("An indexed trend needs a positive starting rent")

    # Keep missing months as gaps in the final chart.
    return [
        (date, None if rent is None else rent / baseline * 100) for date, rent in trend
    ]


def plot_rent_trend(trend, zip_code, indexed=False):
    """Draw one ZIP code's rent history."""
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
    """Calculate the rent change from one year earlier."""
    # A yearly comparison needs both the current rent and last year's rent.
    if month < 12 or rents[month] is None or not rents[month - 12]:
        return None
    return (rents[month] / rents[month - 12] - 1) * 100


def make_trend(locations, dates, selected_zips, month, span, metric):
    """Draw rent histories for several ZIP codes."""
    # Start with an empty chart and add one line per ZIP.
    figure = go.Figure()
    start = max(0, month + 1 - span)
    is_yoy = metric in {MONTHLY_YOY, "Annual change (%)"}
    for zip_code in selected_zips:
        # Read only the dates that belong in the selected time window.
        location = locations[zip_code]
        rents = location["rents"]
        trend = list(zip(dates[start : month + 1], rents[start : month + 1]))
        # Year-over-year mode replaces rents with percent changes.
        if is_yoy:
            trend = [
                (dates[i], annual_change(rents, i)) for i in range(start, month + 1)
            ]
        # Indexed mode makes differently priced ZIP codes easy to compare.
        if metric == "Indexed (100)":
            first_rent = next((rent for _, rent in trend if rent is not None), None)
            if first_rent is None or first_rent <= 0:
                continue
            trend = index_rent_trend(trend)
        # Do not add an empty line to the legend.
        if not any(value is not None for _, value in trend):
            continue
        figure.add_trace(
            go.Scatter(
                x=[day for day, _ in trend],
                y=[value for _, value in trend],
                name=location.get("label") or f"{zip_code} · {location['city']}",
                mode="lines+markers"
                if sum(value is not None for _, value in trend) == 1
                else "lines",
                connectgaps=False,
            )
        )
    # All lines share the same clean chart layout.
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
    """Compare rents for one month with the cheapest ZIP code."""
    # Ignore missing rents when finding the cheapest ZIP.
    cheapest = min(
        (
            rent
            for code in selected_zips
            if (rent := locations[code]["rents"][month]) is not None
        ),
        default=None,
    )
    # Build one easy-to-read comparison row per ZIP.
    rows = []
    for code in selected_zips:
        location = locations[code]
        rent = location["rents"][month]
        difference = None if rent is None else round(rent - cheapest, 2)
        rows.append(
            {
                "ZIP": code,
                "City": location["city"],
                "Monthly rent": rent,
                "Monthly difference": difference,
                "Annualized difference": None
                if difference is None
                else round(12 * difference, 2),
            }
        )
    return rows


def period_statistics(locations, dates, selected_zips, start, end):
    """Summarize how rents changed during a time period."""
    # Each ZIP receives its own summary row.
    rows = []
    for code in selected_zips:
        rents = locations[code]["rents"][start : end + 1]
        # Growth needs a rent at both the start and the end.
        growth = None
        if start < end and rents[0] and rents[-1] is not None:
            growth = (rents[-1] / rents[0] - 1) * 100

        # Monthly changes only use two neighboring months.
        # Pair each rent with the rent from the month before it.
        changes = [
            ((after / before - 1) * 100, dates[start + offset])
            for offset, (before, after) in enumerate(zip(rents, rents[1:]), start=1)
            if before and after is not None
        ]
        # The largest move may be either an increase or a decrease.
        largest, largest_month = max(
            changes, key=lambda item: abs(item[0]), default=(None, None)
        )
        rows.append(
            {
                "ZIP": code,
                "City": locations[code]["city"],
                "Period growth (%)": growth,
                "Monthly volatility (pp)": pstdev(change for change, _ in changes)
                if len(changes) >= 2
                else None,
                "Largest monthly move (%)": largest,
                "Month of largest move": largest_month,
                "Observed months": sum(rent is not None for rent in rents),
            }
        )
    # ZIP codes with known growth appear before incomplete rows.
    return sorted(
        rows,
        key=lambda row: (
            row["Period growth (%)"] is None,
            -(row["Period growth (%)"] or 0),
        ),
    )


def show_metric_info():
    """Explain the choices shown above the rent chart."""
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
    """Show rent changes for selected ZIP codes or the whole region."""
    import streamlit as st

    # The heading and metric menu share one row.
    heading, metric_control = st.columns([1, 1], vertical_alignment="center")
    with heading.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.subheader("Rent trends", width="content")
        show_metric_info()
    metric = metric_control.selectbox(
        "Trend metric",
        ["Rent ($)", MONTHLY_YOY, "Indexed (100)"],
        label_visibility="collapsed",
    )
    # Selected ZIP codes get separate lines.
    if compare_zips:
        locations = {location["zip"]: location for location in regional}
    else:
        # With no selection, show the middle rent across the whole region.
        periods = zip(*(location["rents"] for location in regional))
        rents = []
        for period in periods:
            values = [value for value in period if value is not None]
            rents.append(median(values) if values else None)
        locations = (
            {"median": {"label": "Median ZIP rent", "rents": rents}} if rents else {}
        )

    end = len(dates) - 1
    chart = make_trend(locations, dates, locations, end, end - start + 1, metric)
    # Only draw the chart when at least one useful line exists.
    if chart.data:
        # A dashed line shows the budget on dollar charts.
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

    # Detailed comparison rows only make sense for selected ZIP codes.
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
    """Save one ZIP code's rent chart as an HTML file."""
    # Read the ZIP code and chart options from the command line.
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

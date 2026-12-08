"""Calculate and plot historical rents for the dashboard."""

import argparse
import json
from datetime import date
from pathlib import Path
from statistics import median, pstdev
from sysconfig import get_path

import plotly.graph_objects as go

# Local ZIP-level Zillow Research ZORI output from refresh_data.py.
_CHECKOUT_DATA = Path(__file__).resolve().parents[2] / "data"
_INSTALLED_DATA = Path(get_path("data")) / "share" / "seattle-renting-dashboard"
DATA_PATH = (
    _CHECKOUT_DATA if (_CHECKOUT_DATA / "zori_seattle.json").is_file() else _INSTALLED_DATA
) / "zori_seattle.json"
MONTHLY_YOY = "Monthly YoY change (%)"


# Format month and rent labels shared by the dashboard views.
def month_label(value):
    """Format an ISO date as an abbreviated month and four-digit year."""
    return date.fromisoformat(value).strftime("%b %Y")


def dollars(value):
    """Format a monthly rent in whole dollars or display a missing-value label."""
    return "No data" if value is None else f"${value:,.0f}"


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
            return list(zip(dates, rents))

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


def plot_rent_trend(trend, zip_code, indexed=False):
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


# Multi-ZIP comparisons use the same rent series as the standalone chart.
def annual_change(rents, month):
    """Return the percentage change from the same month one year earlier."""
    if month < 12 or rents[month] is None or not rents[month - 12]:
        return None
    return (rents[month] / rents[month - 12] - 1) * 100


def make_trend(locations, dates, selected_zips, month, span, metric):
    """Build a comparison figure for the requested rent metric and month range."""
    figure = go.Figure()
    start = max(0, month + 1 - span)
    is_yoy = metric in {MONTHLY_YOY, "Annual change (%)"}
    for zip_code in selected_zips:
        location = locations[zip_code]
        rents = location["rents"]
        trend = list(zip(dates[start:month + 1], rents[start:month + 1]))
        if is_yoy:
            trend = [(dates[i], annual_change(rents, i)) for i in range(start, month + 1)]
        if metric == "Indexed (100)":
            first_rent = next((rent for _, rent in trend if rent is not None), None)
            if first_rent is None or first_rent <= 0:
                continue
            trend = index_rent_trend(trend)
        if not any(value is not None for _, value in trend):
            continue
        figure.add_trace(go.Scatter(
            x=[day for day, _ in trend],
            y=[value for _, value in trend],
            name=location.get("label") or f"{zip_code} · {location['city']}",
            mode="lines+markers" if sum(value is not None for _, value in trend) == 1 else "lines",
            connectgaps=False,
        ))
    figure.update_layout(
        height=370, margin={"l": 12, "r": 16, "t": 36, "b": 12},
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
    """Compare each available rent with the lowest selected rent that month."""
    cheapest = min(
        (rent for code in selected_zips if (rent := locations[code]["rents"][month]) is not None),
        default=None,
    )
    rows = []
    for code in selected_zips:
        location = locations[code]
        rent = location["rents"][month]
        difference = None if rent is None else round(rent - cheapest, 2)
        rows.append({
            "ZIP": code,
            "City": location["city"],
            "Monthly rent": rent,
            "Monthly difference": difference,
            "Annualized difference": None if difference is None else round(12 * difference, 2),
        })
    return rows


def period_statistics(locations, dates, selected_zips, start, end):
    """Rank ZIPs by endpoint growth and measure consecutive monthly variation."""
    rows = []
    for code in selected_zips:
        rents = locations[code]["rents"][start:end + 1]
        # Use common endpoints for every ZIP. Missing endpoints make growth unavailable.
        growth = None
        if start < end and rents[0] and rents[-1] is not None:
            growth = (rents[-1] / rents[0] - 1) * 100

        # Never use a multi-month gap as a single monthly change.
        changes = [
            ((after / before - 1) * 100, dates[start + offset])
            for offset, (before, after) in enumerate(zip(rents, rents[1:]), start=1)
            if before and after is not None
        ]
        largest, largest_month = max(changes, key=lambda item: abs(item[0]), default=(None, None))
        rows.append({
            "ZIP": code,
            "City": locations[code]["city"],
            "Period growth (%)": growth,
            "Monthly volatility (pp)": pstdev(change for change, _ in changes) if len(changes) >= 2 else None,
            "Largest monthly move (%)": largest,
            "Month of largest move": largest_month,
            "Observed months": sum(rent is not None for rent in rents),
        })
    return sorted(rows, key=lambda row: (
        row["Period growth (%)"] is None, -(row["Period growth (%)"] or 0)
    ))


def show_metric_info():
    """Explain the chart and comparison calculations next to their controls."""
    import streamlit as st

    with st.popover("ⓘ", type="tertiary", help="About these metrics", key="rent_metric_info"):
        st.markdown(r"""
**How rent metrics are calculated**

Let $R_t$ be the typical monthly rent (ZORI) for a ZIP in month $t$.
With no ZIP tags selected, the chart uses the median of the available ZIP rents in each month.

**Trend chart**

- **Monthly YoY change:** $100(R_t/R_{t-12}-1)$. Each point compares that month with the same month one year earlier.
  For example, USD 2,200 in June versus USD 2,000 the previous June gives +10%.
- **Indexed (100):** $100R_t/R_b$, where $R_b$ is the first available rent in the displayed range.

**Monthly rent comparison**

- **Monthly difference:** $R_t-R_{min,t}$, where $R_{min,t}$ is the lowest available rent among the selected ZIPs
  in the map month.
- **Annualized difference:** 12 times the monthly difference, at the same monthly rent gap.

**Growth and stability**

- **Period growth:** $100(R_e/R_s-1)$, where $R_s$ and $R_e$ are the rents in the first and last months of the range.
- **Monthly volatility:** the population standard deviation of the month-to-month changes
  $d_t=100(R_t/R_{t-1}-1)$. The formula is $\sqrt{\sum_i(d_i-\bar d)^2/n}$, in percentage points.
  It requires at least two valid changes.
- **Largest monthly move:** the month-to-month change with the greatest absolute size, shown with its original sign
  and the later month of the pair.
- **Observed months:** the number of months with a recorded rent in the range.

Calculations that need a missing rent or a zero denominator are blank. Month-to-month changes use consecutive months
with observations in both.
""")


def show_rent_trends(regional, dates, start, month, budget, *, compare_zips):
    """Show full-period trends, using a ZIP median when there are no tags."""
    import streamlit as st

    heading, metric_control = st.columns([1, 1], vertical_alignment="center")
    with heading.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.subheader("Rent trends", width="content")
        show_metric_info()
    metric = metric_control.selectbox(
        "Trend metric", ["Rent ($)", MONTHLY_YOY, "Indexed (100)"],
        label_visibility="collapsed",
    )
    if compare_zips:
        locations = {location["zip"]: location for location in regional}
    else:
        periods = zip(*(location["rents"] for location in regional))
        rents = []
        for period in periods:
            values = [value for value in period if value is not None]
            rents.append(median(values) if values else None)
        locations = {"median": {"label": "Median ZIP rent", "rents": rents}} if rents else {}

    end = len(dates) - 1
    chart = make_trend(locations, dates, locations, end, end - start + 1, metric)
    if chart.data:
        if budget is not None and metric == "Rent ($)":
            chart.add_hline(y=budget, line_dash="dash", line_color="#536578",
                            annotation_text="Budget", annotation_position="top right")
        if month != end:
            chart.add_vline(x=dates[month], line_dash="dot", line_color="#536578")
        st.plotly_chart(chart)
    else:
        st.info("No observations are available for this metric and date range.")

    if not compare_zips or not locations:
        return
    with st.expander("Rent comparison and statistics"):
        st.markdown(f"**Monthly rent comparison · {month_label(dates[month])}**")
        st.dataframe(snapshot_comparison(locations, locations, month), hide_index=True, column_config={
            column: st.column_config.NumberColumn(format="dollar")
            for column in ("Monthly rent", "Monthly difference", "Annualized difference")
        })
        st.markdown("**Growth and stability**")
        st.dataframe(period_statistics(locations, dates, locations, start, end), hide_index=True, column_config={
            "Period growth (%)": st.column_config.NumberColumn(format="%.2f%%"),
            "Monthly volatility (pp)": st.column_config.NumberColumn(format="%.2f"),
            "Largest monthly move (%)": st.column_config.NumberColumn(format="%.2f%%"),
        })


def main():
    """Export a single ZIP's rent trend as a standalone HTML chart."""
    parser = argparse.ArgumentParser()
    parser.add_argument("zip_code", help="Five-digit ZIP code, e.g. 98105")
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--output", type=Path, default=Path("rent_trend.html"))
    parser.add_argument("--indexed", action="store_true", help="Set the starting rent to 100")
    args = parser.parse_args()

    data = load_rent_data()
    trend = get_rent_trend(data, args.zip_code, args.months)
    figure = plot_rent_trend(trend, args.zip_code, indexed=args.indexed)

    figure.write_html(args.output)
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()

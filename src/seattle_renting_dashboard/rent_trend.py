"""Calculate and plot historical rents and render the comparison tab."""

import argparse
import json
from datetime import date
from pathlib import Path
from statistics import pstdev
from sysconfig import get_path

import plotly.graph_objects as go

# Local ZIP-level Zillow Research ZORI output from refresh_data.py.
_CHECKOUT_DATA = Path(__file__).resolve().parents[2] / "data"
_INSTALLED_DATA = Path(get_path("data")) / "share" / "seattle-renting-dashboard"
DATA_PATH = (
    _CHECKOUT_DATA if (_CHECKOUT_DATA / "zori_seattle.json").is_file() else _INSTALLED_DATA
) / "zori_seattle.json"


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
    for zip_code in selected_zips:
        location = locations[zip_code]
        rents = location["rents"]
        trend = list(zip(dates[start:month + 1], rents[start:month + 1]))
        if metric == "Annual change (%)":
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
            name=f"{zip_code} · {location['city']}",
            mode="lines",
            connectgaps=False,
        ))
    figure.update_layout(
        height=390, margin={"l": 10, "r": 10, "t": 10, "b": 10},
        xaxis={"title": "Month", "type": "date"},
        yaxis={
            "title": metric,
            "tickprefix": "$" if metric == "Rent ($)" else "",
            "ticksuffix": "%" if metric == "Annual change (%)" else "",
        },
        legend={"orientation": "h"},
    )
    return figure


def add_comparison(zip_code):
    """Add a new ZIP to the Streamlit comparison selection if space remains."""
    import streamlit as st

    selected = st.session_state.comparison
    if zip_code and zip_code not in selected and len(selected) < 4:
        st.session_state.comparison = [*selected, zip_code]
        st.toast(f"Added {zip_code} to Compare trends")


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


def show_rent_trends(locations, dates, month):
    """Render snapshot differences, the historical chart, and period statistics."""
    import streamlit as st

    chosen = st.multiselect("Compare up to four ZIP codes", sorted(locations), key="comparison", max_selections=4,
                            format_func=lambda code: f"{code} · {locations[code]['city']}")
    if not chosen:
        st.info("Choose a ZIP code to start comparing rents.")
        return

    st.subheader(f"Monthly comparison · {month_label(dates[month])}")
    comparison = snapshot_comparison(locations, chosen, month)
    st.dataframe(comparison, hide_index=True, column_config={
        column: st.column_config.NumberColumn(format="dollar")
        for column in ("Monthly rent", "Monthly difference", "Annualized difference")
    })
    st.caption("Differences are relative to the lowest available selected rent. Annualized difference is 12 times the monthly difference.")
    if any(row["Monthly rent"] is None for row in comparison):
        st.info("Some selected ZIPs have no rent for this month. Choose another month or ZIP to compare them.")

    st.subheader("Historical trends")
    chart_column, date_column = st.columns(2)
    metric = chart_column.radio("Chart metric", ["Rent ($)", "Annual change (%)", "Indexed (100)"], horizontal=True)
    start = date_column.selectbox(
        "Trend start month", range(month, -1, -1), index=min(month, 35),
        format_func=lambda index: month_label(dates[index]),
    )
    st.caption(f"Through {month_label(dates[month])}. Change Data month to choose a different end month.")
    chart = make_trend(locations, dates, chosen, month, month - start + 1, metric)
    if chart.data:
        st.plotly_chart(chart)
    else:
        st.info("No observations are available for this metric and date range.")

    st.subheader("Growth and stability")
    st.dataframe(period_statistics(locations, dates, chosen, start, month), hide_index=True, column_config={
        "Period growth (%)": st.column_config.NumberColumn(format="%.2f%%"),
        "Monthly volatility (pp)": st.column_config.NumberColumn(format="%.2f"),
        "Largest monthly move (%)": st.column_config.NumberColumn(format="%.2f%%"),
    })
    st.caption(
        f"Ranked by growth across the selected endpoints. Observed months are out of {month - start + 1}. "
        "Volatility is the standard deviation of consecutive monthly changes, in percentage points. "
        "It requires at least two changes. Blank cells indicate unavailable statistics."
    )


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

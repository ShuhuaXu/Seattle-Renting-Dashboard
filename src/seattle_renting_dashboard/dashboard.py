"""Streamlit entry point for the Greater Seattle rental dashboard."""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from seattle_renting_dashboard.rent_trend import (
    DATA_PATH,
    dollars,
    load_rent_data,
    month_label,
    show_rent_trends,
)
from seattle_renting_dashboard.rental_map import (
    MAP_PANEL_HEIGHT,
    load_basemap,
    shape_center,
    show_rental_map,
)
from seattle_renting_dashboard.zip_directory import (
    BUDGET_SORTS,
    budget_months,
    show_zip_directory,
    sorted_budget_rows,
)

BOUNDARIES = DATA_PATH.with_name("zcta_seattle.geojson")
BASEMAP = DATA_PATH.with_name("seattle_basemap.geojson.gz")
CENSUS_URL = "https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html"


@st.cache_data
def load_files(rent_path, boundaries_path, modified):
    """Reread the two data files after a local data refresh."""
    data = load_rent_data(rent_path)
    boundaries = json.loads(Path(boundaries_path).read_text(encoding="utf-8"))
    return data, boundaries["features"]


def initial_preferences(locations):
    """Restore the search from the URL, including older links with one ZIP."""
    zips = list(dict.fromkeys(code for code in st.query_params.get_all("zip") if code in locations))
    try:
        budget = int(st.query_params.get("budget", ""))
    except ValueError:
        budget = None
    if budget is not None and not 1 <= budget <= 100000:
        budget = None
    st.session_state.setdefault("setup_done", st.query_params.get("setup") == "1")
    st.session_state.setdefault("search_zips", zips)
    st.session_state.setdefault("budget", budget)
    st.session_state.setdefault("focused_zip", "")


def save_search(zips, budget):
    """Store the selected ZIPs and budget in the local URL."""
    budget_value = str(budget) if budget is not None else ""
    if (
        st.query_params.get("setup") != "1"
        or st.query_params.get_all("zip") != zips
        or st.query_params.get("budget", "") != budget_value
    ):
        params = {"setup": "1"}
        if zips:
            params["zip"] = zips
        if budget_value:
            params["budget"] = budget_value
        st.query_params.from_dict(params)


def start_over():
    """Clear the current search and return to the standalone welcome page."""
    st.session_state.setup_done = False
    st.session_state.search_zips = []
    st.session_state.budget = None
    st.session_state.focused_zip = ""
    st.query_params.clear()


def zip_picker(locations, key, on_change=None):
    return st.multiselect(
        "ZIP codes", sorted(locations), key=key, placeholder="Search ZIP or city",
        format_func=lambda code: f"{code} · {locations[code]['city']}", on_change=on_change,
    )


def budget_picker(key):
    return st.number_input(
        "Max monthly rent ($)", min_value=1, max_value=100000, step=50,
        value=None, placeholder="Any budget", key=key,
    )


def welcome(locations, source_url):
    """Render the first step without mounting the dashboard behind it."""
    with st.container(horizontal=True, horizontal_alignment="center"):
        with st.container(width=560, gap="medium"):
            st.title("Seattle Renting Dashboard")
            with st.form("rental_search", border=False):
                zips = zip_picker(locations, "welcome_zips")
                budget = budget_picker("welcome_budget")
                browse, search = st.columns(2)
                browse_all = browse.form_submit_button("Browse all ZIP codes", width="stretch")
                submit = search.form_submit_button("View results", type="primary", width="stretch")
            st.caption(f"[Data Provided by Zillow Group]({source_url})")
    if submit or browse_all:
        if browse_all:
            zips, budget = [], None
        st.session_state.setup_done = True
        st.session_state.search_zips = zips
        st.session_state.budget = budget
        st.session_state.focused_zip = ""
        save_search(zips, budget)
        st.rerun()


def change_zips():
    """Reframe the map and clear the county when the search tags change."""
    st.session_state.focused_zip = ""
    st.session_state.county = "All counties"


def show_budget_summary(regional, selected_zips, dates, month, budget, fits):
    """Summarize the budget and ZIP matches inside the results panel."""
    start = max(0, month - 11)
    period = f"{month_label(dates[start])} – {month_label(dates[month])}"
    st.markdown(f"**Up to {dollars(budget)}** · **{period}**")
    summaries = [
        f"**{location['zip']} · {location['city']}** — {len(fits[location['zip']])} of {month - start + 1} months within budget"
        for location in regional if location["zip"] in selected_zips
    ]
    if summaries:
        st.markdown("  \n".join(summaries))


def show_budget_results(regional, month, budget, fits):
    """Render a compact table that scrolls when the results are long."""
    row_height = 32
    rent_column = {"Rent": st.column_config.NumberColumn(format="dollar", width=82)}
    if budget is None:
        rows = [
            {"ZIP": location["zip"], "City": location["city"], "Rent": location["rents"][month]}
            for location in regional
        ]
        columns = rent_column
        empty_message = "No ZIP codes match these filters."
    else:
        order = st.selectbox(
            "Sort budget results", list(BUDGET_SORTS), key="budget_sort", label_visibility="collapsed",
        )
        rows = sorted_budget_rows(regional, fits, order)
        for row in rows:
            row["Month"] = date.fromisoformat(row["Month"])
        columns = {
            **rent_column,
            "ZIP": st.column_config.TextColumn(width=52),
            "City": st.column_config.TextColumn(width=96),
            "Month": st.column_config.DateColumn(format="MMM YYYY", width=78),
        }
        empty_message = "No months within budget for this search."

    if rows:
        # Let the grid size to its rows and let the outer panel handle scrolling.
        # A stretch grid inside a stretch wrapper can repeatedly resize itself.
        st.html("""
        <style>
            [data-testid="stLayoutWrapper"]:has(> .st-key-budget_table) {
                min-height: 0;
                overflow-y: auto;
            }
        </style>
        """)
        with st.container(key="budget_table", gap=None):
            st.dataframe(
                pd.DataFrame(rows), hide_index=True, height="content",
                row_height=row_height, column_config=columns,
            )
    else:
        st.info(empty_message)


def main():
    """Render either the welcome screen or the single-page rent search."""
    st.set_page_config(page_title="Seattle Renting Dashboard", layout="wide")
    try:
        modified = (DATA_PATH.stat().st_mtime_ns, BOUNDARIES.stat().st_mtime_ns)
        data, features = load_files(str(DATA_PATH), str(BOUNDARIES), modified)
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Could not load the dashboard data: {error}")
        return

    locations = {item["zip"]: item for item in data["locations"]}
    initial_preferences(locations)
    if not st.session_state.setup_done:
        welcome(locations, data["sourceUrl"])
        return

    title, restart = st.columns([5, 1], vertical_alignment="center")
    title.title("Seattle Renting Dashboard")
    restart.button("Start over", on_click=start_over, width="stretch")

    dates = data["dates"]
    counties = sorted({item["county"] for item in locations.values() if item["county"]})
    filters = st.columns([2.5, 1.2, 1], vertical_alignment="bottom")
    with filters[0]:
        zips = zip_picker(locations, "search_zips", change_zips)
    with filters[1]:
        budget = budget_picker("budget")
    county = filters[2].selectbox("County", ["All counties", *counties], key="county")
    save_search(zips, budget)

    visible = {
        code: location for code, location in locations.items()
        if county == "All counties" or location["county"] == county
    }
    regional = [visible[code] for code in (zips or visible) if code in visible]

    periods = {"1Y": 12, "3Y": 36, "5Y": 60, "All": len(dates)}
    period = st.segmented_control(
        "Time range", list(periods), default="1Y", required=True,
        label_visibility="collapsed", width="stretch",
    )
    start = max(0, len(dates) - periods[period])
    month = st.select_slider(
        "Selected month", options=range(start, len(dates)), value=len(dates) - 1,
        format_func=lambda index: month_label(dates[index]),
    )

    map_title, results_title = st.columns([1.4, 1], gap="medium")
    map_title.subheader("Rent map")
    results_title.subheader("Budget results" if budget is not None else "Rent by ZIP")

    map_column, results_column = st.columns([1.4, 1], gap="medium")
    map_controls_height = 40
    with map_column.container(gap=None):
        with st.container(height=map_controls_height, border=False, gap=None):
            offline = st.toggle("Offline map", key="offline_map")
        try:
            basemap = load_basemap(str(BASEMAP), BASEMAP.stat().st_mtime_ns)
        except (OSError, ValueError) as error:
            st.error(f"Could not load the basemap: {error}")
        else:
            centers = {f["properties"]["zip"]: shape_center(f["geometry"]) for f in features}
            show_rental_map(locations, centers, set(visible), month, basemap, zips, offline=offline)

    with results_column.container(height=map_controls_height + MAP_PANEL_HEIGHT, border=False, gap="small"):
        fits = None
        if budget is not None:
            fits = budget_months(regional, dates, month, budget)
            show_budget_summary(regional, zips, dates, month, budget, fits)
        show_budget_results(regional, month, budget, fits)

    show_rent_trends(regional, dates, start, month, budget, compare_zips=bool(zips))

    with st.expander("ZIP data and CSV"):
        show_zip_directory(regional, dates, month, budget, data)
    st.caption(f"[Data Provided by Zillow Group]({data['sourceUrl']})")
    st.caption(f"U.S. Census TIGER/Line streets and water · [2020 U.S. Census ZIP boundaries]({CENSUS_URL})")


if __name__ == "__main__":
    main()

"""Show the Seattle rent dashboard in a web browser."""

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
CENSUS_URL = (
    "https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html"
)
BRAND_BLUE = "#0b4ddb"


def inject_styles():
    """Give the whole dashboard one clear visual style."""
    # Streamlit accepts CSS through a small HTML block.
    st.html(f"""
    <style>
        :root {{ --rent-blue: {BRAND_BLUE}; }}

        /* Main sections look like simple cards. */
        .st-key-welcome_card,
        .st-key-search_card,
        .st-key-map_card,
        .st-key-results_card,
        .st-key-trends_card {{
            background: #ffffff;
            border: 1px solid #e5e7eb;
            border-radius: 18px;
            box-shadow: 0 8px 24px rgba(17, 24, 39, 0.09);
            padding: 1rem 1.15rem;
        }}

        /* Inputs use a smaller version of the card style. */
        [data-baseweb="select"] > div,
        [data-testid="stNumberInput"] > div > div,
        [data-testid="stSelectSlider"] > div,
        [data-testid="stSegmentedControl"] > div,
        [data-testid="stExpander"],
        [data-testid="stDataFrame"],
        [data-testid="stPlotlyChart"] {{
            border-radius: 12px;
            box-shadow: 0 3px 10px rgba(17, 24, 39, 0.07);
        }}

        /* Action buttons all use the same blue. */
        [data-testid="stButton"] button:not([kind="tertiary"]),
        [data-testid="stFormSubmitButton"] button,
        [data-testid="stDownloadButton"] button {{
            background: var(--rent-blue);
            border-color: var(--rent-blue);
            color: #ffffff;
            border-radius: 10px;
            font-weight: 650;
            box-shadow: 0 3px 8px rgba(11, 77, 219, 0.22);
        }}
        [data-testid="stButton"] button:not([kind="tertiary"]):hover,
        [data-testid="stFormSubmitButton"] button:hover,
        [data-testid="stDownloadButton"] button:hover {{
            background: #073cad;
            border-color: #073cad;
            color: #ffffff;
        }}

        .st-key-map_card [data-testid="stPlotlyChart"] {{ overflow: hidden; }}
    </style>
    """)


@st.cache_data
def load_files(rent_path, boundaries_path, modified):
    """Read the rent data and ZIP code borders from disk."""
    # The modified value is part of Streamlit's cache key.
    data = load_rent_data(rent_path)
    # Border data is plain GeoJSON stored beside the rent data.
    boundaries = json.loads(Path(boundaries_path).read_text(encoding="utf-8"))
    return data, boundaries["features"]


def initial_preferences(locations):
    """Restore saved search choices from the page address."""
    # Ignore ZIP codes that are not in the current dataset.
    zips = list(
        dict.fromkeys(
            code for code in st.query_params.get_all("zip") if code in locations
        )
    )
    # A bad budget in the address should not break the page.
    try:
        budget = int(st.query_params.get("budget", ""))
    except ValueError:
        budget = None
    if budget is not None and not 1 <= budget <= 100000:
        budget = None
    # setdefault keeps choices that the user already made on this page.
    st.session_state.setdefault("setup_done", st.query_params.get("setup") == "1")
    st.session_state.setdefault("search_zips", zips)
    st.session_state.setdefault("budget", budget)
    st.session_state.setdefault("focused_zip", "")


def save_search(zips, budget):
    """Save the current search choices in the page address."""
    # Empty budgets are stored as empty text instead of the word None.
    budget_value = str(budget) if budget is not None else ""
    # Only update the address when something actually changed.
    if (
        st.query_params.get("setup") != "1"
        or st.query_params.get_all("zip") != zips
        or st.query_params.get("budget", "") != budget_value
    ):
        # Add optional choices only when the user selected them.
        params = {"setup": "1"}
        if zips:
            params["zip"] = zips
        if budget_value:
            params["budget"] = budget_value
        st.query_params.from_dict(params)


def start_over():
    """Clear the search and return to the welcome page."""
    # Reset the four values used by the main dashboard.
    st.session_state.setup_done = False
    st.session_state.search_zips = []
    st.session_state.budget = None
    st.session_state.focused_zip = ""
    # A clean address makes the welcome page easy to share.
    st.query_params.clear()


def zip_picker(locations, key, on_change=None):
    """Show a box where people can choose ZIP codes."""
    # Show the city beside each ZIP so the list is easier to scan.
    return st.multiselect(
        "ZIP codes",
        sorted(locations),
        key=key,
        placeholder="Search ZIP or city",
        format_func=lambda code: f"{code} · {locations[code]['city']}",
        on_change=on_change,
    )


def budget_picker(key):
    """Show a box where people can enter a rent budget."""
    # None means that the user does not want a budget filter.
    return st.number_input(
        "Max monthly rent ($)",
        min_value=1,
        max_value=100000,
        step=50,
        value=None,
        placeholder="Any budget",
        key=key,
    )


def welcome(locations, source_url):
    """Show the first search form before the main dashboard."""
    # Keep the first form narrow and centered on wide screens.
    with st.container(horizontal=True, horizontal_alignment="center"):
        with st.container(width=560, gap="medium", key="welcome_card"):
            st.title("Seattle Renting Dashboard")
            # A form waits until one of its buttons is pressed.
            with st.form("rental_search", border=False):
                zips = zip_picker(locations, "welcome_zips")
                budget = budget_picker("welcome_budget")
                browse, search = st.columns(2)
                browse_all = browse.form_submit_button(
                    "Browse all ZIP codes", width="stretch"
                )
                submit = search.form_submit_button(
                    "View results", type="primary", width="stretch"
                )
            st.caption(f"[Data Provided by Zillow Group]({source_url})")
    # Both buttons open the dashboard with slightly different choices.
    if submit or browse_all:
        if browse_all:
            zips, budget = [], None
        st.session_state.setup_done = True
        st.session_state.search_zips = zips
        st.session_state.budget = budget
        st.session_state.focused_zip = ""
        save_search(zips, budget)
        # Rerun once so the main dashboard appears immediately.
        st.rerun()


def change_zips():
    """Reset map choices after the ZIP code search changes."""
    # A previous map focus may no longer belong to the new search.
    st.session_state.focused_zip = ""
    st.session_state.county = "All counties"


def show_budget_summary(regional, selected_zips, dates, month, budget, fits):
    """Explain how many months fit the chosen budget."""
    # The summary always covers at most the most recent twelve months.
    start = max(0, month - 11)
    period = f"{month_label(dates[start])} – {month_label(dates[month])}"
    st.markdown(f"**Up to {dollars(budget)}** · **{period}**")
    # Only selected ZIP codes need their own sentence.
    summaries = [
        f"**{location['zip']} · {location['city']}** — {len(fits[location['zip']])} of {month - start + 1} months within budget"
        for location in regional
        if location["zip"] in selected_zips
    ]
    if summaries:
        st.markdown("  \n".join(summaries))


def show_budget_results(regional, month, budget, fits):
    """Show rent results in a small table."""
    # These settings keep the table compact inside its card.
    row_height = 32
    rent_column = {"Rent": st.column_config.NumberColumn(format="dollar", width=82)}
    # Without a budget, show one current rent per ZIP.
    if budget is None:
        rows = [
            {
                "ZIP": location["zip"],
                "City": location["city"],
                "Rent": location["rents"][month],
            }
            for location in regional
        ]
        columns = rent_column
        empty_message = "No ZIP codes match these filters."
    else:
        # With a budget, show every matching ZIP and month.
        order = st.selectbox(
            "Sort budget results",
            list(BUDGET_SORTS),
            key="budget_sort",
            label_visibility="collapsed",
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

    # A real table is clearer than an empty grid.
    if rows:
        # The table uses its natural height. The card handles any scrolling.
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
                pd.DataFrame(rows),
                hide_index=True,
                height="content",
                row_height=row_height,
                column_config=columns,
            )
    else:
        st.info(empty_message)


def main():
    """Open the welcome page or the main rent dashboard."""
    # Page settings must be set before drawing other Streamlit elements.
    st.set_page_config(page_title="Seattle Renting Dashboard", layout="wide")
    inject_styles()
    # Stop with a useful message if a local data file is missing or broken.
    try:
        modified = (DATA_PATH.stat().st_mtime_ns, BOUNDARIES.stat().st_mtime_ns)
        data, features = load_files(str(DATA_PATH), str(BOUNDARIES), modified)
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Could not load the dashboard data: {error}")
        return

    # A ZIP dictionary makes later lookups simple and fast.
    locations = {item["zip"]: item for item in data["locations"]}
    initial_preferences(locations)
    # New visitors see the short welcome form first.
    if not st.session_state.setup_done:
        welcome(locations, data["sourceUrl"])
        return

    # The title and reset button share the top row.
    title, restart = st.columns([5, 1], vertical_alignment="center")
    title.title("Seattle Renting Dashboard")
    restart.button("Start over", on_click=start_over, width="stretch")

    dates = data["dates"]
    counties = sorted({item["county"] for item in locations.values() if item["county"]})
    # Search, budget, county, and time controls live in one card.
    with st.container(key="search_card", gap="medium"):
        filters = st.columns([2.5, 1.2, 1], vertical_alignment="bottom")
        with filters[0]:
            zips = zip_picker(locations, "search_zips", change_zips)
        with filters[1]:
            budget = budget_picker("budget")
        county = filters[2].selectbox(
            "County", ["All counties", *counties], key="county"
        )
        save_search(zips, budget)

        periods = {"1Y": 12, "3Y": 36, "5Y": 60, "All": len(dates)}
        period = st.segmented_control(
            "Time range",
            list(periods),
            default="1Y",
            required=True,
            label_visibility="collapsed",
            width="stretch",
        )
        start = max(0, len(dates) - periods[period])
        month = st.select_slider(
            "Selected month",
            options=range(start, len(dates)),
            value=len(dates) - 1,
            format_func=lambda index: month_label(dates[index]),
        )

    # The county filter decides which ZIP codes can appear below.
    visible = {
        code: location
        for code, location in locations.items()
        if county == "All counties" or location["county"] == county
    }
    regional = [visible[code] for code in (zips or visible) if code in visible]

    # The map is wider than the matching result table.
    map_title, results_title = st.columns([1.4, 1], gap="medium")
    map_title.subheader("Rent map")
    results_title.subheader("Budget results" if budget is not None else "Rent by ZIP")

    map_column, results_column = st.columns([1.4, 1], gap="medium")
    map_controls_height = 44
    with map_column.container(gap=None, key="map_card"):
        with st.container(height=map_controls_height, border=False, gap=None):
            # Keep map source and display mode beside each other.
            source_control, mode_control = st.columns(2)
            offline = source_control.toggle("Offline map", key="offline_map")
            hotspots = mode_control.toggle(
                "Hotspot view",
                key="hotspot_map",
                help="Show rent as dots over light ZIP boundaries.",
            )
        # The offline basemap is always available, even without internet.
        try:
            basemap = load_basemap(str(BASEMAP), BASEMAP.stat().st_mtime_ns)
        except (OSError, ValueError) as error:
            st.error(f"Could not load the basemap: {error}")
        else:
            # Pre-calculate one center point for every ZIP shape.
            centers = {
                f["properties"]["zip"]: shape_center(f["geometry"]) for f in features
            }
            show_rental_map(
                locations,
                features,
                centers,
                set(visible),
                month,
                basemap,
                zips,
                offline=offline,
                hotspots=hotspots,
            )

    with results_column.container(
        height=map_controls_height + MAP_PANEL_HEIGHT,
        border=False,
        gap="small",
        key="results_card",
    ):
        # Budget details are only needed when a budget is present.
        fits = None
        if budget is not None:
            fits = budget_months(regional, dates, month, budget)
            show_budget_summary(regional, zips, dates, month, budget, fits)
        show_budget_results(regional, month, budget, fits)

    # The final card compares rent changes over time.
    with st.container(key="trends_card"):
        show_rent_trends(regional, dates, start, month, budget, compare_zips=bool(zips))

    with st.expander("ZIP data and CSV"):
        show_zip_directory(regional, dates, month, budget, data)
    st.caption(f"[Data Provided by Zillow Group]({data['sourceUrl']})")
    st.caption(
        f"U.S. Census TIGER/Line streets and water · [2020 U.S. Census ZIP boundaries]({CENSUS_URL})"
    )


if __name__ == "__main__":
    main()

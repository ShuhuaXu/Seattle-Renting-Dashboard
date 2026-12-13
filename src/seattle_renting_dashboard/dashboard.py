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
    """Apply the dashboard's Streamlit styles.

    Styles the welcome form, search controls, map, results, and trend cards.
    Primary buttons share the same blue.
    """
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
    """Load and cache the rent and boundary files.

    Args:
        rent_path: str or Path to the rent JSON.
        boundaries_path: str or Path to the ZIP GeoJSON.
        modified: Pair of file modification times in nanoseconds.

    Returns:
        (rent data dict, list of ZIP features).

    Raises:
        OSError: A file cannot be read.
        ValueError: Invalid JSON.
        KeyError: Missing GeoJSON features.
    """
    # The modified value is part of Streamlit's cache key.
    data = load_rent_data(rent_path)
    # Border data is plain GeoJSON stored beside the rent data.
    boundaries = json.loads(Path(boundaries_path).read_text(encoding="utf-8"))
    return data, boundaries["features"]


def initial_preferences(locations):
    """Initialize the session from the URL, keeping existing widget state.

    Args:
        locations: Dict keyed by valid ZIP strings.
    """
    # Restore known ZIPs from the URL without repeating a ZIP.
    requested_zips = st.query_params.get_all("zip")
    valid_zips = (code for code in requested_zips if code in locations)
    zips = list(dict.fromkeys(valid_zips))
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
    """Save changed search settings in the URL.

    Args:
        zips: list[str] in selection order.
        budget: int in $ or None.
    """
    # Update the URL only when the ZIPs or budget change.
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
    """Clear search state and the URL to reopen the welcome page."""
    # Reset the four values used by the main dashboard.
    st.session_state.setup_done = False
    st.session_state.search_zips = []
    st.session_state.budget = None
    st.session_state.focused_zip = ""
    # A clean address makes the welcome page easy to share.
    st.query_params.clear()


def zip_picker(locations, key, on_change=None):
    """Render the ZIP and city selector.

    Args:
        locations: Dict keyed by ZIP, with a city string in each record.
        key: Streamlit widget key.
        on_change: Optional zero-argument callback.

    Returns:
        list[str] of selected ZIPs.
    """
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
    """Render the monthly budget input.

    Args:
        key: Streamlit widget key.

    Returns:
        int in $ (1 to 100,000), or None if blank.
    """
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
    """Render the welcome form and save the search on submit.

    View results uses the form values. Browse all clears the ZIPs and budget.
    Both buttons save the search in the URL and open the dashboard.

    Args:
        locations: ZIP records for zip_picker().
        source_url: Zillow attribution URL.
    """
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
    if not (submit or browse_all):
        return

    # Browse all opens the map without a ZIP or budget filter.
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
    """Reset map focus and the county filter when ZIPs change."""
    # A previous map focus may no longer belong to the new search.
    st.session_state.focused_zip = ""
    st.session_state.county = "All counties"


def show_budget_summary(regional, selected_zips, dates, month, budget, fits):
    """Show how many months each selected ZIP met the budget.

    Args:
        regional: List of filtered ZIP records with zip and city.
        selected_zips: Collection of ZIP strings to summarize.
        dates: List of ISO month-end dates.
        month: Index in dates of the final month counted toward the budget.
        budget: int in $.
        fits: Dict of ZIP to (date, rent) pairs within budget.
    """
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
    """Render the monthly rent snapshot or sortable budget results.

    Without a budget, show one rent per ZIP for the selected month. With a
    budget, show one row per matching ZIP and month, with a sort menu.

    Args:
        regional: List of records with zip, city, and rents.
        month: Index of the month whose rent appears in the table.
        budget: int in $, or None for the snapshot view.
        fits: Dict of ZIP to (date, rent) pairs, or None without a budget.
    """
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

    # Show a message when there are no rows to display.
    if not rows:
        st.info(empty_message)
        return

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


def show_search_filters(locations, dates):
    """Render the filters and save the search in the URL.

    The time range sets the first month on the trend chart and limits the
    month slider. The slider picks the month shown on the map.

    Args:
        locations: Dict keyed by ZIP, with city and county in each record.
        dates: List of ISO month-end dates, oldest first.

    Returns:
        (ZIP list, budget or None, county, trend start index, snapshot index).
    """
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

        # Use the chosen time range to set the earliest month on the slider.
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
    return zips, budget, county, start, month


def main():
    """Render the welcome page or the dashboard for the current session.

    Load rent data and ZIP boundaries, then restore any search from the URL.
    Show the welcome form on first visit. Otherwise, share the search filters
    across the map, budget results, trends, and ZIP directory.
    """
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

    # Load the saved search before choosing the welcome page or results.
    locations = {item["zip"]: item for item in data["locations"]}
    initial_preferences(locations)
    if not st.session_state.setup_done:
        welcome(locations, data["sourceUrl"])
        return

    # Put Start over beside the dashboard title.
    title, restart = st.columns([5, 1], vertical_alignment="center")
    title.title("Seattle Renting Dashboard")
    restart.button("Start over", on_click=start_over, width="stretch")

    dates = data["dates"]
    zips, budget, county, start, month = show_search_filters(locations, dates)

    # Limit the map to the selected county and the results to the selected ZIPs.
    visible = {
        code: location
        for code, location in locations.items()
        if county == "All counties" or location["county"] == county
    }
    regional = [visible[code] for code in (zips or visible) if code in visible]

    # Place the map and rent results side by side.
    map_title, results_title = st.columns([1.4, 1], gap="medium")
    map_title.subheader("Rent map")
    results_title.subheader("Budget results" if budget is not None else "Rent by ZIP")

    # Render the map and budget results in separate columns.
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

    # Keep the results beside the map and scroll the table when needed.
    with results_column.container(
        height=map_controls_height + MAP_PANEL_HEIGHT,
        border=False,
        gap="small",
        key="results_card",
    ):
        fits = None
        if budget is not None:
            fits = budget_months(regional, dates, month, budget)
            show_budget_summary(regional, zips, dates, month, budget, fits)
        show_budget_results(regional, month, budget, fits)

    # The final card compares rent changes over time.
    with st.container(key="trends_card"):
        show_rent_trends(regional, dates, start, month, budget, compare_zips=bool(zips))

    # Put detailed rent records and CSV export below the charts.
    with st.expander("ZIP data and CSV"):
        show_zip_directory(regional, dates, month, budget, data)
    # Credit the rent and map data at the bottom of the dashboard.
    st.caption(f"[Data Provided by Zillow Group]({data['sourceUrl']})")
    st.caption(
        f"U.S. Census TIGER/Line streets and water · [2020 U.S. Census ZIP boundaries]({CENSUS_URL})"
    )


if __name__ == "__main__":
    main()

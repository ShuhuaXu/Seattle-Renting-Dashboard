"""Streamlit entry point for the Greater Seattle rental dashboard."""

import json
from pathlib import Path
from statistics import median

import streamlit as st

from seattle_renting_dashboard.rent_trend import (
    DATA_PATH,
    dollars,
    load_rent_data,
    month_label,
    show_rent_trends,
)
from seattle_renting_dashboard.rental_map import (
    load_basemap,
    shape_center,
    show_rental_map,
)
from seattle_renting_dashboard.zip_directory import show_zip_directory

# Read processed Zillow rent data and Census map files from the repository data folder.
BOUNDARIES = DATA_PATH.with_name("zcta_seattle.geojson")
BASEMAP = DATA_PATH.with_name("seattle_basemap.geojson.gz")


@st.cache_data
def load_files(rent_path, boundaries_path, modified):
    """Reread the two data files after a local data refresh."""
    data = load_rent_data(rent_path)
    boundaries = json.loads(Path(boundaries_path).read_text(encoding="utf-8"))
    return data, boundaries["features"]


# Search preferences and filter callbacks.
def initial_preferences(locations):
    """Initialize filter and comparison state from the local page URL."""
    zip_code = st.query_params.get("zip", "")
    if zip_code not in locations:
        zip_code = ""
    try:
        budget = int(st.query_params.get("budget", ""))
    except ValueError:
        budget = None
    if budget is not None and not 1 <= budget <= 100000:
        budget = None
    st.session_state.setdefault("setup_done", st.query_params.get("setup") == "1")
    st.session_state.setdefault("pref_zip", zip_code)
    st.session_state.setdefault("pref_budget", budget)
    st.session_state.setdefault("search", zip_code)
    st.session_state.setdefault("budget", budget)
    st.session_state.setdefault("focused_zip", zip_code)
    st.session_state.setdefault("result_sort", "Nearby" if zip_code else "Lowest rent")
    st.session_state.setdefault("comparison", [zip_code] if zip_code else [
        code for code in ("98103", "98004") if code in locations
    ])


@st.dialog("Where are you looking to rent?", dismissible=False)
def preferences(locations):
    """Show the ZIP and budget form and update saved preferences."""
    st.write("Choose a preferred ZIP code and monthly budget to start with a more useful map. Both are optional.")
    options = ["", *sorted(locations)]
    with st.form("rental_preferences"):
        zip_code = st.selectbox(
            "Preferred ZIP code", options,
            index=options.index(st.session_state.pref_zip),
            format_func=lambda code: "Any ZIP code" if not code else f"{code} · {locations[code]['city']}",
        )
        budget = st.number_input(
            "Max monthly rent ($)", min_value=1, max_value=100000, step=100,
            value=st.session_state.pref_budget, placeholder="e.g. 2300",
        )
        left, right = st.columns(2)
        skip = left.form_submit_button("Skip for now" if not st.session_state.setup_done else "Cancel")
        save = right.form_submit_button("Show rent map", type="primary")
    st.caption("Saved preferences stay in this local page's URL so they can survive a refresh.")
    if save:
        st.session_state.pref_zip = zip_code
        st.session_state.pref_budget = budget
        st.session_state.search = zip_code
        st.session_state.budget = budget
        st.session_state.county = "All counties"
        st.session_state.focused_zip = zip_code
        st.session_state.result_sort = "Nearby" if zip_code else "Lowest rent"
        if zip_code and not st.session_state.setup_done:
            st.session_state.comparison = [zip_code]
        st.query_params.from_dict({"setup": "1", "zip": zip_code, "budget": "" if budget is None else budget})
    if skip and not st.session_state.setup_done:
        st.query_params["setup"] = "1"
    if save or skip:
        st.session_state.setup_done = True
        st.rerun()


def change_search(locations):
    """Update map focus and county when the ZIP or city search changes."""
    search = st.session_state.search
    location = locations.get(search)
    if location and st.session_state.county != "All counties":
        if st.session_state.county != location["county"]:
            st.session_state.county = "All counties"
    st.session_state.focused_zip = search if location else ""
    st.session_state.result_sort = "Nearby" if location else "Lowest rent"


def reset_filters(last_month):
    """Restore the default search filters and the latest month."""
    st.session_state.search = ""
    st.session_state.county = "All counties"
    st.session_state.budget = None
    st.session_state.month = last_month
    st.session_state.focused_zip = ""
    st.session_state.result_sort = "Lowest rent"


def main():
    """Load bundled datasets and coordinate filters, tabs, and rent summaries."""
    st.set_page_config(page_title="Seattle Renting Dashboard", layout="wide")
    try:
        modified = (DATA_PATH.stat().st_mtime_ns, BOUNDARIES.stat().st_mtime_ns)
        data, features = load_files(str(DATA_PATH), str(BOUNDARIES), modified)
        basemap = load_basemap(str(BASEMAP), BASEMAP.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError) as error:
        st.error(f"Could not load the dashboard data: {error}")
        st.stop()

    locations = {item["zip"]: item for item in data["locations"]}
    cities = sorted({item["city"] for item in locations.values() if item["city"]})
    counties = sorted({item["county"] for item in locations.values() if item["county"]})
    centers = {f["properties"]["zip"]: shape_center(f["geometry"]) for f in features}
    dates = data["dates"]
    last_month = len(dates) - 1
    initial_preferences(locations)

    title, settings = st.columns([4, 1], vertical_alignment="center")
    title.title("Explore Seattle-area rents")
    edit = settings.button("Search preferences")
    st.caption("Typical monthly rents for single-family homes and condos, based on the Zillow Observed Rent Index.")

    filters = st.columns([2, 1.1, 1, 1, 0.6], vertical_alignment="bottom")
    search = filters[0].selectbox(
        "ZIP code or city", ["", *sorted(locations), *cities], key="search",
        format_func=lambda value: f"{value} · {locations[value]['city']}" if value in locations else value or "All ZIP codes",
        on_change=change_search, args=(locations,),
    )
    budget = filters[1].number_input("Max monthly rent ($)", min_value=1, max_value=100000, step=100,
                                     key="budget", value=None, placeholder="Any budget")
    county = filters[2].selectbox("County", ["All counties", *counties], key="county")
    month = filters[3].selectbox("Data month", range(last_month, -1, -1), key="month",
                                 format_func=lambda index: month_label(dates[index]))
    filters[4].button("Reset", on_click=reset_filters, args=(last_month,))

    # Match geography once. The map uses the selected month's rent, while
    # the directory applies the same budget to each month it displays.
    regional_locations = [
        location for location in locations.values()
        if (county == "All counties" or location["county"] == county)
        and (not search or search in (location["zip"], location["city"]))
    ]
    matches = [
        location for location in regional_locations
        if location["rents"][month] is not None
        and (budget is None or location["rents"][month] <= budget)
    ]

    # Each feature module renders its own tab using the shared filters.
    map_tab, trends_tab, directory_tab = st.tabs(["Rent map", "Compare trends", "ZIP directory"])
    with map_tab:
        show_rental_map(features, locations, centers, matches, dates, month, basemap)
    with trends_tab:
        show_rent_trends(locations, dates, month)
    with directory_tab:
        show_zip_directory(regional_locations, dates, month, budget, data)
    if matches:
        summary = st.columns(3)
        summary[0].metric("Median ZIP rent", dollars(median(item["rents"][month] for item in matches)))
        summary[1].metric("Lowest typical rent", dollars(min(item["rents"][month] for item in matches)))
        summary[2].metric("Matching ZIP codes", len(matches))
    st.caption("[Zillow Research data](https://www.zillow.com/research/data/) · Independent project · Rent estimates are for areas, not individual listings.")
    if edit or not st.session_state.setup_done:
        preferences(locations)


if __name__ == "__main__":
    main()

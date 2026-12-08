"""Explore and compare Greater Seattle rents with Streamlit."""

import csv
import gzip
import io
import json
import math
import os
from datetime import date
from pathlib import Path
from statistics import median
from urllib.request import Request, urlopen

import plotly.graph_objects as go
import streamlit as st

from rent_trend import DATA_PATH, index_rent_trend, load_rent_data


BOUNDARIES = DATA_PATH.with_name("zcta_seattle.geojson")
BASEMAP = DATA_PATH.with_name("seattle_basemap.geojson.gz")
CENSUS_URL = "https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html"
OSM_URL = "https://www.openstreetmap.org/copyright"
OSM_TILES = os.environ.get("SEATTLE_OSM_TILES", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
DEFAULT_VIEW = (47.48, -122.19)


@st.cache_data
def load_files(rent_path, boundaries_path, modified):
    """Reread the two data files after a local data refresh."""
    data = load_rent_data(rent_path)
    boundaries = json.loads(Path(boundaries_path).read_text(encoding="utf-8"))
    return data, boundaries["features"]


@st.cache_resource
def load_basemap(path, modified):
    """Read the bundled roads and water, without fetching map tiles."""
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return json.load(source)


@st.cache_data(ttl=30, show_spinner=False)
def osm_available(tile_url, latitude, longitude, zoom):
    """Check a tile at the map center without downloading the image."""
    scale = 2 ** zoom
    x = int((longitude + 180) / 360 * scale)
    y = int((1 - math.asinh(math.tan(math.radians(latitude))) / math.pi) / 2 * scale)
    request = Request(
        tile_url.format(z=zoom, x=x, y=y),
        headers={"User-Agent": "SeattleRentingDashboard (+https://github.com/ShuhuaXu/Seattle-Renting-Dashboard)"},
        method="HEAD",
    )
    try:
        with urlopen(request, timeout=1.5) as response:
            return response.headers.get_content_type() == "image/png"
    except OSError:
        return False


def basemap_style(basemap, online):
    source = "seattle-tiger"
    sources = {source: {"type": "geojson", "data": basemap}}
    line_layers = [
        ("local", "#c9c5bb", 10.2, [10.2, 0.45, 14, 1.2]),
        ("arterial", "#d1aa75", 7, [7, 0.45, 13, 2.0]),
        ("highway", "#be8453", 6, [6, 0.65, 13, 2.6]),
    ]
    layers = [
        {"id": "land", "type": "background", "paint": {"background-color": "#f5f4ee"}},
        {
            "id": "water", "type": "fill", "source": source,
            "filter": ["==", ["get", "kind"], "water"],
            "paint": {"fill-color": "#a9cddd", "fill-outline-color": "#8bb5c7"},
        },
    ]
    for kind, color, min_zoom, widths in line_layers:
        layers.append({
            "id": kind, "type": "line", "source": source, "minzoom": min_zoom,
            "filter": ["==", ["get", "kind"], kind],
            "layout": {"line-cap": "round", "line-join": "round"},
            "paint": {
                "line-color": color,
                "line-width": ["interpolate", ["linear"], ["zoom"], *widths],
            },
        })
    if online:
        # Successful tiles cover the local map. Missing tiles leave it visible.
        sources["osm"] = {
            "type": "raster", "tiles": [OSM_TILES], "tileSize": 256, "maxzoom": 19,
            "attribution": f'<a href="{OSM_URL}">© OpenStreetMap contributors</a>',
        }
        layers.append({"id": "osm", "type": "raster", "source": "osm"})
    return {
        "version": 8,
        "sources": sources,
        "layers": layers,
    }


def month_label(value):
    return date.fromisoformat(value).strftime("%b %Y")


def dollars(value):
    return "No data" if value is None else f"${value:,.0f}"


def annual_change(rents, month):
    if month < 12 or rents[month] is None or not rents[month - 12]:
        return None
    return (rents[month] / rents[month - 12] - 1) * 100


def shape_center(geometry):
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    points = [point for polygon in polygons for point in polygon[0]]
    longitude, latitude = zip(*points)
    return (min(latitude) + max(latitude)) / 2, (min(longitude) + max(longitude)) / 2


def rent_band(rent, matches):
    if not matches:
        return 0
    if rent < 2000:
        return 1
    if rent < 2500:
        return 2
    if rent < 3000:
        return 3
    return 4


def make_map(features, locations, matches, centers, month, selected_zip, style):
    zips = [feature["properties"]["zip"] for feature in features
            if feature["properties"]["zip"] in locations]
    latitude, longitude = centers.get(selected_zip, DEFAULT_VIEW)
    colors = ["#e0e6e9", "#c5e5f4", "#80bde0", "#3987b9", "#18547d"]
    chart = go.Figure(go.Choroplethmap(
        geojson={"type": "FeatureCollection", "features": features},
        below="",
        featureidkey="properties.zip",
        locations=zips,
        z=[rent_band(locations[zip_code]["rents"][month], zip_code in matches) for zip_code in zips],
        zmin=0, zmax=4,
        colorscale=[[index / 4, color] for index, color in enumerate(colors)],
        showscale=False,
        marker_opacity=0.58,
        marker_line_color=["#092d48" if zip_code == selected_zip else "#6a8da3" for zip_code in zips],
        marker_line_width=[3 if zip_code == selected_zip else 1 for zip_code in zips],
        customdata=[[zip_code, locations[zip_code]["city"], dollars(locations[zip_code]["rents"][month])]
                    for zip_code in zips],
        hovertemplate="<b>%{customdata[0]} · %{customdata[1]}</b><br>Typical monthly rent: %{customdata[2]}<extra></extra>",
    ))
    chart.update_layout(
        map={
            "style": style,
            "center": {"lat": latitude, "lon": longitude},
            "zoom": 10.5 if selected_zip in centers else 8.25,
            "uirevision": selected_zip or "greater-seattle",
        },
        height=480,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        clickmode="event+select",
        dragmode="pan",
    )
    return chart


def make_trend(locations, dates, selected_zips, month, span, metric):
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


def directory_rows(locations, month):
    rows = []
    for location in locations:
        change = annual_change(location["rents"], month)
        rows.append({
            "ZIP": location["zip"],
            "City": location["city"],
            "County": location["county"],
            "Typical monthly rent": location["rents"][month],
            "Annual change": None if change is None else round(change, 2),
        })
    return rows


def csv_for(rows, snapshot):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ZIP", "City", "County", "Month", "ZORI (USD)", "Annual change (%)"])
    writer.writerows([
        [row["ZIP"], row["City"], row["County"], snapshot,
         row["Typical monthly rent"], row["Annual change"]]
        for row in rows
    ])
    return output.getvalue()


def initial_preferences(locations):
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
    search = st.session_state.search
    location = locations.get(search)
    if location and st.session_state.county != "All counties":
        if st.session_state.county != location["county"]:
            st.session_state.county = "All counties"
    st.session_state.focused_zip = search if location else ""
    st.session_state.result_sort = "Nearby" if location else "Lowest rent"


def choose_on_map(locations):
    points = st.session_state.rent_map.selection.points
    if not points:
        return
    zip_code = points[-1].get("location")
    if not zip_code and points[-1].get("customdata"):
        zip_code = points[-1]["customdata"][0]
    if zip_code in locations:
        st.session_state.focused_zip = zip_code
        st.session_state.result_sort = "Nearby"


def reset_filters(last_month):
    st.session_state.search = ""
    st.session_state.county = "All counties"
    st.session_state.budget = None
    st.session_state.month = last_month
    st.session_state.focused_zip = ""
    st.session_state.result_sort = "Lowest rent"


def add_comparison(zip_code):
    selected = st.session_state.comparison
    if zip_code and zip_code not in selected and len(selected) < 4:
        st.session_state.comparison = [*selected, zip_code]
        st.toast(f"Added {zip_code} to Compare trends")


def show_rental_map(features, locations, centers, matches, dates, month, sort, basemap):
    focus = st.session_state.focused_zip
    map_column, list_column = st.columns([1.85, 1])
    with map_column:
        basemap_choice = st.radio(
            "Basemap", ["Automatic (OpenStreetMap)", "Offline"], horizontal=True, key="basemap_choice",
        )
        automatic = basemap_choice == "Automatic (OpenStreetMap)"
        latitude, longitude = centers.get(focus, DEFAULT_VIEW)
        online = automatic and osm_available(OSM_TILES, latitude, longitude, 11 if focus in centers else 9)
        if automatic and not online:
            st.caption("OpenStreetMap is unavailable. Showing the offline map.")
        style = basemap_style(basemap, online)
        chart = make_map(features, locations, {row["zip"] for row in matches}, centers, month, focus, style)
        st.plotly_chart(
            chart, key="rent_map", on_select=lambda: choose_on_map(locations),
            selection_mode="points", theme=None,
            alt="Map of Greater Seattle ZIP Code Tabulation Areas shaded by typical monthly rent",
            config={"displaylogo": False, "scrollZoom": False, "showLink": False},
        )
        st.caption("Lighter blue: under $2,000 · Darkest blue: $3,000+ · Gray: outside filters or no data")
        st.caption(f"[2020 U.S. Census ZCTA boundaries]({CENSUS_URL}) · Approximate postal areas")
        st.caption("Local roads and water: U.S. Census Bureau TIGER/Line 2025. Zoom in to see local streets.")
    with list_column:
        st.subheader(f"{len(matches)} matching ZIP codes")
        st.caption(month_label(dates[month]))
        chosen_sort = st.selectbox("Sort results", sort, key="result_sort")
        if chosen_sort == "Nearby" and focus in centers:
            latitude, longitude = centers[focus]
            matches = sorted(matches, key=lambda item: math.dist(
                (latitude, longitude), centers.get(item["zip"], (math.inf, math.inf))
            ))
        else:
            matches = sorted(matches, key=lambda item: item["rents"][month], reverse=chosen_sort == "Highest rent")
        if matches:
            st.dataframe(directory_rows(matches, month), hide_index=True, height=250,
                         column_order=["ZIP", "City", "Typical monthly rent"],
                         column_config={"Typical monthly rent": st.column_config.NumberColumn(format="dollar")})
        else:
            st.info("No matching ZIP codes. Try a higher budget or a wider area.")
        if focus in locations:
            selected = locations[focus]
            rent = selected["rents"][month]
            st.metric(f"{focus} · {selected['city']}", dollars(rent))
            if st.session_state.budget is not None and rent is not None and rent > st.session_state.budget:
                st.caption("Typical rent is above your budget.")
        candidates = [item["zip"] for item in matches]
        if focus and focus not in candidates:
            candidates.insert(0, focus)
        if candidates:
            choice = st.selectbox("ZIP to compare", candidates, index=candidates.index(focus) if focus in candidates else 0,
                                  format_func=lambda code: f"{code} · {locations[code]['city']}")
            label = "In comparison" if choice in st.session_state.comparison else "Add ZIP to comparison"
            full = len(st.session_state.comparison) >= 4
            st.button(label, on_click=add_comparison, args=(choice,), disabled=full or choice in st.session_state.comparison)
            if full:
                st.caption("Remove a ZIP in Compare trends to add another.")


def main():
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

    matches = []
    for location in locations.values():
        rent = location["rents"][month]
        if rent is None or (budget is not None and rent > budget):
            continue
        if county != "All counties" and location["county"] != county:
            continue
        if search in cities and location["city"] != search:
            continue
        matches.append(location)

    map_tab, trends_tab, directory_tab = st.tabs(["Rent map", "Compare trends", "ZIP directory"])
    with map_tab:
        sort = ["Lowest rent", "Highest rent"]
        if st.session_state.focused_zip in centers:
            sort.insert(0, "Nearby")
        elif st.session_state.result_sort == "Nearby":
            st.session_state.result_sort = "Lowest rent"
        show_rental_map(features, locations, centers, matches, dates, month, sort, basemap)
    with trends_tab:
        chosen = st.multiselect("Compare up to four ZIP codes", sorted(locations), key="comparison", max_selections=4,
                                format_func=lambda code: f"{code} · {locations[code]['city']}")
        metric_col, span_col = st.columns(2)
        metric = metric_col.radio("Chart metric", ["Rent ($)", "Annual change (%)", "Indexed (100)"], horizontal=True)
        span = span_col.selectbox("Time range", [12, 36, 60, len(dates)], index=1,
                                  format_func=lambda count: "All months" if count == len(dates) else f"{count // 12} years" if count > 12 else "1 year")
        if chosen:
            chart = make_trend(locations, dates, chosen, month, span, metric)
            if chart.data:
                st.plotly_chart(chart)
            else:
                st.info("No rent observations for the selected ZIP codes and time range.")
        else:
            st.info("Choose a ZIP code to start comparing rents.")
    with directory_tab:
        query = st.text_input("Search ZIP, city, or county").strip().casefold()
        rows = directory_rows([
            item for item in matches
            if not query or any(query in item[field].casefold() for field in ("zip", "city", "county"))
        ], month)
        st.write(f"{len(rows)} matching ZIP codes")
        if rows:
            st.dataframe(rows, hide_index=True, column_config={
                "Typical monthly rent": st.column_config.NumberColumn(format="dollar"),
                "Annual change": st.column_config.NumberColumn(format="%.2f%%"),
            })
            st.download_button("Export CSV", csv_for(rows, dates[month]), f"seattle_rents_{dates[month]}.csv", "text/csv")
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

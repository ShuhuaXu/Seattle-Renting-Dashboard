"""Render the rent map and its ZIP results."""

import gzip
import json
import math
import os
from urllib.request import Request, urlopen

# Load pandas before Plotly looks it up lazily during a Streamlit rerun.
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from seattle_renting_dashboard.rent_trend import add_comparison, dollars, month_label
from seattle_renting_dashboard.zip_directory import directory_rows

# ZIP boundaries and offline roads/water come from Census. Optional live tiles come from OpenStreetMap.
CENSUS_URL = "https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html"
OSM_URL = "https://www.openstreetmap.org/copyright"
OSM_TILES = os.environ.get("SEATTLE_OSM_TILES", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
DEFAULT_VIEW = (47.48, -122.19)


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
    """Compose the offline map style and optionally overlay OpenStreetMap tiles."""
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


# ZIP geometry, rent colors, and Plotly map construction.
def shape_center(geometry):
    """Return the midpoint of a ZIP polygon or multipolygon's bounding box."""
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    points = [point for polygon in polygons for point in polygon[0]]
    longitude, latitude = zip(*points)
    return (min(latitude) + max(latitude)) / 2, (min(longitude) + max(longitude)) / 2


def rent_band(rent, matches):
    """Assign a color band to a ZIP's rent or mark it as excluded."""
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
    """Build the Plotly map with ZIP fills and a highlighted selection."""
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


# Streamlit interaction and the matching-ZIP panel.
def choose_on_map(locations):
    """Focus the ZIP selected on the map and sort nearby results first."""
    points = st.session_state.rent_map.selection.points
    if not points:
        return
    zip_code = points[-1].get("location")
    if not zip_code and points[-1].get("customdata"):
        zip_code = points[-1]["customdata"][0]
    if zip_code in locations:
        st.session_state.focused_zip = zip_code
        st.session_state.result_sort = "Nearby"


def show_rental_map(features, locations, centers, matches, dates, month, basemap):
    """Render the interactive map, matching ZIPs, and comparison picker."""
    focus = st.session_state.focused_zip
    sort = ["Lowest rent", "Highest rent"]
    if focus in centers:
        sort.insert(0, "Nearby")
    elif st.session_state.result_sort == "Nearby":
        st.session_state.result_sort = "Lowest rent"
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
            st.dataframe(pd.DataFrame(directory_rows(matches, month)), hide_index=True, height=250,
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

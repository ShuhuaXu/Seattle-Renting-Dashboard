"""Render the rent map and its ZIP results."""

import gzip
import json
import math
import os
from urllib.request import Request, urlopen

import plotly.graph_objects as go
import streamlit as st

from seattle_renting_dashboard.rent_trend import dollars

# ZIP boundaries and offline roads/water come from Census. Optional live tiles come from OpenStreetMap.
CENSUS_URL = "https://www.census.gov/programs-surveys/geography/guidance/geo-areas/zctas.html"
OSM_URL = "https://www.openstreetmap.org/copyright"
OSM_TILES = os.environ.get("SEATTLE_OSM_TILES", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")
DEFAULT_VIEW = (47.48, -122.19)
RENT_COLORS = ["#e0e6e9", "#c5e5f4", "#80bde0", "#3987b9", "#18547d"]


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


def map_view(centers, focused_zip, search_zips):
    """Fit the searched ZIPs until the user focuses one on the map."""
    if focused_zip in centers:
        return (*centers[focused_zip], 10.5)
    points = [centers[code] for code in search_zips if code in centers]
    if not points:
        return (*DEFAULT_VIEW, 8.25)
    latitudes, longitudes = zip(*points)
    south, north = min(latitudes), max(latitudes)
    west, east = min(longitudes), max(longitudes)
    span = max((north - south) * 1.5, east - west, 0.08)
    return ((south + north) / 2, (west + east) / 2, min(10.5, math.log2(110 / span)))


def make_map(features, locations, visible_zips, view, selected_zip, style, search_zips, *, month):
    """Build the Plotly map with ZIP fills and a highlighted selection."""
    zips = [feature["properties"]["zip"] for feature in features
            if feature["properties"]["zip"] in locations]
    latitude, longitude, zoom = view
    highlighted = {selected_zip} if selected_zip else set(search_zips)
    rents = [locations[code]["rents"][month] if code in visible_zips else None for code in zips]
    chart = go.Figure(go.Choroplethmap(
        geojson={"type": "FeatureCollection", "features": features},
        below="",
        featureidkey="properties.zip",
        locations=zips,
        z=[rent_band(rent, rent is not None) for rent in rents],
        zmin=0, zmax=4,
        colorscale=[[index / 4, color] for index, color in enumerate(RENT_COLORS)],
        showscale=False,
        marker_opacity=0.58,
        marker_line_color=["#092d48" if code in highlighted else "#6a8da3" for code in zips],
        marker_line_width=[3 if code in highlighted else 1 for code in zips],
        customdata=[[code, locations[code]["city"], dollars(rent)] for code, rent in zip(zips, rents)],
        hovertemplate="<b>%{customdata[0]} · %{customdata[1]}</b><br>Typical rent: %{customdata[2]}<extra></extra>",
    ))
    chart.update_layout(
        map={
            "style": style,
            "center": {"lat": latitude, "lon": longitude},
            "zoom": zoom,
            "uirevision": selected_zip or ",".join(search_zips) or "greater-seattle",
        },
        height=480,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        clickmode="event+select",
        dragmode="pan",
    )
    return chart


# Streamlit interaction and the matching-ZIP panel.
def choose_on_map(locations):
    """Focus the ZIP selected on the map."""
    points = st.session_state.rent_map.selection.points
    if not points:
        return
    zip_code = points[-1].get("location")
    if not zip_code and points[-1].get("customdata"):
        zip_code = points[-1]["customdata"][0]
    if zip_code in locations:
        st.session_state.focused_zip = zip_code


def show_rental_map(features, locations, centers, visible_zips, month, basemap, search_zips):
    """Render the map and its basemap control."""
    focus = st.session_state.focused_zip
    offline = st.toggle("Offline map", key="offline_map")
    view = map_view(centers, focus, search_zips)
    latitude, longitude, zoom = view
    online = not offline and osm_available(OSM_TILES, latitude, longitude, round(zoom + 1))
    style = basemap_style(basemap, online)
    chart = make_map(features, locations, visible_zips, view, focus, style, search_zips, month=month)
    st.plotly_chart(
        chart, key="rent_map", on_select=lambda: choose_on_map(locations),
        selection_mode="points", theme=None,
        alt="Greater Seattle ZIP codes shaded by typical monthly rent",
        config={"displaylogo": False, "scrollZoom": False, "showLink": False},
    )
    labels = ["No rent shown", "Under $2k", "$2k–$2.5k", "$2.5k–$3k", "$3k+"]
    with st.container(horizontal=True, gap="small"):
        for color, label in zip(RENT_COLORS, labels):
            st.markdown(f'<span style="color:{color}">■</span> {label}', unsafe_allow_html=True)
    st.caption(f"[2020 U.S. Census ZIP boundaries]({CENSUS_URL}) · U.S. Census TIGER/Line streets and water")

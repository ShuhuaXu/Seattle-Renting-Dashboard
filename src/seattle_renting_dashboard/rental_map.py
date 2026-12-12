"""Show rent prices on a ZIP code map."""

import gzip
import json
import math
import os
from urllib.request import Request, urlopen

import plotly.graph_objects as go
import streamlit as st

from seattle_renting_dashboard.rent_trend import dollars

# Census data draws the local map. OpenStreetMap can add an online background.
OSM_URL = "https://www.openstreetmap.org/copyright"
OSM_TILES = os.environ.get(
    "SEATTLE_OSM_TILES", "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
)
DEFAULT_VIEW = (47.48, -122.19)
RENT_COLORSCALE = ["#62d5e9", "#31afe4", "#337ae1", "#263ac9", "#122278"]
MISSING_COLOR = "#a1a8b3"
BOUNDARY_COLOR = "#94a3b8"
HOTSPOT_BOUNDARY_COLOR = "#cbd5e1"
HIGHLIGHT_COLOR = "#0b4ddb"
MAP_PANEL_HEIGHT = 480


@st.cache_resource
def load_basemap(path, modified):
    """Read the saved roads and water from disk."""
    # The modified value helps Streamlit refresh its cache when the file changes.
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return json.load(source)


@st.cache_data(ttl=30, show_spinner=False)
def osm_available(tile_url, latitude, longitude, zoom):
    """Check whether the online map is available."""
    # Convert the map center into one OpenStreetMap tile number.
    scale = 2**zoom
    x = int((longitude + 180) / 360 * scale)
    y = int((1 - math.asinh(math.tan(math.radians(latitude))) / math.pi) / 2 * scale)
    # A HEAD request checks the file type without downloading the image.
    request = Request(
        tile_url.format(z=zoom, x=x, y=y),
        headers={
            "User-Agent": "SeattleRentingDashboard (+https://github.com/ShuhuaXu/Seattle-Renting-Dashboard)"
        },
        method="HEAD",
    )
    # Network problems should quietly fall back to the offline map.
    try:
        with urlopen(request, timeout=1.5) as response:
            return response.headers.get_content_type() == "image/png"
    except OSError:
        return False


def basemap_style(basemap, online):
    """Choose the colors and layers used behind the ZIP codes."""
    # The saved roads and water share one local GeoJSON source.
    source = "seattle-tiger"
    sources = {source: {"type": "geojson", "data": basemap}}
    # Each road type appears at a useful zoom level and width.
    line_layers = [
        ("local", "#b9bec6", 10.2, [10.2, 0.45, 14, 1.2]),
        ("arterial", "#9da6b2", 7, [7, 0.75, 13, 2.0]),
        ("highway", "#818d9e", 6, [6, 1.0, 13, 2.6]),
    ]
    # Land and water form the bottom of the offline map.
    layers = [
        {"id": "land", "type": "background", "paint": {"background-color": "#f1f2f4"}},
        {
            "id": "water",
            "type": "fill",
            "source": source,
            "filter": ["==", ["get", "kind"], "water"],
            "paint": {"fill-color": "#cbdfea", "fill-outline-color": "#a8c4d3"},
        },
    ]
    # Add one styled line layer for each road type.
    for kind, color, min_zoom, widths in line_layers:
        layers.append(
            {
                "id": kind,
                "type": "line",
                "source": source,
                "minzoom": min_zoom,
                "filter": ["==", ["get", "kind"], kind],
                "layout": {"line-cap": "round", "line-join": "round"},
                "paint": {
                    "line-color": color,
                    "line-width": ["interpolate", ["linear"], ["zoom"], *widths],
                },
            }
        )
    # Online tiles add street names when the internet is available.
    if online:
        # The online map appears above the saved roads when it is available.
        sources["osm"] = {
            "type": "raster",
            "tiles": [OSM_TILES],
            "tileSize": 256,
            "maxzoom": 19,
            "attribution": f'<a href="{OSM_URL}">© OpenStreetMap contributors</a>',
        }
        layers.append(
            {
                "id": "osm",
                "type": "raster",
                "source": "osm",
                "paint": {
                    "raster-saturation": -0.55,
                    "raster-opacity": 0.95,
                    "raster-brightness-min": 0.06,
                },
            }
        )
    return {
        "version": 8,
        "sources": sources,
        "layers": layers,
    }


# These helpers place ZIP codes on the map.
def shape_center(geometry):
    """Find the middle of one ZIP code shape."""
    # A multipolygon stores several polygon lists.
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    # The outside ring is enough to find the overall bounds.
    points = [point for polygon in polygons for point in polygon[0]]
    longitude, latitude = zip(*points)
    return (min(latitude) + max(latitude)) / 2, (min(longitude) + max(longitude)) / 2


def map_view(centers, focused_zip, search_zips):
    """Choose which part of the map should be visible."""
    # A clicked ZIP gets the closest view.
    if focused_zip in centers:
        return (*centers[focused_zip], 10.5)
    # Otherwise, collect the centers of all searched ZIP codes.
    points = [centers[code] for code in search_zips if code in centers]
    if not points:
        return (*DEFAULT_VIEW, 8.25)
    latitudes, longitudes = zip(*points)
    south, north = min(latitudes), max(latitudes)
    west, east = min(longitudes), max(longitudes)
    # A minimum span prevents the map from zooming in too far.
    span = max((north - south) * 1.5, east - west, 0.08)
    return ((south + north) / 2, (west + east) / 2, min(10.5, math.log2(110 / span)))


def _feature_collection(features, codes):
    """Keep only the ZIP code shapes needed for one map layer."""
    # Plotly expects a normal GeoJSON FeatureCollection.
    return {
        "type": "FeatureCollection",
        "features": [
            feature
            for feature in features
            if feature.get("properties", {}).get("zip") in codes
        ],
    }


def _rent_bounds(locations):
    """Find the lowest and highest rent in the data."""
    # Skip missing months when finding the color range.
    history = [
        rent
        for location in locations.values()
        for rent in location["rents"]
        if rent is not None
    ]
    low, high = min(history), max(history)
    # Plotly needs two different endpoints for a valid color range.
    return low, max(high, low + 1)


def make_map(
    features,
    centers,
    locations,
    visible_zips,
    view,
    selected_zip,
    style,
    search_zips,
    *,
    month,
    hotspots=False,
):
    """Build either a ZIP region map or a rent hotspot map."""
    # Start with ZIP codes that are both visible and present in the rent data.
    zips = [code for code in centers if code in visible_zips and code in locations]
    # These values control the first map view and highlighted borders.
    latitude, longitude, zoom = view
    highlighted = {selected_zip} if selected_zip else set(search_zips)
    # Split known rents from missing rents so they can use different colors.
    rents = {code: locations[code]["rents"][month] for code in zips}
    available = [code for code in zips if rents[code] is not None]
    missing = [code for code in zips if rents[code] is None]
    chart = go.Figure()
    low, high = _rent_bounds(locations)

    if hotspots:
        # Keep a very light ZIP outline behind the hotspot dots.
        chart.add_trace(
            go.Choroplethmap(
                geojson=_feature_collection(features, set(zips)),
                featureidkey="properties.zip",
                below="",
                locations=zips,
                z=[0] * len(zips),
                zmin=0,
                zmax=1,
                colorscale=[
                    [0, "rgba(255,255,255,0.10)"],
                    [1, "rgba(255,255,255,0.10)"],
                ],
                marker={"line": {"color": HOTSPOT_BOUNDARY_COLOR, "width": 0.7}},
                showscale=False,
                hoverinfo="skip",
                showlegend=False,
            )
        )

        # Missing rents use gray dots. Known rents use scaled blue dots.
        for codes, has_rent in ((missing, False), (available, True)):
            if not codes:
                continue

            marker = {"size": 7, "color": MISSING_COLOR, "opacity": 0.78}
            if has_rent:
                marker.update(
                    size=[max(7, 13 * math.sqrt(rents[code] / 2000)) for code in codes],
                    color=[rents[code] for code in codes],
                    colorscale=RENT_COLORSCALE,
                    cmin=low,
                    cmax=high,
                    showscale=False,
                )

            chart.add_trace(
                go.Scattermap(
                    lat=[centers[code][0] for code in codes],
                    lon=[centers[code][1] for code in codes],
                    mode="markers",
                    marker=marker,
                    customdata=[
                        [code, locations[code]["city"], dollars(rents[code])]
                        for code in codes
                    ],
                    hovertemplate=(
                        "<b>%{customdata[0]} · %{customdata[1]}</b>"
                        "<br>%{customdata[2]} / month<extra></extra>"
                    ),
                    hoverlabel={
                        "bgcolor": "white",
                        "bordercolor": HIGHLIGHT_COLOR,
                        "font": {"color": "#111827", "size": 13},
                        "align": "left",
                    },
                    showlegend=False,
                )
            )
    else:
        # Missing ZIP codes use one gray color.
        missing_layer = {
            "codes": missing,
            "values": [0] * len(missing),
            "colors": [[0, MISSING_COLOR], [1, MISSING_COLOR]],
            "minimum": 0,
            "maximum": 1,
        }
        # Known rents use the full blue rent scale.
        rent_layer = {
            "codes": available,
            "values": [rents[code] for code in available],
            "colors": RENT_COLORSCALE,
            "minimum": low,
            "maximum": high,
        }

        # Draw the gray layer first, followed by the colored rent layer.
        for layer in (missing_layer, rent_layer):
            codes = layer["codes"]
            if codes:
                chart.add_trace(
                    go.Choroplethmap(
                        geojson=_feature_collection(features, set(codes)),
                        featureidkey="properties.zip",
                        below="",
                        locations=codes,
                        z=layer["values"],
                        zmin=layer["minimum"],
                        zmax=layer["maximum"],
                        colorscale=layer["colors"],
                        showscale=False,
                        marker={
                            "line": {"color": BOUNDARY_COLOR, "width": 0.65},
                            "opacity": 0.42,
                        },
                        customdata=[
                            [code, locations[code]["city"], dollars(rents[code])]
                            for code in codes
                        ],
                        hovertemplate=(
                            "<b>%{customdata[0]} · %{customdata[1]}</b>"
                            "<br>%{customdata[2]} / month<extra></extra>"
                        ),
                        hoverlabel={
                            "bgcolor": "white",
                            "bordercolor": HIGHLIGHT_COLOR,
                            "font": {"color": "#111827", "size": 13},
                            "align": "left",
                        },
                        showlegend=False,
                    )
                )

    # A second map layer adds a blue border around chosen ZIP codes.
    outlined = [code for code in zips if code in highlighted]
    if outlined:
        chart.add_trace(
            go.Choroplethmap(
                geojson=_feature_collection(features, set(outlined)),
                featureidkey="properties.zip",
                below="",
                locations=outlined,
                z=[0] * len(outlined),
                zmin=0,
                zmax=1,
                colorscale=[[0, "rgba(11,77,219,0.05)"], [1, "rgba(11,77,219,0.05)"]],
                marker={"line": {"color": HIGHLIGHT_COLOR, "width": 2}},
                showscale=False,
                hoverinfo="skip",
                showlegend=False,
            )
        )
    # Keep map controls simple and preserve the view across small updates.
    chart.update_layout(
        map={
            "style": style,
            "center": {"lat": latitude, "lon": longitude},
            "zoom": zoom,
            "uirevision": selected_zip or ",".join(search_zips) or "greater-seattle",
        },
        height=MAP_PANEL_HEIGHT,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        clickmode="event+select",
        dragmode="pan",
        hovermode="closest",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return chart


# These functions connect the map to the rest of the page.
def choose_on_map(locations):
    """Remember the ZIP code clicked on the map."""
    # Streamlit stores the most recent selected map points in session state.
    points = st.session_state.rent_map.selection.points
    if not points:
        return
    # Choropleth clicks use location; older point maps used customdata.
    zip_code = points[-1].get("location")
    if not zip_code and points[-1].get("customdata"):
        zip_code = points[-1]["customdata"][0]
    if zip_code in locations:
        st.session_state.focused_zip = zip_code


def show_rental_map(
    locations,
    features,
    centers,
    visible_zips,
    month,
    basemap,
    search_zips,
    *,
    offline,
    hotspots,
):
    """Show the interactive ZIP code rent map."""
    # Search choices decide the center and zoom level.
    focus = st.session_state.focused_zip
    view = map_view(centers, focus, search_zips)
    latitude, longitude, zoom = view
    # Use online street tiles only when the user and network allow them.
    online = not offline and osm_available(
        OSM_TILES, latitude, longitude, round(zoom + 1)
    )
    style = basemap_style(basemap, online)
    # Build the Plotly figure from the current filters and month.
    chart = make_map(
        features,
        centers,
        locations,
        visible_zips,
        view,
        focus,
        style,
        search_zips,
        month=month,
        hotspots=hotspots,
    )
    # A click updates focused_zip through choose_on_map.
    st.plotly_chart(
        chart,
        key="rent_map",
        on_select=lambda: choose_on_map(locations),
        selection_mode="points",
        theme=None,
        alt="Greater Seattle rents shown as ZIP regions or hotspot dots.",
        config={"displaylogo": False, "scrollZoom": False, "showLink": False},
    )
    # The short legend explains both color and missing data.
    explanation = (
        "Larger, darker hotspots indicate higher rent. Light lines show ZIP boundaries."
        if hotspots
        else "Darker ZIP regions indicate higher rent. Light boundaries keep the street map visible."
    )
    has_rent = any(
        locations[code]["rents"][month] is not None
        for code in visible_zips
        if code in locations
    )
    if not has_rent:
        st.caption(explanation)
        return

    # Build a small CSS gradient that matches the Plotly color scale.
    gradient = ", ".join(RENT_COLORSCALE)
    rent_low, rent_high = _rent_bounds(locations)
    low, high = dollars(rent_low), dollars(rent_high)
    st.html(f"""
        <div style="display:grid; gap:6px; padding-top:10px; font-size:0.78rem; line-height:1.4">
            <div role="img" aria-label="Monthly rent scale from {low} to {high}"
                 style="display:flex; align-items:center; gap:0.65rem">
                <span>{low}</span>
                <span style="flex:1; height:0.45rem; border-radius:0.25rem;
                             background:linear-gradient(90deg,{gradient})"></span>
                <span>{high}</span>
            </div>
            <div style="color:#4b5563">{explanation}</div>
        </div>
    """)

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
    """Load and cache offline roads and waterways.

    Args:
        path: str or Path to gzip-compressed GeoJSON.
        modified: File modification time in nanoseconds.

    Returns:
        GeoJSON FeatureCollection dict.

    Raises:
        OSError: File cannot be read or decompressed.
        ValueError: Invalid JSON.
    """
    with gzip.open(path, "rt", encoding="utf-8") as source:
        return json.load(source)


@st.cache_data(ttl=30, show_spinner=False)
def osm_available(tile_url, latitude, longitude, zoom):
    """Check whether an OpenStreetMap tile is available.

    Args:
        tile_url: URL template with z, x, and y placeholders.
        latitude: Latitude in degrees.
        longitude: Longitude in degrees.
        zoom: int tile zoom.

    Returns:
        bool. True if the server responds with a PNG.
    """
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
    """Build the offline style and optionally overlay online tiles.

    Args:
        basemap: GeoJSON FeatureCollection of roads and water.
        online: bool. Add OpenStreetMap tiles.

    Returns:
        MapLibre style dict.
    """
    source = "seattle-tiger"
    sources = {source: {"type": "geojson", "data": basemap}}
    # Each road type appears at a useful zoom level and width.
    line_layers = [
        ("local", "#b9bec6", 10.2, [10.2, 0.45, 14, 1.2]),
        ("arterial", "#9da6b2", 7, [7, 0.75, 13, 2.0]),
        ("highway", "#818d9e", 6, [6, 1.0, 13, 2.6]),
    ]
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
    """Find the midpoint of a ZIP shape's bounding box.

    Args:
        geometry: GeoJSON Polygon or MultiPolygon with (lon, lat) coordinates.

    Returns:
        (latitude, longitude) in degrees.
    """
    # A multipolygon stores several polygon lists.
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    # The outside ring is enough to find the overall bounds.
    points = [point for polygon in polygons for point in polygon[0]]
    longitude, latitude = zip(*points)
    return (min(latitude) + max(latitude)) / 2, (min(longitude) + max(longitude)) / 2


def map_view(centers, focused_zip, search_zips):
    """Choose where the map opens and how far it zooms in.

    Args:
        centers: Dict of ZIP to (latitude, longitude).
        focused_zip: ZIP string or empty string.
        search_zips: Selected ZIP strings.

    Returns:
        (latitude, longitude, zoom). A valid focused ZIP takes priority.
    """
    if focused_zip in centers:
        return (*centers[focused_zip], 10.5)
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
    """Keep the GeoJSON features for the requested ZIPs.

    Args:
        features: List of Features with properties.zip.
        codes: Collection of ZIP strings.

    Returns:
        GeoJSON FeatureCollection dict.
    """
    return {
        "type": "FeatureCollection",
        "features": [
            feature
            for feature in features
            if feature["properties"]["zip"] in codes
        ],
    }


def _rent_bounds(locations):
    """Find a shared color range across all months.

    Args:
        locations: Dict keyed by ZIP, with at least one nonmissing rent across the series.

    Returns:
        (min, max) in $. The range is at least $1 wide.
    """
    history = [
        rent
        for location in locations.values()
        for rent in location["rents"]
        if rent is not None
    ]
    low, high = min(history), max(history)
    # Plotly needs two different endpoints for a valid color range.
    return low, max(high, low + 1)


def _region_trace(features, codes, values, colors, bounds, marker, **hover):
    """Draw one polygon layer for selected ZIPs.

    Args:
        features: List of GeoJSON Features with properties.zip.
        codes: ZIP strings in draw order.
        values: Number used to color each ZIP, in the order of codes.
        colors: Plotly colorscale.
        bounds: (minimum, maximum) fill values.
        marker: Plotly border and opacity settings.
        **hover: Optional Plotly hover options.

    Returns:
        Plotly Choroplethmap trace.
    """
    return go.Choroplethmap(
        geojson=_feature_collection(features, set(codes)),
        featureidkey="properties.zip", below="", locations=codes, z=values,
        zmin=bounds[0], zmax=bounds[1], colorscale=colors, marker=marker,
        showscale=False, showlegend=False, **hover,
    )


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
    """Map one month's typical rent by ZIP.

    Color shows rent. Hotspot mode also uses larger dots for higher rents.

    Args:
        features: List of GeoJSON Features with properties.zip.
        centers: Dict of ZIP to (latitude, longitude).
        locations: Dict keyed by ZIP, with city and rents.
        visible_zips: Collection of ZIPs to draw.
        view: (latitude, longitude, zoom).
        selected_zip: Focused ZIP string or empty string.
        style: MapLibre style dict or name.
        search_zips: Selected ZIP strings.
        month: Index of the month whose rent is drawn on the map.
        hotspots: bool. Use sized dots instead of filling each ZIP area.

    Returns:
        Plotly Figure. Missing rents are gray and selected ZIPs are outlined.
    """
    zips = [code for code in centers if code in visible_zips and code in locations]
    latitude, longitude, zoom = view
    highlighted = {selected_zip} if selected_zip else set(search_zips)
    rents = {code: locations[code]["rents"][month] for code in zips}
    available = [code for code in zips if rents[code] is not None]
    missing = [code for code in zips if rents[code] is None]
    chart = go.Figure()
    low, high = _rent_bounds(locations)
    hover = {
        "hovertemplate": (
            "<b>%{customdata[0]} · %{customdata[1]}</b>"
            "<br>%{customdata[2]} / month<extra></extra>"
        ),
        "hoverlabel": {
            "bgcolor": "white", "bordercolor": HIGHLIGHT_COLOR,
            "font": {"color": "#111827", "size": 13}, "align": "left",
        },
    }

    if hotspots:
        chart.add_trace(_region_trace(
            features, zips, [0] * len(zips), ["rgba(255,255,255,0.10)"] * 2,
            (0, 1), {"line": {"color": HOTSPOT_BOUNDARY_COLOR, "width": 0.7}},
            hoverinfo="skip",
        ))

    for codes, has_rent in ((missing, False), (available, True)):
        if not codes:
            continue
        values = [rents[code] for code in codes] if has_rent else [0] * len(codes)
        colors = RENT_COLORSCALE if has_rent else [MISSING_COLOR] * 2
        bounds = (low, high) if has_rent else (0, 1)
        details = {
            **hover,
            "customdata": [[code, locations[code]["city"], dollars(rents[code])] for code in codes],
        }
        if hotspots:
            marker = {
                "size": [max(7, 13 * math.sqrt(rent / 2000)) for rent in values] if has_rent else 7,
                "color": values if has_rent else MISSING_COLOR,
                "colorscale": colors, "cmin": bounds[0], "cmax": bounds[1],
                "opacity": 0.78, "showscale": False,
            }
            latitudes, longitudes = zip(*(centers[code] for code in codes))
            chart.add_trace(go.Scattermap(
                lat=latitudes, lon=longitudes, mode="markers", marker=marker,
                showlegend=False, **details,
            ))
        else:
            chart.add_trace(_region_trace(
                features, codes, values, colors, bounds,
                {"line": {"color": BOUNDARY_COLOR, "width": 0.65}, "opacity": 0.42},
                **details,
            ))

    outlined = [code for code in zips if code in highlighted]
    if outlined:
        chart.add_trace(_region_trace(
            features, outlined, [0] * len(outlined), ["rgba(11,77,219,0.05)"] * 2,
            (0, 1), {"line": {"color": HIGHLIGHT_COLOR, "width": 2}},
            hoverinfo="skip",
        ))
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
    """Save the ZIP from the latest map selection in session state.

    Args:
        locations: Dict keyed by valid ZIP strings.
    """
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
    """Render the interactive rent map and legend in Streamlit.

    Args:
        locations: Dict keyed by ZIP, with city and rents.
        features: List of GeoJSON Features with properties.zip.
        centers: Dict of ZIP to (latitude, longitude).
        visible_zips: ZIPs to draw.
        month: Index of the month whose rent is drawn on the map.
        basemap: Offline roads and water as a GeoJSON FeatureCollection.
        search_zips: Selected ZIP strings.
        offline: bool. Disable online tiles.
        hotspots: bool. Draw rent markers.
    """
    focus = st.session_state.focused_zip
    view = map_view(centers, focus, search_zips)
    latitude, longitude, zoom = view
    online = not offline and osm_available(
        OSM_TILES, latitude, longitude, round(zoom + 1)
    )
    style = basemap_style(basemap, online)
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
    st.plotly_chart(
        chart,
        key="rent_map",
        on_select=lambda: choose_on_map(locations),
        selection_mode="points",
        theme=None,
        alt="Greater Seattle rents shown as ZIP regions or hotspot dots.",
        config={"displaylogo": False, "scrollZoom": False, "showLink": False},
    )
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

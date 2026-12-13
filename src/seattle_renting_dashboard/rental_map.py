"""Show rent prices on a ZIP code map."""

import gzip
import json
import math
import os
from urllib.request import Request, urlopen

import plotly.graph_objects as go
import streamlit as st

from seattle_renting_dashboard.rent_trend import dollars

# The offline map uses Census roads and waterways.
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
        dict shaped like {"type": "FeatureCollection", "features": [...]}.

    Raises:
        OSError: File cannot be read or decompressed.
        ValueError: Invalid JSON.
    """
    # The file timestamp refreshes Streamlit's cache when the basemap changes.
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
        True if the tile responds as a PNG, False otherwise or on network error.
    """
    # Find the online tile that covers the map center.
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
    try:
        with urlopen(request, timeout=1.5) as response:
            return response.headers.get_content_type() == "image/png"
    except OSError:
        return False


def basemap_style(basemap, online):
    """Build the offline style and optionally overlay online tiles.

    The base layers draw Census water and roads. Major roads appear at lower
    zoom levels. Online mode adds OpenStreetMap tiles above the local layers.

    Args:
        basemap: GeoJSON FeatureCollection of roads and water.
        online: bool. Add OpenStreetMap tiles.

    Returns:
        MapLibre style dict with `version`, `sources`, and `layers`.
    """
    source = "seattle-tiger"
    sources = {source: {"type": "geojson", "data": basemap}}
    # Highways appear before local roads as the user zooms in.
    line_layers = [
        ("local", "#b9bec6", 10.2, [10.2, 0.45, 14, 1.2]),
        ("arterial", "#9da6b2", 7, [7, 0.75, 13, 2.0]),
        ("highway", "#818d9e", 6, [6, 1.0, 13, 2.6]),
    ]
    # Draw land and water underneath the road layers.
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
    # Put online tiles over the local roads and water when available.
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


def shape_center(geometry):
    """Find the midpoint of a ZIP shape's bounding box.

    Args:
        geometry: GeoJSON Polygon or MultiPolygon with (lon, lat) coordinates.

    Returns:
        (latitude, longitude) in degrees.
    """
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
        (latitude, longitude, zoom). Centers on the focused ZIP if known,
        otherwise fits the selected ZIPs with known coordinates. With none,
        returns the default Seattle view.
    """
    # A clicked ZIP takes priority over the search results.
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
        dict shaped like {"type": "FeatureCollection", "features": [...]}.
    """
    # Each map layer gets only the boundaries it needs.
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
        (lowest rent, highest rent) in $. Missing rents are ignored.
        The upper limit is raised if needed to keep a $1 minimum range.
    """
    # Use known rents from all months to set the color scale.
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
    # Plotly matches each rent value to its boundary using the ZIP code.
    return go.Choroplethmap(
        geojson=_feature_collection(features, set(codes)),
        featureidkey="properties.zip", below="", locations=codes, z=values,
        zmin=bounds[0], zmax=bounds[1], colorscale=colors, marker=marker,
        showscale=False, showlegend=False, **hover,
    )


def _outline_trace(features, codes, fill, line_color, width):
    """Draw ZIP borders without hover labels.

    Args:
        features: GeoJSON features with properties.zip.
        codes: ZIP strings to outline.
        fill: CSS fill color, usually translucent.
        line_color: CSS border color.
        width: Border width in pixels.

    Returns:
        Plotly Choroplethmap trace.
    """
    # Every ZIP in an outline layer uses the same fill and border.
    marker = {"line": {"color": line_color, "width": width}}
    return _region_trace(
        features, codes, [0] * len(codes), [fill] * 2, (0, 1), marker, hoverinfo="skip",
    )


def _hotspot_trace(centers, codes, values, colors, bounds, has_rent, **hover):
    """Draw rental dots at ZIP centers.

    Args:
        centers: Dict of ZIP to (latitude, longitude).
        codes: Nonempty list of ZIP strings.
        values: Rent in $ for each ZIP, or zeros for the missing-rent layer.
        colors: Plotly colorscale.
        bounds: (minimum, maximum) color values.
        has_rent: Whether to size and color dots by rent. Otherwise dots are gray.
        **hover: Plotly hover labels and data.

    Returns:
        Plotly Scattermap trace.
    """
    # Dot area grows with rent. ZIPs with no rent use small gray dots.
    marker = {
        "size": [max(7, 13 * math.sqrt(rent / 2000)) for rent in values] if has_rent else 7,
        "color": values if has_rent else MISSING_COLOR,
        "colorscale": colors, "cmin": bounds[0], "cmax": bounds[1],
        "opacity": 0.78, "showscale": False,
    }
    latitudes, longitudes = zip(*(centers[code] for code in codes))
    return go.Scattermap(
        lat=latitudes, lon=longitudes, mode="markers", marker=marker,
        showlegend=False, **hover,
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

    The map shows rent by coloring ZIP areas or, in hotspot mode, sizing and
    coloring dots at ZIP centers. Darker colors mean higher rents. Gray means
    no rent data for the selected month.
    A blue outline marks the clicked ZIP or, if none, the searched ZIPs.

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
        Plotly Figure with rent layers, selection outlines, and the requested view.
    """
    # Only draw ZIPs with both a map center and a rent record.
    zips = [code for code in centers if code in visible_zips and code in locations]
    latitude, longitude, zoom = view
    highlighted = {selected_zip} if selected_zip else set(search_zips)
    rents = {code: locations[code]["rents"][month] for code in zips}
    available = [code for code in zips if rents[code] is not None]
    missing = [code for code in zips if rents[code] is None]
    chart = go.Figure()
    # Darker colors indicate higher rents.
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

    # Faint borders show the ZIP areas behind the hotspot dots.
    if hotspots:
        chart.add_trace(_outline_trace(features, zips, "rgba(255,255,255,0.10)", HOTSPOT_BOUNDARY_COLOR, 0.7))

    # Gray means no rent data for the selected month.
    for codes, has_rent in ((missing, False), (available, True)):
        if not codes:
            continue
        values = [rents[code] for code in codes] if has_rent else [0] * len(codes)
        colors = RENT_COLORSCALE if has_rent else [MISSING_COLOR] * 2
        bounds = (low, high) if has_rent else (0, 1)
        customdata = [[code, locations[code]["city"], dollars(rents[code])] for code in codes]
        details = dict(hover, customdata=customdata)
        if hotspots:
            trace = _hotspot_trace(centers, codes, values, colors, bounds, has_rent, **details)
        else:
            marker = {"line": {"color": BOUNDARY_COLOR, "width": 0.65}, "opacity": 0.42}
            trace = _region_trace(features, codes, values, colors, bounds, marker, **details)
        chart.add_trace(trace)

    # Blue borders mark the clicked ZIP or the ZIPs chosen in search.
    outlined = [code for code in zips if code in highlighted]
    if outlined:
        chart.add_trace(_outline_trace(features, outlined, "rgba(11,77,219,0.05)", HIGHLIGHT_COLOR, 2))
    # Keep the current pan and zoom until the ZIP selection changes.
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


def choose_on_map(locations):
    """Save the ZIP from the latest map selection in session state.

    Args:
        locations: Dict keyed by valid ZIP strings.
    """
    # Ignore empty selections, such as when the user clears a map click.
    points = st.session_state.rent_map.selection.points
    if not points:
        return
    # Filled areas return the ZIP as location. Hotspots return it in customdata.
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

    Use the offline map if online tiles are disabled or unavailable. Clicking
    a ZIP updates the map focus. Show the color scale only when the filtered
    view has rent data for the selected month.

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
    # Start the map at the clicked ZIP or the current search area.
    focus = st.session_state.focused_zip
    view = map_view(centers, focus, search_zips)
    latitude, longitude, zoom = view
    # Use the bundled basemap when offline mode is on or online tiles fail.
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
    # Let users click a ZIP to move the map focus.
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
    # Hide the color scale when the filtered view has no rent values.
    has_rent = any(
        locations[code]["rents"][month] is not None
        for code in visible_zips
        if code in locations
    )
    if not has_rent:
        st.caption(explanation)
        return

    # Draw the map legend with the rent range and the same colors as the map.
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

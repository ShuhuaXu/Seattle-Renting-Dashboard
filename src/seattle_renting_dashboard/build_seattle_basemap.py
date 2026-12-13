"""Build a small offline map for the dashboard.

The source files come from the U.S. Census Bureau. The project README explains
which six files are needed.
"""

import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path

import shapefile
from shapely import clip_by_rect, make_valid
from shapely.geometry import MultiLineString, mapping, shape
from shapely.ops import linemerge

DATA = Path(__file__).resolve().parents[2] / "data"
# These are the Census codes for King, Pierce, and Snohomish counties.
COUNTIES = ("53033", "53053", "53061")
ROAD_TYPES = {"S1100": "highway", "S1200": "arterial", "S1400": "local"}
YEAR = 2025


def area_bounds():
    """Get the padded extent of the saved ZIP boundaries.

    Returns:
        (west, south, east, north) in degrees.
    """
    # Use the ZIP boundaries to decide how much of the basemap to keep.
    features = json.loads((DATA / "zcta_seattle.geojson").read_text(encoding="utf-8"))[
        "features"
    ]
    bounds = [shape(feature["geometry"]).bounds for feature in features]
    # Add a small margin so roads do not stop at the ZIP border.
    return (
        min(box[0] for box in bounds) - 0.10,
        min(box[1] for box in bounds) - 0.10,
        max(box[2] for box in bounds) + 0.10,
        max(box[3] for box in bounds) + 0.10,
    )


def overlaps(box, limits):
    """Check whether two rectangles touch or overlap.

    Args:
        box: Feature bounds (west, south, east, north).
        limits: Clipping bounds in the same order.

    Returns:
        bool.
    """
    # Touching edges count as overlap.
    return (
        box[0] <= limits[2]
        and box[2] >= limits[0]
        and box[1] <= limits[3]
        and box[3] >= limits[1]
    )


def parts(geometry, kind):
    """Yield nonempty geometry components of the requested type.

    Args:
        geometry: Shapely geometry or collection.
        kind: Geometry type string, e.g. Polygon.

    Yields:
        Matching Shapely geometries.
    """
    # Skip empty shapes and look inside collections for matching parts.
    if geometry.is_empty:
        return
    if geometry.geom_type == kind:
        yield geometry
    elif hasattr(geometry, "geoms"):
        # A group may contain more groups, so check each part again.
        for item in geometry.geoms:
            yield from parts(item, kind)


def rounded(coordinates):
    """Round coordinates to five decimal places.

    Args:
        coordinates: Number or nested list or tuple of numbers.

    Returns:
        Rounded number or nested lists.
    """
    # Keep the shape of the coordinate lists while rounding each number.
    if isinstance(coordinates, (tuple, list)):
        return [rounded(item) for item in coordinates]
    return round(coordinates, 5)


def feature(geometry, kind):
    """Encode a shape as GeoJSON with rounded coordinates.

    Args:
        geometry: Shapely geometry.
        kind: str stored in properties.kind.

    Returns:
        GeoJSON Feature dict.
    """
    # Keep the GeoJSON geometry and round its coordinates to save space.
    geometry_data = mapping(geometry)
    # Shorter coordinates make the saved map much smaller.
    geometry_data["coordinates"] = rounded(geometry_data["coordinates"])
    return {"type": "Feature", "properties": {"kind": kind}, "geometry": geometry_data}


# The next two functions make roads and water small enough for a web map.
def roads(folder, limits):
    """Read and simplify Census road lines.

    Keep highways, arterials, and named local roads. Clip them to the map
    bounds, then merge and simplify lines by road type within each county.

    Args:
        folder: Path to the county road archives.
        limits: (west, south, east, north) clipping bounds.

    Yields:
        GeoJSON LineString features for local, arterial, and highway roads.
    """
    for county in COUNTIES:
        # Group each county's road segments by how they appear on the map.
        lines = defaultdict(list)
        with shapefile.Reader(str(folder / f"tl_{YEAR}_{county}_roads.zip")) as dataset:
            for row in dataset.iterShapeRecords(fields=["MTFCC", "FULLNAME"]):
                kind = ROAD_TYPES.get(row.record["MTFCC"])
                # Keep highways, arterials, and named local roads.
                if not kind or (kind == "local" and not row.record["FULLNAME"].strip()):
                    continue
                if not overlaps(row.shape.bbox, limits):
                    continue
                # Cut long roads at the edge of the map.
                geometry = clip_by_rect(shape(row.shape.__geo_interface__), *limits)
                lines[kind].extend(parts(geometry, "LineString"))
        for kind, segments in sorted(lines.items()):
            # Merge connected segments before simplifying the lines.
            merged = linemerge(MultiLineString(segments))
            simplified = merged.simplify(0.00012, preserve_topology=False)
            for line in parts(simplified, "LineString"):
                yield feature(line, kind)


def water(folder, limits):
    """Read and simplify Census water polygons.

    Repair, clip, and simplify water shapes. Skip polygons below the minimum
    area before or after clipping.

    Args:
        folder: Path to the county water archives.
        limits: (west, south, east, north) clipping bounds.

    Yields:
        GeoJSON Polygon features for water areas.
    """
    for county in COUNTIES:
        with shapefile.Reader(
            str(folder / f"tl_{YEAR}_{county}_areawater.zip")
        ) as dataset:
            for record in dataset.iterShapes():
                # Keep water within the map bounds and drop very small polygons.
                if not overlaps(record.bbox, limits):
                    continue
                geometry = shape(record.__geo_interface__)
                if geometry.area < 0.000012:
                    continue
                # Repair, crop, and simplify each useful water shape.
                geometry = clip_by_rect(make_valid(geometry), *limits).simplify(0.00015)
                for polygon in parts(geometry, "Polygon"):
                    if polygon.area >= 0.000012:
                        yield feature(polygon, "water")


def main():
    """Build the compressed offline basemap from CLI arguments.

    Read the Census ZIP archives from the input folder, clip roads and water
    to the dashboard's ZIP bounds, then write one gzip-compressed GeoJSON file.
    """
    # Read the input folder and optional output path.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "tiger_folder",
        type=Path,
        help="Folder containing the downloaded Census ZIP archives",
    )
    parser.add_argument(
        "--output", type=Path, default=DATA / "seattle_basemap.geojson.gz"
    )
    args = parser.parse_args()
    # Combine water and roads in the offline map file.
    limits = area_bounds()
    collection = {
        "type": "FeatureCollection",
        "features": [
            *water(args.tiger_folder, limits),
            *roads(args.tiger_folder, limits),
        ],
    }
    # Remove extra spaces and compress the finished map.
    payload = json.dumps(collection, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )
    args.output.write_bytes(gzip.compress(payload, mtime=0))
    print(
        f"Saved {len(collection['features']):,} features to {args.output} ({args.output.stat().st_size:,} bytes)"
    )


if __name__ == "__main__":
    main()

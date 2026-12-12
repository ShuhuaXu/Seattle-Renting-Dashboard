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
    """Find the rectangle that contains every ZIP code on the map."""
    # Read the ZIP shapes that the dashboard already uses.
    features = json.loads((DATA / "zcta_seattle.geojson").read_text(encoding="utf-8"))[
        "features"
    ]
    # Find the outside edge of every ZIP shape.
    bounds = [shape(feature["geometry"]).bounds for feature in features]
    # Add a small margin so roads do not stop at the ZIP border.
    return (
        min(box[0] for box in bounds) - 0.10,
        min(box[1] for box in bounds) - 0.10,
        max(box[2] for box in bounds) + 0.10,
        max(box[3] for box in bounds) + 0.10,
    )


def overlaps(box, limits):
    """Return True when two map rectangles touch or overlap."""
    # Each check compares one side of the two rectangles.
    return (
        box[0] <= limits[2]
        and box[2] >= limits[0]
        and box[1] <= limits[3]
        and box[3] >= limits[1]
    )


def parts(geometry, kind):
    """Return each usable shape of the requested kind."""
    # Empty shapes have nothing useful to draw.
    if geometry.is_empty:
        return
    # A matching shape can be returned right away.
    if geometry.geom_type == kind:
        yield geometry
    elif hasattr(geometry, "geoms"):
        # A group may contain more groups, so check each part again.
        for item in geometry.geoms:
            yield from parts(item, kind)


def rounded(coordinates):
    """Round every map coordinate to five decimal places."""
    # Coordinate lists can be nested several levels deep.
    if isinstance(coordinates, (tuple, list)):
        return [rounded(item) for item in coordinates]
    # The final value is one longitude or latitude number.
    return round(coordinates, 5)


def feature(geometry, kind):
    """Turn one map shape into GeoJSON data."""
    # Shapely knows how to make the basic GeoJSON structure.
    geometry_data = mapping(geometry)
    # Shorter coordinates make the saved map much smaller.
    geometry_data["coordinates"] = rounded(geometry_data["coordinates"])
    return {"type": "Feature", "properties": {"kind": kind}, "geometry": geometry_data}


# The next two functions make roads and water small enough for a web map.
def roads(folder, limits):
    """Read the road files and return simple road lines for the map."""
    # Each county has its own Census road file.
    for county in COUNTIES:
        # Keep highway, arterial, and local roads in separate groups.
        lines = defaultdict(list)
        with shapefile.Reader(str(folder / f"tl_{YEAR}_{county}_roads.zip")) as dataset:
            for row in dataset.iterShapeRecords(fields=["MTFCC", "FULLNAME"]):
                kind = ROAD_TYPES.get(row.record["MTFCC"])
                # Ignore road types that the dashboard does not draw.
                if not kind or (kind == "local" and not row.record["FULLNAME"].strip()):
                    continue
                # Ignore roads that are outside the Seattle map.
                if not overlaps(row.shape.bbox, limits):
                    continue
                # Cut long roads at the edge of the map.
                geometry = clip_by_rect(shape(row.shape.__geo_interface__), *limits)
                lines[kind].extend(parts(geometry, "LineString"))
        for kind, segments in sorted(lines.items()):
            # Join nearby pieces before making the lines simpler.
            merged = linemerge(MultiLineString(segments))
            simplified = merged.simplify(0.00012, preserve_topology=False)
            for line in parts(simplified, "LineString"):
                yield feature(line, kind)


def water(folder, limits):
    """Read the water files and return simple water shapes for the map."""
    # Each county has its own Census water file.
    for county in COUNTIES:
        with shapefile.Reader(
            str(folder / f"tl_{YEAR}_{county}_areawater.zip")
        ) as dataset:
            for record in dataset.iterShapes():
                # Skip water that is outside the visible map.
                if not overlaps(record.bbox, limits):
                    continue
                geometry = shape(record.__geo_interface__)
                # Tiny ponds add file size but are hard to see.
                if geometry.area < 0.000012:
                    continue
                # Repair, crop, and simplify each useful water shape.
                geometry = clip_by_rect(make_valid(geometry), *limits).simplify(0.00015)
                for polygon in parts(geometry, "Polygon"):
                    if polygon.area >= 0.000012:
                        yield feature(polygon, "water")


def main():
    """Create the compressed offline map file."""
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
    # Build one GeoJSON list containing water first and roads second.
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

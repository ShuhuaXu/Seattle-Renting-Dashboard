"""Build the dashboard's offline basemap from downloaded Census TIGER/Line files.

Requires pyshp and Shapely. See the project README for the six source files.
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


DATA = Path(__file__).resolve().parents[1] / "data"
# Census TIGER/Line 2025 ROADS and AREAWATER archives for King, Pierce, and Snohomish.
COUNTIES = ("53033", "53053", "53061")
ROAD_TYPES = {"S1100": "highway", "S1200": "arterial", "S1400": "local"}
YEAR = 2025


def area_bounds():
    """Find a padded clipping rectangle using the generated Census ZIP polygons."""
    features = json.loads((DATA / "zcta_seattle.geojson").read_text(encoding="utf-8"))["features"]
    bounds = [shape(feature["geometry"]).bounds for feature in features]
    return (
        min(box[0] for box in bounds) - 0.10,
        min(box[1] for box in bounds) - 0.10,
        max(box[2] for box in bounds) + 0.10,
        max(box[3] for box in bounds) + 0.10,
    )


def overlaps(box, limits):
    """Check whether a source feature's bounding box overlaps the map extent."""
    return box[0] <= limits[2] and box[2] >= limits[0] and box[1] <= limits[3] and box[3] >= limits[1]


def parts(geometry, kind):
    """Yield nonempty components of the requested geometry type."""
    if geometry.is_empty:
        return
    if geometry.geom_type == kind:
        yield geometry
    elif hasattr(geometry, "geoms"):
        for item in geometry.geoms:
            yield from parts(item, kind)


def rounded(coordinates):
    """Round nested coordinate arrays to five decimal places."""
    if isinstance(coordinates, (tuple, list)):
        return [rounded(item) for item in coordinates]
    return round(coordinates, 5)


def feature(geometry, kind):
    """Encode a Shapely geometry and its map category as a GeoJSON feature."""
    geometry_data = mapping(geometry)
    geometry_data["coordinates"] = rounded(geometry_data["coordinates"])
    return {"type": "Feature", "properties": {"kind": kind}, "geometry": geometry_data}


# Convert road networks and area hydrography into compact display geometry.
def roads(folder, limits):
    """Clip, merge, and simplify TIGER/Line roads into display features."""
    for county in COUNTIES:
        lines = defaultdict(list)
        with shapefile.Reader(str(folder / f"tl_{YEAR}_{county}_roads.zip")) as dataset:
            for row in dataset.iterShapeRecords(fields=["MTFCC", "FULLNAME"]):
                kind = ROAD_TYPES.get(row.record["MTFCC"])
                if not kind or (kind == "local" and not row.record["FULLNAME"].strip()):
                    continue
                if not overlaps(row.shape.bbox, limits):
                    continue
                geometry = clip_by_rect(shape(row.shape.__geo_interface__), *limits)
                lines[kind].extend(parts(geometry, "LineString"))
        for kind, segments in sorted(lines.items()):
            merged = linemerge(MultiLineString(segments))
            simplified = merged.simplify(0.00012, preserve_topology=False)
            for line in parts(simplified, "LineString"):
                yield feature(line, kind)


def water(folder, limits):
    """Clip and simplify TIGER/Line area hydrography into water polygons."""
    for county in COUNTIES:
        with shapefile.Reader(str(folder / f"tl_{YEAR}_{county}_areawater.zip")) as dataset:
            for record in dataset.iterShapes():
                if not overlaps(record.bbox, limits):
                    continue
                geometry = shape(record.__geo_interface__)
                if geometry.area < 0.000012:
                    continue
                geometry = clip_by_rect(make_valid(geometry), *limits).simplify(0.00015)
                for polygon in parts(geometry, "Polygon"):
                    if polygon.area >= 0.000012:
                        yield feature(polygon, "water")


def main():
    """Build and gzip an offline GeoJSON basemap from six county archives."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tiger_folder", type=Path, help="Folder containing the downloaded Census ZIP archives")
    parser.add_argument("--output", type=Path, default=DATA / "seattle_basemap.geojson.gz")
    args = parser.parse_args()
    limits = area_bounds()
    collection = {
        "type": "FeatureCollection",
        "features": [*water(args.tiger_folder, limits), *roads(args.tiger_folder, limits)],
    }
    payload = json.dumps(collection, separators=(",", ":"), allow_nan=False).encode("utf-8")
    args.output.write_bytes(gzip.compress(payload, mtime=0))
    print(f"Saved {len(collection['features']):,} features to {args.output} ({args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

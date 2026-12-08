"""Build the dashboard's ZIP geometry from the Census 2020 TIGERweb layer.

Read ZIP codes from the processed Zillow rent data, query the official Census
boundaries, and save the simplified polygons as data/zcta_seattle.geojson.
"""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

DATA = Path(__file__).resolve().parents[1] / "data"
# The Census Bureau's 2020 ZCTA layer provides polygons keyed by GEOID.
CENSUS_LAYER = "https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/tigerWMS_Census2020/MapServer/84"


def fetch_boundaries(zip_codes):
    """Request matching Census polygons in WGS84 longitude and latitude."""
    if not zip_codes or any(not re.fullmatch(r"[0-9]{5}", code) for code in zip_codes):
        raise ValueError("Expected a nonempty list of five-digit ZIP codes")

    features = {}
    # Keep GET requests short and simplify the coordinates for interactive maps.
    codes = sorted(set(zip_codes))
    for start in range(0, len(codes), 50):
        batch = codes[start:start + 50]
        quoted = ", ".join(f"'{code}'" for code in batch)
        params = urlencode({
            "where": f"GEOID IN ({quoted})",
            "outFields": "GEOID",
            "outSR": 4326,
            "maxAllowableOffset": 0.0002,
            "geometryPrecision": 5,
            "f": "geojson",
        })
        with urlopen(f"{CENSUS_LAYER}/query?{params}", timeout=60) as response:
            payload = json.load(response)
        if "error" in payload or payload.get("exceededTransferLimit"):
            raise ValueError(f"Incomplete Census response: {payload.get('error', 'transfer limit exceeded')}")
        for feature in payload["features"]:
            code = feature["properties"]["GEOID"]
            if feature["geometry"] and feature["geometry"]["type"] in {"Polygon", "MultiPolygon"}:
                features[code] = {
                    "type": "Feature",
                    "properties": {"zip": code},
                    "geometry": feature["geometry"],
                }
    return {"type": "FeatureCollection", "features": [features[code] for code in sorted(features)]}


def main():
    """Read the rent ZIP list, build the boundary file, and report coverage."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rents", type=Path, default=DATA / "zori_seattle.json")
    parser.add_argument("--output", type=Path, default=DATA / "zcta_seattle.geojson")
    args = parser.parse_args()

    rents = json.loads(args.rents.read_text(encoding="utf-8"))
    zip_codes = {location["zip"] for location in rents["locations"]}
    boundaries = fetch_boundaries(zip_codes)
    mapped = {feature["properties"]["zip"] for feature in boundaries["features"]}
    if not mapped:
        parser.error("The Census layer returned no matching ZIP boundaries.")
    if missing := sorted(zip_codes - mapped):
        print(f"No Census polygon for: {', '.join(missing)}")
    args.output.write_text(json.dumps(boundaries, separators=(",", ":")), encoding="utf-8")
    print(f"Saved {len(mapped)} ZIP boundaries to {args.output}")


if __name__ == "__main__":
    main()

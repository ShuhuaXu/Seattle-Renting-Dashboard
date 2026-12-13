"""Download ZIP code borders for the dashboard map.

The ZIP list comes from the processed rent data. The border shapes come from
the U.S. Census Bureau.
"""

import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

DATA = Path(__file__).resolve().parents[2] / "data"
# This Census web address provides the 2020 ZIP code shapes.
CENSUS_LAYER = "https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/tigerWMS_Census2020/MapServer/84"


def fetch_boundaries(zip_codes):
    """Fetch simplified ZIP boundaries from Census TIGERweb.

    Request up to 50 ZIPs at a time. Keep polygons and multipolygons, rename
    the Census GEOID to properties.zip, and return features sorted by ZIP.

    Args:
        zip_codes: Nonempty collection of five-digit strings.

    Returns:
        GeoJSON FeatureCollection keyed by properties.zip. Missing shapes are omitted.

    Raises:
        ValueError: Invalid ZIPs or incomplete Census response.
        OSError: Census request failed.
    """
    # Check ZIP strings before sending them to Census.
    if not zip_codes or any(not re.fullmatch(r"[0-9]{5}", code) for code in zip_codes):
        raise ValueError("Expected a nonempty list of five-digit ZIP codes")

    # Collect the returned boundaries by ZIP to avoid duplicate shapes.
    features = {}
    # Send each distinct ZIP once, in batches of up to 50.
    codes = sorted(set(zip_codes))
    for start in range(0, len(codes), 50):
        # Request simplified boundaries in longitude and latitude.
        batch = codes[start : start + 50]
        quoted = ", ".join(f"'{code}'" for code in batch)
        params = urlencode(
            {
                "where": f"GEOID IN ({quoted})",
                "outFields": "GEOID",
                "outSR": 4326,
                "maxAllowableOffset": 0.0002,
                "geometryPrecision": 5,
                "f": "geojson",
            }
        )
        with urlopen(f"{CENSUS_LAYER}/query?{params}", timeout=60) as response:
            payload = json.load(response)
        # Never save a response that the Census service says is incomplete.
        if "error" in payload or payload.get("exceededTransferLimit"):
            raise ValueError(
                f"Incomplete Census response: {payload.get('error', 'transfer limit exceeded')}"
            )
        # Save each returned ZIP polygon under the code used by the map.
        for feature in payload["features"]:
            code = feature["properties"]["GEOID"]
            if feature["geometry"] and feature["geometry"]["type"] in {
                "Polygon",
                "MultiPolygon",
            }:
                features[code] = {
                    "type": "Feature",
                    "properties": {"zip": code},
                    "geometry": feature["geometry"],
                }
    # Sorting makes the saved file stable from one run to the next.
    return {
        "type": "FeatureCollection",
        "features": [features[code] for code in sorted(features)],
    }


def main():
    """Save Census ZIP boundaries for the rent dataset to GeoJSON.

    Read ZIPs from --rents and write their shapes to --output. Print ZIPs
    without a Census polygon. Exit with an error if no shapes match.
    """
    # Read the rent file path and the output path.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rents", type=Path, default=DATA / "zori_seattle.json")
    parser.add_argument("--output", type=Path, default=DATA / "zcta_seattle.geojson")
    args = parser.parse_args()

    # The rent file tells us exactly which ZIP codes are needed.
    rents = json.loads(args.rents.read_text(encoding="utf-8"))
    zip_codes = {location["zip"] for location in rents["locations"]}
    boundaries = fetch_boundaries(zip_codes)
    mapped = {feature["properties"]["zip"] for feature in boundaries["features"]}
    # Stop before writing if no ZIP shapes matched.
    if not mapped:
        parser.error("The Census layer returned no matching ZIP boundaries.")
    # Report ZIPs that the map cannot draw.
    missing = sorted(zip_codes - mapped)
    if missing:
        print(f"No Census polygon for: {', '.join(missing)}")
    # Save compact JSON because map files can be large.
    args.output.write_text(
        json.dumps(boundaries, separators=(",", ":")), encoding="utf-8"
    )
    print(f"Saved {len(mapped)} ZIP boundaries to {args.output}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Convert Zillow ZIP-level single-family/condo ZORI into dashboard JSON.

Read an original Zillow Research CSV or the archived Apple Numbers workbook,
keep the Seattle metro series, and write data/zori_seattle.json. The optional
numbers-parser dependency is only needed for .numbers input.
"""

import argparse
import csv
import json
import pathlib
import re
from datetime import date

# Source: Zillow Research, ZIP-level ZORI for single-family homes and condos.
SOURCE_URL = "https://www.zillow.com/research/data/"
METRO = "Seattle-Tacoma-Bellevue, WA"
ROOT = pathlib.Path(__file__).resolve().parents[1]
REQUIRED_FIELDS = ("RegionID", "RegionName", "State", "City", "Metro", "CountyName")


class RentSourceError(ValueError):
    """Report a missing dependency or an unsupported rent source format."""


def numbers_text(value):
    """Normalize workbook cells to the same strings used by the CSV reader."""
    if value is None:
        return ""
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def read_numbers(source):
    """Find the Zillow table and yield its header followed by normalized rows."""
    try:
        from numbers_parser import Document
    except ImportError as error:
        raise RentSourceError("Install numbers-parser to read .numbers files.") from error

    for sheet in Document(source).sheets:
        for table in sheet.tables:
            rows = table.iter_rows(values_only=True)
            header = [numbers_text(value).strip() for value in next(rows, ())]
            if set(REQUIRED_FIELDS).issubset(header):
                yield header
                yield from ([numbers_text(value) for value in row] for row in rows)
                return
    raise RentSourceError("No Zillow table with the required fields was found in the workbook.")


def read_source(source):
    """Yield input rows from the original CSV or the archived Numbers file."""
    suffix = source.suffix.lower()
    if suffix == ".csv":
        with source.open(newline="", encoding="utf-8-sig") as file:
            yield from csv.reader(file)
    elif suffix == ".numbers":
        yield from read_numbers(source)
    else:
        raise RentSourceError("Expected a Zillow .csv or .numbers file.")


def convert_rents(source):
    """Convert a Zillow CSV or Numbers workbook to the dashboard's data format.

    Return the source metadata, a chronological list of months, and one rent
    series per Seattle-area ZIP. Each element in a rent series corresponds to
    the month at the same position in the list.
    """
    # Both file formats yield a header row followed by observation rows.
    rows = read_source(source)
    fields = next(rows, [])
    missing = [field for field in REQUIRED_FIELDS if field not in fields]
    if missing:
        raise RentSourceError("Missing required CSV fields: " + ", ".join(missing))
    # Zillow stores each month in its own ISO-date column. Sorting those
    # headers keeps every series in chronological order.
    dates = sorted(field for field in fields if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", field))
    if not dates:
        raise RentSourceError("Could not find any monthly date columns.")

    # Filter the nationwide source to Washington ZIPs in the Zillow metro.
    items = []
    for values in rows:
        row = dict(zip(fields, values))
        if row.get("State") != "WA" or row.get("Metro") != METRO:
            continue
        zip_code = row.get("RegionName", "").strip()
        if not zip_code.isdigit():
            continue
        # Preserve the month positions even when a price is blank or invalid.
        # Python None becomes null in the JSON output.
        rents = []
        for month in dates:
            raw = (row.get(month) or "").strip()
            try:
                rent = round(float(raw), 2) if raw else None
            except ValueError:
                rent = None
            rents.append(rent)
        # Keep only ZIPs with at least one observation. Store ZIPs as
        # five-character strings so leading zeros survive the conversion.
        if any(rent is not None for rent in rents):
            items.append({
                "zip": zip_code.zfill(5),
                "city": row.get("City") or "",
                "county": (row.get("CountyName") or "").removesuffix(" County"),
                "metro": METRO,
                "regionId": int(row.get("RegionID") or 0),
                "rents": rents,
            })
    if not items:
        raise RentSourceError("No Greater Seattle ZIP codes with values found.")
    # Keep output order stable and include the source metadata with the data.
    items.sort(key=lambda item: (item["city"], item["zip"]))
    return {
        "title": "Greater Seattle ZIP-level Zillow Observed Rent Index",
        "metric": "ZORI — single-family residence and condominium rental series (smoothed, monthly)",
        "sourceFile": source.name,
        "sourceUrl": SOURCE_URL,
        "scope": f"ZIP codes whose Zillow Metro field is {METRO}",
        "dates": dates,
        "locations": items,
    }


def main(source=None, root=None):
    """Read the source and write the processed rent data below the project root."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=pathlib.Path)
    if source is None:
        source = parser.parse_args().source
    source = pathlib.Path(source)
    if "sfrcondomfr" not in source.name.lower():
        parser.error("Expected a matching ZIP-level single-family / condo ZORI series CSV or Numbers file (sfrcondomfr).")
    try:
        payload = convert_rents(source)
    except RentSourceError as error:
        parser.error(str(error))

    output = pathlib.Path(ROOT if root is None else root) / "data"
    output.mkdir(exist_ok=True)
    (output / "zori_seattle.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    dates = payload["dates"]
    print(f"Updated {len(payload['locations'])} ZIP codes, {len(dates)} monthly periods ({dates[0]} to {dates[-1]}).")


if __name__ == "__main__":
    main()

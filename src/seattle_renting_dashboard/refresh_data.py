#!/usr/bin/env python3
"""Turn a Zillow rent file into data used by the dashboard.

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

# Zillow Research publishes the original rent data at this address.
SOURCE_URL = "https://www.zillow.com/research/data/"
METRO = "Seattle-Tacoma-Bellevue, WA"
ROOT = pathlib.Path(__file__).resolve().parents[2]
REQUIRED_FIELDS = ("RegionID", "RegionName", "State", "City", "Metro", "CountyName")


class RentSourceError(ValueError):
    """Explain why a rent source file cannot be read."""


def numbers_text(value):
    """Turn one spreadsheet value into plain text."""
    # Empty spreadsheet cells become empty text.
    if value is None:
        return ""
    # Dates use the same form as Zillow's CSV columns.
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def read_numbers(source):
    """Read rows from an Apple Numbers file."""
    # Numbers support is optional because most users download CSV files.
    try:
        from numbers_parser import Document
    except ImportError as error:
        raise RentSourceError(
            "Install numbers-parser to read .numbers files."
        ) from error

    # Search every sheet until the Zillow column names appear.
    for sheet in Document(source).sheets:
        for table in sheet.tables:
            rows = table.iter_rows(values_only=True)
            header = [numbers_text(value).strip() for value in next(rows, ())]
            if set(REQUIRED_FIELDS).issubset(header):
                # Return the header first, just like csv.reader does.
                yield header
                yield from ([numbers_text(value) for value in row] for row in rows)
                return
    raise RentSourceError(
        "No Zillow table with the required fields was found in the workbook."
    )


def read_source(source):
    """Read rows from a supported Zillow file."""
    # The file ending tells us which reader to use.
    suffix = source.suffix.lower()
    if suffix == ".csv":
        with source.open(newline="", encoding="utf-8-sig") as file:
            yield from csv.reader(file)
    elif suffix == ".numbers":
        yield from read_numbers(source)
    else:
        raise RentSourceError("Expected a Zillow .csv or .numbers file.")


def convert_rents(source):
    """Build clean dashboard data from a Zillow rent file.

    Return the source metadata, a chronological list of months, and one rent
    series per Seattle-area ZIP. Each element in a rent series corresponds to
    the month at the same position in the list.
    """
    # The first row names the columns in either file format.
    rows = read_source(source)
    fields = next(rows, [])
    # Required location columns must be present before conversion starts.
    missing = [field for field in REQUIRED_FIELDS if field not in fields]
    if missing:
        raise RentSourceError("Missing required CSV fields: " + ", ".join(missing))
    # Each rent month has its own column. Sorting keeps the months in order.
    dates = sorted(
        field for field in fields if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", field)
    )
    if not dates:
        raise RentSourceError("Could not find any monthly date columns.")

    # Only keep Washington ZIP codes in the Seattle metro area.
    items = []
    for values in rows:
        # Pair each cell with the name from the header row.
        row = dict(zip(fields, values))
        # The source includes the whole country, so skip other metro areas.
        if row.get("State") != "WA" or row.get("Metro") != METRO:
            continue
        zip_code = row.get("RegionName", "").strip()
        # ZIP codes must contain digits only.
        if not zip_code.isdigit():
            continue
        # Keep a blank space for any month that has no valid rent.
        rents = []
        for month in dates:
            raw = (row.get(month) or "").strip()
            try:
                # Keep cents, but use None when the cell cannot be read.
                rent = round(float(raw), 2) if raw else None
            except ValueError:
                rent = None
            rents.append(rent)
        # Keep ZIP codes that have at least one known rent.
        if any(rent is not None for rent in rents):
            items.append(
                {
                    "zip": zip_code.zfill(5),
                    "city": row.get("City") or "",
                    "county": (row.get("CountyName") or "").removesuffix(" County"),
                    "metro": METRO,
                    "regionId": int(row.get("RegionID") or 0),
                    "rents": rents,
                }
            )
    if not items:
        raise RentSourceError("No Greater Seattle ZIP codes with values found.")
    # A stable order makes the saved file easy to compare and review.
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
    """Save cleaned rent data in the project's data folder."""
    # A caller may pass a path directly, or the command line can provide it.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=pathlib.Path)
    if source is None:
        source = parser.parse_args().source
    source = pathlib.Path(source)
    if "sfrcondomfr" not in source.name.lower():
        # This name identifies Zillow's single-family and condo rent series.
        parser.error(
            "Expected a matching ZIP-level single-family / condo ZORI series CSV or Numbers file (sfrcondomfr)."
        )
    try:
        payload = convert_rents(source)
    except RentSourceError as error:
        parser.error(str(error))

    # Create the data folder before writing the dashboard file.
    output = pathlib.Path(ROOT if root is None else root) / "data"
    output.mkdir(exist_ok=True)
    (output / "zori_seattle.json").write_text(
        json.dumps(payload, separators=(",", ":")), encoding="utf-8"
    )
    dates = payload["dates"]
    print(
        f"Updated {len(payload['locations'])} ZIP codes, {len(dates)} monthly periods ({dates[0]} to {dates[-1]})."
    )


if __name__ == "__main__":
    main()

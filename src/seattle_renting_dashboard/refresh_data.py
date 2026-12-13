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
    """Convert a Numbers cell to text.

    Args:
        value: Cell value, e.g. a number, date, string, or None.

    Returns:
        str, e.g. "98004" for 98004.0, ISO text for dates, or "" for None.
    """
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
    """Find the Zillow table in an Apple Numbers workbook.

    Use the first table whose header contains all required Zillow columns.

    Args:
        source: Path to the workbook.

    Raises:
        RentSourceError: Missing numbers-parser or Zillow table.

    Yields:
        list[str] for the header and each data row.
    """
    # Numbers support is optional because most users download CSV files.
    try:
        from numbers_parser import Document
    except ImportError as error:
        raise RentSourceError(
            "Install numbers-parser to read .numbers files."
        ) from error

    # Find the workbook table by its Zillow column names.
    required_fields = set(REQUIRED_FIELDS)
    tables = (table for sheet in Document(source).sheets for table in sheet.tables)
    for table in tables:
        rows = table.iter_rows(values_only=True)
        header = [numbers_text(value).strip() for value in next(rows, ())]
        if required_fields.issubset(header):
            yield header
            yield from ([numbers_text(value) for value in row] for row in rows)
            return
    raise RentSourceError(
        "No Zillow table with the required fields was found in the workbook."
    )


def read_source(source):
    """Read rows from a Zillow CSV or Numbers file.

    Args:
        source: Path ending in .csv or .numbers.

    Raises:
        OSError: Source file cannot be read.
        RentSourceError: Unsupported format or unreadable Numbers table.

    Yields:
        list[str], starting with the header.
    """
    # The file ending tells us which reader to use.
    suffix = source.suffix.lower()
    if suffix == ".csv":
        with source.open(newline="", encoding="utf-8-sig") as file:
            yield from csv.reader(file)
    elif suffix == ".numbers":
        yield from read_numbers(source)
    else:
        raise RentSourceError("Expected a Zillow .csv or .numbers file.")


def _parse_rent(value):
    """Read a rent cell and round to cents.

    Args:
        value: str or None, e.g. "1850.236".

    Returns:
        float such as 1850.24, or None for blank or invalid text.
    """
    # Treat blank and nonnumeric cells as missing rent.
    try:
        return round(float((value or "").strip()), 2)
    except ValueError:
        return None


def convert_rents(source):
    """Convert Zillow rows to Greater Seattle rent data.

    Keep Washington ZIPs in the Seattle metro and sort the monthly columns.
    Preserve blank or invalid rents as None and skip ZIPs with no usable rent.

    Args:
        source: Path to a Zillow CSV or Numbers file.

    Returns:
        Dashboard data dict with dates and locations sorted by city and ZIP.
        Each record's rents[i] is the rent in $ for dates[i], or None.

    Raises:
        RentSourceError: Missing required columns, dates, or usable Seattle records.
        ValueError: Nonnumeric region ID in a matching row.
    """
    # Check the location and date columns before reading any rent values.
    rows = read_source(source)
    fields = next(rows, [])
    missing = [field for field in REQUIRED_FIELDS if field not in fields]
    if missing:
        raise RentSourceError("Missing required CSV fields: " + ", ".join(missing))
    dates = sorted(field for field in fields if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", field))
    if not dates:
        raise RentSourceError("Could not find any monthly date columns.")

    # Keep Seattle-area ZIPs with at least one recorded rent.
    items = []
    for values in rows:
        row = dict(zip(fields, values))
        if row.get("State") != "WA" or row.get("Metro") != METRO:
            continue
        zip_code = row.get("RegionName", "").strip()
        if not zip_code.isdigit():
            continue
        rents = [_parse_rent(row.get(month)) for month in dates]
        if all(rent is None for rent in rents):
            continue
        items.append({
            "zip": zip_code.zfill(5),
            "city": row.get("City") or "",
            "county": (row.get("CountyName") or "").removesuffix(" County"),
            "metro": METRO,
            "regionId": int(row.get("RegionID") or 0),
            "rents": rents,
        })
    # Stop before writing the dashboard file if no ZIPs match.
    if not items:
        raise RentSourceError("No Greater Seattle ZIP codes with values found.")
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
    """Convert the source and save data/zori_seattle.json.

    Check that the filename identifies the single-family and condo series.
    Convert the data before writing the JSON and print the ZIP and month counts.

    Args:
        source: str or Path. Defaults to the CLI argument.
        root: str or Path. Defaults to the project root.

    Raises:
        SystemExit: Invalid CLI arguments or rejected data source.
    """
    # Use the caller's source path or read it from the command line.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=pathlib.Path)
    source = parser.parse_args().source if source is None else pathlib.Path(source)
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

"""List, filter, and export ZIP code rent data."""

import csv
import io

from seattle_renting_dashboard.rent_trend import MONTHLY_YOY, annual_change, month_label

BUDGET_SORTS = {
    "Time · newest first": ("Month", True),
    "Time · oldest first": ("Month", False),
    "City · A to Z": ("City", False),
    "City · Z to A": ("City", True),
    "ZIP code · low to high": ("ZIP", False),
    "ZIP code · high to low": ("ZIP", True),
    "Rent · low to high": ("Rent", False),
    "Rent · high to low": ("Rent", True),
}


def directory_rows(locations, month):
    """Build one directory row per ZIP for a month.

    Args:
        locations: List of records with zip, city, county, and rents.
        month: Index of the month whose rent appears in each row.

    Returns:
        Rows with ZIP, City, County, Typical monthly rent, and Annual change.
    """
    rows = []
    for location in locations:
        # Leave the yearly change blank if there is no year-over-year comparison.
        change = annual_change(location["rents"], month)
        rows.append(
            {
                "ZIP": location["zip"],
                "City": location["city"],
                "County": location["county"],
                "Typical monthly rent": location["rents"][month],
                "Annual change": None if change is None else round(change, 2),
            }
        )
    return rows


def observation_rows(locations, dates, start, end, budget):
    """List ZIP-month observations, newest month first.

    Args:
        locations: Records accepted by directory_rows().
        dates: List of ISO dates aligned with rents.
        start: Index in dates of the first month included.
        end: Index in dates of the last month included.
        budget: Maximum rent in $ or None. Missing rents stay visible.

    Returns:
        Directory rows plus ISO Month and Rent status (Missing or Available).
    """
    # List the selected months from newest to oldest.
    rows = []
    for month in range(end, start - 1, -1):
        for row in directory_rows(locations, month):
            rent = row["Typical monthly rent"]
            # Keep unknown rents visible. Hide known rents above the budget.
            if budget is not None and rent is not None and rent > budget:
                continue
            rows.append(
                {
                    "Month": dates[month],
                    **row,
                    "Rent status": "Missing" if rent is None else "Available",
                }
            )
    return rows


def budget_months(locations, dates, end, budget):
    """Find affordable observations in the last 12 months.

    Args:
        locations: List of records with zip and rents.
        dates: List of ISO dates aligned with rents.
        end: Index in dates of the last month included.
        budget: Maximum rent in $.

    Returns:
        Dict mapping ZIP to (date, rent) pairs, newest first. No matches yields [].
    """
    # Count the selected month and up to 11 earlier months.
    start = max(0, end - 11)
    months = range(end, start - 1, -1)
    fits = {}
    for location in locations:
        rents = location["rents"]
        matches = []
        for month in months:
            rent = rents[month]
            # Only known rents can count as within budget.
            if rent is not None and rent <= budget:
                matches.append((dates[month], rent))
        fits[location["zip"]] = matches
    return fits


def sorted_budget_rows(locations, fits, order):
    """Flatten and sort the budget matches.

    Args:
        locations: List of records with zip and city.
        fits: Dict of ZIP to (date, rent) pairs within budget.
        order: Label from BUDGET_SORTS.

    Returns:
        List of rows with ZIP, City, Month (ISO date), and Rent ($).
    """
    # The menu option selects both the sort column and direction.
    column, reverse = BUDGET_SORTS[order]
    rows = [
        {"ZIP": location["zip"], "City": location["city"], "Month": day, "Rent": rent}
        for location in locations
        for day, rent in fits[location["zip"]]
    ]
    return sorted(rows, key=lambda row: row[column], reverse=reverse)


def csv_for(rows, source_url):
    """Serialize historical observations with their Zillow attribution.

    Write one row per ZIP and month. Missing rents are blank, and the rent
    status and Zillow source stay with each record.

    Args:
        rows: ZIP-month records returned by observation_rows().
        source_url: Zillow data URL.

    Returns:
        CSV string with a header and source attribution on every row.
    """
    # Build the CSV in memory for the download button.
    output = io.StringIO()
    writer = csv.writer(output)
    # Name the export columns before writing the rent records.
    writer.writerow(
        [
            "ZIP",
            "City",
            "County",
            "Month",
            "ZORI (USD)",
            "Annual change (%)",
            "Rent status",
            "Source attribution",
            "Source URL",
        ]
    )
    # Put the Zillow credit on every row so it stays with the data when filtered.
    writer.writerows(
        [
            [
                row["ZIP"],
                row["City"],
                row["County"],
                row["Month"],
                row["Typical monthly rent"],
                row["Annual change"],
                row["Rent status"],
                "Data Provided by Zillow Group",
                source_url,
            ]
            for row in rows
        ]
    )
    return output.getvalue()


def show_zip_directory(locations, dates, month, budget, data):
    """Render the directory filters, records, and export controls.

    Search by ZIP, city, or county and choose the first month to show.
    Keep missing rents visible. Localhost offers a CSV of the filtered rows;
    other deployments link to Zillow.

    Args:
        locations: Records accepted by directory_rows().
        dates: List of ISO month-end dates.
        month: Index in dates of the last month shown in the directory.
        budget: Maximum rent in $ or None.
        data: Dict with sourceUrl, sourceFile, and metric strings.
    """
    import streamlit as st

    # Let the user search for an area and pick the first month to include.
    search_column, date_column = st.columns(2)
    query = search_column.text_input("Search ZIP, city, or county").strip().casefold()
    # Default to the selected month and up to 11 earlier months.
    start = date_column.selectbox(
        "From month",
        range(month, -1, -1),
        index=min(month, 11),
        format_func=lambda index: month_label(dates[index]),
    )
    # Match any part of the ZIP, city, or county without case sensitivity.
    selected = [
        item
        for item in locations
        if any(query in item[field].casefold() for field in ("zip", "city", "county"))
    ]
    # Show matching months and count records with missing rent.
    rows = observation_rows(selected, dates, start, month, budget)
    if rows:
        missing = sum(row["Rent status"] == "Missing" for row in rows)
        st.write(f"{len(rows):,} ZIP-month records · {missing:,} missing rents")
        st.dataframe(
            rows,
            hide_index=True,
            column_config={
                "Typical monthly rent": st.column_config.NumberColumn(format="dollar"),
                "Annual change": st.column_config.NumberColumn(
                    MONTHLY_YOY, format="%.2f%%"
                ),
            },
        )
    else:
        st.info(
            "No observations match these filters. Try another area, date range, or budget."
        )

    # Show the data source and explain the rent metrics.
    source_url = data["sourceUrl"]
    with st.expander("Data source and definitions"):
        st.write("Data Provided by Zillow Group")
        st.write(data["metric"])
        st.write(f"Source file: {data['sourceFile']}")
        st.write(
            "ZORI estimates typical market rent. Monthly YoY change compares each month with the same month one year earlier. "
            "A blank value indicates an unavailable observation or comparison."
        )
        st.markdown(f"[Original Zillow Research downloads]({source_url})")

    # Offer CSV on localhost. Other deployments link to the source data.
    if rows and st.get_option("server.address") in {"127.0.0.1", "localhost", "::1"}:
        st.download_button(
            "Export CSV",
            csv_for(rows, source_url),
            f"seattle_rents_{dates[start]}_to_{dates[month]}.csv",
            "text/csv",
        )
    elif rows:
        st.markdown(f"[Download original data from Zillow Research]({source_url})")

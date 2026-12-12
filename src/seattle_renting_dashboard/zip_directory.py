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


# The map and the full directory use the same row format.
def directory_rows(locations, month):
    """Make one table row for each ZIP code."""
    # Build the rows in the same order as the input locations.
    rows = []
    for location in locations:
        # Yearly change may be missing for short or incomplete histories.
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
    """Make table rows for every ZIP code and month."""
    # Newer months appear first in the exported table.
    rows = []
    for month in range(end, start - 1, -1):
        for row in directory_rows(locations, month):
            rent = row["Typical monthly rent"]
            # Missing rents stay visible, but known rents above budget do not.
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
    """Find recent months when each ZIP code fits the budget."""
    # The budget card looks back no more than twelve months.
    start = max(0, end - 11)
    return {
        location["zip"]: [
            (dates[month], rent)
            for month in range(end, start - 1, -1)
            if (rent := location["rents"][month]) is not None and rent <= budget
        ]
        for location in locations
    }


def sorted_budget_rows(locations, fits, order):
    """Sort the budget results in the chosen order."""
    # The menu label maps to one column and one direction.
    column, reverse = BUDGET_SORTS[order]
    # Flatten each ZIP's matching months into one table.
    rows = [
        {"ZIP": location["zip"], "City": location["city"], "Month": day, "Rent": rent}
        for location in locations
        for day, rent in fits[location["zip"]]
    ]
    return sorted(rows, key=lambda row: row[column], reverse=reverse)


def csv_for(rows, source_url):
    """Turn rent rows into text for a CSV download."""
    # StringIO lets the CSV writer build text in memory.
    output = io.StringIO()
    writer = csv.writer(output)
    # The first row gives every column a clear name.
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
    # Every data row includes the required Zillow credit.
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
    """Show searchable rent data and an optional CSV download."""
    import streamlit as st

    # Search and starting month sit side by side.
    search_column, date_column = st.columns(2)
    query = search_column.text_input("Search ZIP, city, or county").strip().casefold()
    start = date_column.selectbox(
        "From month",
        range(month, -1, -1),
        index=min(month, 11),
        format_func=lambda index: month_label(dates[index]),
    )
    # Match the search text against ZIP, city, or county.
    selected = [
        item
        for item in locations
        if not query
        or any(query in item[field].casefold() for field in ("zip", "city", "county"))
    ]
    rows = observation_rows(selected, dates, start, month, budget)
    # Show a useful count before the full table.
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

    # Keep source details close to the downloadable data.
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

    # Local users can download the filtered rows. Public pages link to Zillow.
    # Only a local dashboard can safely create a direct CSV download.
    if rows and st.get_option("server.address") in {"127.0.0.1", "localhost", "::1"}:
        st.download_button(
            "Export CSV",
            csv_for(rows, source_url),
            f"seattle_rents_{dates[start]}_to_{dates[month]}.csv",
            "text/csv",
        )
    elif rows:
        st.markdown(f"[Download original data from Zillow Research]({source_url})")

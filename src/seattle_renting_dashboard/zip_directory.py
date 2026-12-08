"""Render and export the filtered ZIP directory."""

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


# The map's result list and the ZIP directory share these table rows.
def directory_rows(locations, month):
    """Build table rows for the given ZIPs and snapshot month."""
    rows = []
    for location in locations:
        change = annual_change(location["rents"], month)
        rows.append({
            "ZIP": location["zip"],
            "City": location["city"],
            "County": location["county"],
            "Typical monthly rent": location["rents"][month],
            "Annual change": None if change is None else round(change, 2),
        })
    return rows


def observation_rows(locations, dates, start, end, budget):
    """Build ZIP-month records, retaining missing rents and applying the monthly budget."""
    rows = []
    for month in range(end, start - 1, -1):
        for row in directory_rows(locations, month):
            rent = row["Typical monthly rent"]
            if budget is not None and rent is not None and rent > budget:
                continue
            rows.append({"Month": dates[month], **row, "Rent status": "Missing" if rent is None else "Available"})
    return rows


def budget_months(locations, dates, end, budget):
    """Return known rents at or below budget in the 12 months through end."""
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
    """Sort matching ZIP-month records by their original dates or values."""
    column, reverse = BUDGET_SORTS[order]
    rows = [
        {"ZIP": location["zip"], "City": location["city"], "Month": day, "Rent": rent}
        for location in locations
        for day, rent in fits[location["zip"]]
    ]
    return sorted(rows, key=lambda row: row[column], reverse=reverse)


def csv_for(rows, source_url):
    """Serialize the displayed observations with Zillow attribution on each row."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ZIP", "City", "County", "Month", "ZORI (USD)", "Annual change (%)",
        "Rent status", "Source attribution", "Source URL",
    ])
    writer.writerows([
        [row["ZIP"], row["City"], row["County"], row["Month"],
         row["Typical monthly rent"], row["Annual change"], row["Rent status"],
         "Data Provided by Zillow Group", source_url]
        for row in rows
    ])
    return output.getvalue()


def show_zip_directory(locations, dates, month, budget, data):
    """Render historical searches and provide attributed CSV for local analysis."""
    import streamlit as st

    search_column, date_column = st.columns(2)
    query = search_column.text_input("Search ZIP, city, or county").strip().casefold()
    start = date_column.selectbox(
        "From month", range(month, -1, -1), index=min(month, 11),
        format_func=lambda index: month_label(dates[index]),
    )
    selected = [
        item for item in locations
        if not query or any(query in item[field].casefold() for field in ("zip", "city", "county"))
    ]
    rows = observation_rows(selected, dates, start, month, budget)
    if rows:
        missing = sum(row["Rent status"] == "Missing" for row in rows)
        st.write(f"{len(rows):,} ZIP-month records · {missing:,} missing rents")
        st.dataframe(rows, hide_index=True, column_config={
            "Typical monthly rent": st.column_config.NumberColumn(format="dollar"),
            "Annual change": st.column_config.NumberColumn(MONTHLY_YOY, format="%.2f%%"),
        })
    else:
        st.info("No observations match these filters. Try another area, date range, or budget.")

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

    # Local downloads support analysis on the user's own machine. Public deployments use the source link.
    if rows and st.get_option("server.address") in {"127.0.0.1", "localhost", "::1"}:
        st.download_button(
            "Export CSV", csv_for(rows, source_url),
            f"seattle_rents_{dates[start]}_to_{dates[month]}.csv", "text/csv",
        )
    elif rows:
        st.markdown(f"[Download original data from Zillow Research]({source_url})")

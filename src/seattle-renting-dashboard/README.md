# Seattle Renting Dashboard

A Streamlit application for exploring typical monthly rents in Greater Seattle using the ZIP-level Zillow Observed Rent Index.

## Run locally

From the repository root, create or update the Conda environment, then start Streamlit:

```bash
conda env update -f environment.yaml
conda activate seattle-renting-dashboard
python -m streamlit run src/seattle-renting-dashboard/dashboard.py --server.address 127.0.0.1
```

Open [the local dashboard](http://127.0.0.1:8501). The project’s application source is Python; Streamlit and its chart libraries provide the browser interface.

- On the first visit, choose a ZIP and maximum monthly rent, or skip. **Search preferences** opens the form again. Saved preferences are encoded in the local URL so a refresh can restore them.
- Search for a ZIP or city, then filter by maximum rent, county, or data month. Click a Census area on the map to inspect it. The results also offer a ZIP picker for adding areas to your comparison.
- **Compare trends** supports up to four ZIPs and three metrics: typical rent, annual change, and indexed rent. **ZIP directory** lets you search the filtered records and export them as CSV.

## Data

- `data/zori_seattle.json` is the bundled ZIP-level rent data from [Zillow Research](https://www.zillow.com/research/data/). It covers single-family homes and condos across King, Pierce, and Snohomish counties. Values describe typical area rents and do not indicate rental availability.
- `data/zcta_seattle.geojson` is a standalone file with 126 approximate postal areas, simplified from the [U.S. Census Bureau’s 2020 ZCTA layer](https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/tigerWMS_Census2020/MapServer/84). The map combines this file with the bundled rent JSON and uses a blank Plotly background. It works offline after the Python dependencies are installed and the local server is running.
- Missing rent observations are excluded from the budget results and shown as gaps in the time series.

## Refresh rents

Download the matching Zillow ZIP-level single-family/condo monthly series and run:

```bash
python src/seattle-renting-dashboard/refresh_data.py /path/to/Zip_zori_uc_sfrcondomfr_sm_month.csv
```

This updates the JSON dataset. Restart or rerun the dashboard to see the refreshed data. Update the bundled Census layer separately if new ZIP codes need to be mapped.

Independent research project. Not affiliated with Zillow.

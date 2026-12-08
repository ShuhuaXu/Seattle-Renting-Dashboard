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
- **Basemap** defaults to **Automatic (OpenStreetMap)**. Online tiles appear when available, and the bundled local map fills in where they cannot load. Select **Offline** to use only local map files.
- **Compare trends** supports up to four ZIPs and three metrics: typical rent, annual change, and indexed rent. **ZIP directory** lets you search the filtered records and export them as CSV.

## Data

- `data/zori_seattle.json` is the bundled ZIP-level rent data from [Zillow Research](https://www.zillow.com/research/data/). It covers single-family homes and condos across King, Pierce, and Snohomish counties. Values describe typical area rents and do not indicate rental availability.
- `data/zcta_seattle.geojson` is a standalone file with 126 approximate postal areas, simplified from the [U.S. Census Bureau’s 2020 ZCTA layer](https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/tigerWMS_Census2020/MapServer/84).
- `data/seattle_basemap.geojson.gz` contains highways, arterial roads, named local streets, and water for King, Pierce, and Snohomish counties. The app reads this compressed GeoJSON directly. After dependencies are installed, the map runs offline without a tile server or API key.
- Missing rent observations are excluded from the budget results and shown as gaps in the time series.

## Refresh rents

Download the matching Zillow ZIP-level single-family/condo monthly series and run:

```bash
python src/seattle-renting-dashboard/refresh_data.py /path/to/Zip_zori_uc_sfrcondomfr_sm_month.csv
```

This updates the JSON dataset. Restart or rerun the dashboard to see the refreshed data. Update the bundled Census layer separately if new ZIP codes need to be mapped.

## Rebuild the offline basemap

Download the three county archives with FIPS codes `53033`, `53053`, and `53061` from each U.S. Census Bureau 2025 TIGER/Line directory: [roads](https://www2.census.gov/geo/tiger/TIGER2025/ROADS/) and [area hydrography](https://www2.census.gov/geo/tiger/TIGER2025/AREAWATER/). Then run from the repository root:

```bash
python -m pip install pyshp shapely
python scripts/build_seattle_basemap.py /path/to/downloaded/archives
```

These packages are only needed to regenerate the asset. The builder clips and simplifies the geographic features for display; it does not download or cache map tiles.

Independent research project. Not affiliated with Zillow.

# Seattle Renting Dashboard

Seattle Renting Dashboard is a Python and Streamlit application for exploring Greater Seattle rents by ZIP code. It serves prospective renters comparing neighborhoods and budgets, local renters tracking rent changes, and students or analysts studying the regional rental market. The dashboard covers ZIP codes in King, Pierce, and Snohomish counties and uses Plotly for its interactive maps and charts.

## Install

From the project repository root, install the package and its dependencies in a Python 3.10 or newer environment:

```bash
python -m pip install .
```

If you use Conda, you can instead set up the project's environment and install the package into it:

```bash
conda env create -f environment.yaml
conda activate seattle-renting-dashboard
python -m pip install --no-deps .
```

Run the dashboard command from the repository root. The library example uses the installed package and its bundled data.

## Quick start

```bash
python -m streamlit run src/seattle_renting_dashboard/dashboard.py --server.address 127.0.0.1 --server.port 8501
```

Open [the dashboard at localhost:8501](http://localhost:8501/). Select one or more ZIP codes, enter a monthly budget, and choose **View results**.

<p align="center">
  <img src="images/step1.png" alt="Welcome screen with ZIP and budget inputs" width="600">
</p>

**Budget results** lists the months at or below budget during the 12 months ending at **Selected month**. The summary shows how many months each selected ZIP met the budget. The table scrolls when there are more rows than fit beside the map.

<p align="center">
  <img src="images/step2.png" alt="Budget results and per-ZIP summaries" width="600">
</p>

Sort the results by city, ZIP, month, or rent.

<p align="center">
  <img src="images/step3.png" alt="Budget results sort options" width="600">
</p>

Choose **Browse all ZIP codes** to start without filters or **Start over** to clear the search and return to the welcome screen.

## Dashboard features

### Rent map

The time range and **Selected month** controls sit above the map and also apply to the trend view. Larger, darker blue dots indicate higher rents. Gray dots indicate missing data for the selected month. The map uses OpenStreetMap when available, and **Offline map** switches to the bundled basemap.

<p align="center">
  <img src="images/step4.png" alt="Seattle rent map with a blue gradient scale and budget results beside it" width="600">
</p>

### Rent trends and comparison

The full-width trend chart shows the selected ZIPs or the median across matching ZIPs. Choose monthly rent, year-over-year change, or relative change indexed to 100. **Rent comparison** shows the selected month's typical rent for each ZIP. It uses the lowest available rent among the selected ZIPs as the baseline and multiplies each monthly difference by 12 to show the annualized difference.

<p align="center">
  <img src="images/step5.png" alt="Rent trends chart and monthly ZIP rent comparison" width="600">
</p>

### ZIP data and CSV

Filter ZIP-month records across a date range and identify missing rents. When you run the dashboard on localhost, you can export filtered results as a CSV with Zillow attribution. Other deployments link to Zillow’s original data.

## Data and reproducibility

- **Rent estimates** use the ZIP-level Zillow Observed Rent Index (ZORI) series for single-family homes and condos. The processed snapshot in `data/zori_seattle.json` covers January 2015 through September 2026. Values describe typical area rents. Missing rents are shown in gray on the map, excluded from budget results, and shown as gaps in trend lines. The ZIP directory marks missing observations. Data Provided by Zillow Group. [Zillow Research data](https://www.zillow.com/research/data/)
- **ZIP boundaries** in `data/zcta_seattle.geojson` are simplified 2020 Census ZIP Code Tabulation Areas, which approximate postal ZIP areas. [Census TIGERweb layer](https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/tigerWMS_Census2020/MapServer/84)
- **Offline basemap** in `data/seattle_basemap.geojson.gz` contains roads and water for King, Pierce, and Snohomish counties. [Census TIGER/Line roads](https://www2.census.gov/geo/tiger/TIGER2025/ROADS/) and [area hydrography](https://www2.census.gov/geo/tiger/TIGER2025/AREAWATER/)

## Team contributions

| Team member | Contributions |
| --- | --- |
| Shuhua Xu | Set up the project structure and contributed to the user stories and component design. Developed rent trend and comparison features, refactored the dashboard into Python modules, and refined the rent map and budget results UI. Added data-conversion scripts, pytest coverage, and Ruff linting in GitHub Actions. |
| Jiahua Luo | Migrated the dashboard to Python and Streamlit, implemented the ZIP map and offline basemap, and contributed data-refresh tests and CI fixes. |
| Jiwei Zheng | Developed the initial web dashboard with interactive map design, rent trend, and output cvs for visualization, updated the use cases and other design documents, and contributed tests and environment configuration. |
| Xiyu Xie | Contributed the initial Python package configuration and wrote and revised tests for the rent data refresh workflow. |

## Use of generative AI

We used OpenAI Codex as a coding assistant to reorganize the Streamlit application into feature modules, implement parts of the rental comparison and research workflows, add reproducible data-conversion code, draft pytest cases, and edit the documentation. We checked the resulting changes by running pytest, rebuilding the processed datasets from their source files, and exercising the dashboard in a local browser.

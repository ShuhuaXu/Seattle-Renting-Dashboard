# Seattle Renting Dashboard

## Team contributions

| Team member | Contributions |
| --- | --- |
| Shuhua Xu | Set up the project structure and contributed to the user stories and component design. Developed the rent-trend and comparison features, refactored the dashboard into Python modules, and refined the rent map and budget-results interface. Added data-conversion scripts and Ruff linting to GitHub Actions. Reviewed the source code in `src`. |
| Donald Jiahua Luo | Migrated the dashboard to Python and Streamlit, implemented the ZIP map and offline basemap, improved the interactive map views, and contributed data-refresh tests. Reviewed the test code. |
| Jiwei Zheng | Developed the initial web dashboard, including its interactive map, rent-trend visualization, and CSV output. Updated the use cases and other design documents, contributed tests and environment configuration, and created and maintained the README. Set up pytest coverage. |
| Xiyu Xie | Contributed the initial Python package and environment configuration. Wrote and revised tests for the rent-data refresh workflow. Reviewed the code in test files. Reviewed test docstrings.|

## Project contribution statement

### Design decisions

1. We created user stories for several audiences: young adults looking for housing, price-sensitive students, current renters monitoring changes, and professional analysts studying the rental market.
2. We compared the needs described in these stories and identified the dashboard's central purpose: making local rent prices and changes easy to explore.
3. We reviewed Zillow, Airbnb, and Seattle government websites. Commercial rental websites often emphasize current listings rather than long-term market trends, while government websites provide useful data but fewer interactive visualizations.
4. We found that both government and commercial organizations publish useful housing data, which made a combined, data-driven dashboard possible.
5. Based on this research, we chose an interactive map as the main interface for exploring regional rent patterns.
6. We added ZIP and city search, budget filtering, map views, comparison tables, and sorting so users can connect their requirements to specific locations and time periods.
7. For more advanced analysis, we added year-over-year change, indexed and dollar-based trends, multi-ZIP comparison, and downloadable observations. Together, these tools support analysis beyond a standard rental-listing search.

### Implementation decisions

- We used Plotly inside Streamlit for the map instead of a separate mapping application. Plotly supports ZIP choropleths, hotspot markers, hover labels, selections, and the same Streamlit state used by the rest of the dashboard. The map can use OpenStreetMap tiles or a bundled offline basemap.
- We represented every location with one chronological rent series. The map, trend chart, budget filter, snapshot comparison, ZIP directory, and CSV export reuse this shared structure, allowing several ZIP codes to be compared in one operation without separate data requests.
- We convert the original Zillow source data into a compact JSON file before the dashboard starts. Reading this prepared file is substantially faster and more reproducible than parsing the full source spreadsheet during every page refresh.
- We separated the application into focused modules for the dashboard, map, trends, ZIP directory, source-data conversion, ZIP boundaries, and offline basemap. Tests follow the same organization so each function can be reviewed independently.

## Use of generative AI

We drafted the user stories ourselves and used AI to extract use cases from them. The team independently made the design choices for the trend charts, maps, sorting order, search controls, comparison features, and results layout.

We implemented the core Python functions and designed the dashboard’s interface and interactions. We then used OpenAI Codex to help reorganize the Streamlit application into feature modules, debug and improve parts of the rental-comparison workflow, process geospatial data for the maps, build Plotly visualizations, convert source data to JSON, and format parts of the Streamlit interface using HTML and CSS. We also used it to help edit the README.

We first drafted the pytest cases and expected behavior, then used AI to check whether the proposed cases covered the main workflows and edge cases.

We reviewed the resulting tests and assertions ourselves, ran the complete pytest suite, and rebuilt processed datasets from their source files to verify the results. We reviewed the application code and docstrings ourselves to confirm that the implementation matched our design and that each function's purpose, inputs, and outputs were understandable to another team member.

In addition to the basic pytest tests, we have had AI supplement and incorporate other test codes, such as UI stability, data reading, comment checking, etc. These codes are strictly classified and manually verified one by one, enhancing the stability of the entire software

## Overview

Seattle Renting Dashboard is a Python and Streamlit application for exploring Greater Seattle rents by ZIP code. It serves prospective renters comparing neighborhoods and budgets, current renters tracking rent changes, and students or analysts studying the regional rental market. The dashboard covers ZIP codes in King, Pierce, and Snohomish counties and uses Plotly for interactive maps and charts.

## Install

From the project repository root, install the package and its dependencies in a Python 3.10 or newer environment:

```bash
python -m pip install .
```

If you use Conda, create the project environment and install the package into it:

```bash
conda env create -f environment.yaml
conda activate seattle-renting-dashboard
python -m pip install --no-deps .
```

## Quick start

The dashboard uses the bundled rent dataset. Run `refresh_data.py` only when you want to update it with a newer Zillow CSV or Apple Numbers file.

```bash
python -m streamlit run src/seattle_renting_dashboard/dashboard.py --server.address 127.0.0.1 --server.port 8501
```

Open [the dashboard at localhost:8501](http://localhost:8501/). For the example below, select **98103 · Seattle** and **98004 · Bellevue**, enter a monthly budget of **$3,000**, and choose **View results**.

<p align="center">
  <img src="examples/step1.png" alt="Welcome screen with ZIP and budget inputs" width="600">
</p>

On the results page, you can change the ZIP codes, budget, and county. Choose a time range for the map slider and trend chart. Use **Selected month** to choose the map snapshot and the end month for budget results.

<p align="center">
  <img src="examples/step2.png" alt="Filters for ZIP codes, monthly budget, county, time range, and selected month" width="600">
</p>

**Budget results** lists the months at or below budget during the 12 months ending at **Selected month**. The summary shows how many months each ZIP met the budget. The screenshot shows the table sorted newest first; you can also sort by city, ZIP, or rent.

<p align="center">
  <img src="examples/step3.png" alt="Budget summary and monthly rent table for Seattle and Bellevue, sorted newest first" width="600">
</p>

Choose **Browse all ZIP codes** to start without filters or **Start over** to clear the search and return to the welcome screen.

## Dashboard features

### Rent map

The map shows typical rents for the selected month. The default regional view colors each ZIP area while keeping the street map visible. **Hotspot view** replaces the region fills with price-scaled dots and retains light ZIP boundaries. In either view, hovering over an area or hotspot displays its ZIP, city, and monthly rent. Gray regions or dots indicate missing data. The map uses OpenStreetMap when available, while **Offline map** switches to the bundled basemap.

<p align="center">
  <img src="examples/step4.png" alt="Seattle-area rent map with ZIP regions, hotspot controls, a rent scale, and the Offline map switch" width="600">
</p>

### Rent trends and comparison

The chart shows the selected ZIPs or the median across matching ZIPs. Choose monthly rent, year-over-year change, or relative change indexed to 100. The screenshot shows Seattle and Bellevue's monthly rents with the $3,000 budget marked by a dashed line.

<p align="center">
  <img src="examples/step5.png" alt="Monthly rent trends for Seattle and Bellevue with a dashed $3,000 budget line" width="600">
</p>

Below the chart, expand **Rent comparison** to see each selected ZIP's rent for the selected month. The differences are measured against the lowest available rent among those ZIPs. The annualized difference is the monthly difference multiplied by 12.

### ZIP data and CSV

Filter ZIP-month records across a date range and identify missing rents. When you run the dashboard on localhost, you can export filtered results as a CSV with Zillow attribution. Other deployments link to Zillow’s original data.

## Data and reproducibility

- **Rent estimates** use the ZIP-level Zillow Observed Rent Index (ZORI) series for single-family homes and condos. The processed snapshot in `data/zori_seattle.json` covers January 2015 through September 2026. Values describe typical area rents. Missing rents are shown in gray on the map, excluded from budget results, and shown as gaps in trend lines. The ZIP directory marks missing observations. Data Provided by Zillow Group. [Zillow Research data](https://www.zillow.com/research/data/)
- **ZIP boundaries** in `data/zcta_seattle.geojson` are simplified 2020 Census ZIP Code Tabulation Areas, which approximate postal ZIP areas. [Census TIGERweb layer](https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/tigerWMS_Census2020/MapServer/84)
- **Offline basemap** in `data/seattle_basemap.geojson.gz` contains roads and water for King, Pierce, and Snohomish counties. [Census TIGER/Line roads](https://www2.census.gov/geo/tiger/TIGER2025/ROADS/) and [area hydrography](https://www2.census.gov/geo/tiger/TIGER2025/AREAWATER/)

## Tests and coverage

Install the development dependencies and run the tests from the repository root:

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

Each run reports package coverage and uncovered line numbers in the terminal and creates an HTML report at `htmlcov/index.html`. Open that file in your browser to inspect coverage by file and line. GitHub Actions uses the same coverage settings when running the tests.

For an existing Conda environment, install the new dependency with `conda install -c conda-forge pytest-cov` before running the tests.

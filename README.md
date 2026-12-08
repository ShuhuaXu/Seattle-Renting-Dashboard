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

Open [the dashboard at localhost:8501](http://localhost:8501/). Select one or more ZIP codes, such as **98103** and **98004**, and enter a monthly budget. 

<p align="center">
  <img src="src/seattle_renting_dashboard/images/step1.png" alt="Step 1" width="600">
</p>



The results list each selected ZIP's months at or below budget over the 12 months ending at **Map month**, which defaults to the latest data. 

<p align="center">
  <img src="src/seattle_renting_dashboard/images/step2.png" alt="Step 2" width="600">
</p>

Sort those results by city, month, ZIP, or rent. 

<p align="center">
  <img src="src/seattle_renting_dashboard/images/step3.png" alt="Step 3" width="600">
</p>

An interactive map is located below for users to explore

<p align="center">
  <img src="src/seattle_renting_dashboard/images/step4.png" alt="Step 4" width="600">
</p>


The detailed trend plots is also displayed.

<p align="center">
  <img src="src/seattle_renting_dashboard/images/step5.png" alt="Step 5" width="600">
</p>

Choose **Browse all ZIP codes** to start without filters, or **Start over** to clear the search and return to the welcome screen.

For a standalone library example, use the bundled rent snapshot to retrieve the latest 12 months for ZIP 98103 and build a Plotly chart:

```bash
python - <<'PY'
from seattle_renting_dashboard.rent_trend import get_rent_trend, load_rent_data, plot_rent_trend

trend = get_rent_trend(load_rent_data(), "98103", months=12)
plot_rent_trend(trend, "98103").write_html("rent_trend_98103.html")
PY
```

The examples use the processed files already in the repository. No separate data download is needed.

## Dashboard features

- **Rent heat map** colors ZIPs by typical rent in the displayed month. Choose a time range and move the month slider to compare snapshots on a consistent color scale. The map uses OpenStreetMap tiles when available or the bundled offline map.
- **Rent trends** sits below the map and uses the same time range. It shows the selected ZIPs or the median across ZIPs when there are no tags, with options for rent, year-over-year change, and indexed growth.
- **ZIP data and CSV** filters ZIP-month records across a date range and flags missing rents. The local server offers an attributed CSV. Other server bindings show the original Zillow download link.

## Data and reproducibility

- **Rent estimates** use the ZIP-level Zillow Observed Rent Index (ZORI) series for single-family homes and condos. The processed snapshot in `data/zori_seattle.json` covers January 2015 through September 2026. Values describe typical area rents. Missing rents are excluded from map budget matches, appear as gaps in trend lines, and are marked in the ZIP directory. Data Provided by Zillow Group. [Zillow Research data](https://www.zillow.com/research/data/)
- **ZIP boundaries** in `data/zcta_seattle.geojson` are simplified 2020 Census ZIP Code Tabulation Areas, which approximate postal ZIP areas. [Census TIGERweb layer](https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/tigerWMS_Census2020/MapServer/84)
- **Offline basemap** in `data/seattle_basemap.geojson.gz` contains roads and water for King, Pierce, and Snohomish counties. [Census TIGER/Line roads](https://www2.census.gov/geo/tiger/TIGER2025/ROADS/) and [area hydrography](https://www2.census.gov/geo/tiger/TIGER2025/AREAWATER/)

To regenerate the files, start from the repository root:

1. Download the matching Zillow ZIP-level single-family/condo monthly series. Convert it to the dashboard's rent JSON.

   ```bash
   python src/seattle_renting_dashboard/refresh_data.py /path/to/Zip_zori_uc_sfrcondomfr_sm_month.csv
   ```

   The included JSON was generated from the archived Apple Numbers workbook. To reproduce that snapshot when you have the original workbook, install the optional reader and pass the workbook to the same converter.

   ```bash
   python -m pip install numbers-parser
   python src/seattle_renting_dashboard/refresh_data.py /path/to/Zip_zori_uc_sfrcondomfr_sm_month.numbers
   ```

2. Generate matching ZIP geometry from the Census service. This step requires an internet connection.

   ```bash
   python src/seattle_renting_dashboard/build_zcta_boundaries.py
   ```

3. Download the 2025 road and area hydrography archives for county FIPS codes `53033`, `53053`, and `53061` into one folder. The builder uses those six archives and the ZIP boundaries from step 2.

   ```bash
   python -m pip install "pyshp>=2.3" "shapely>=2"
   python src/seattle_renting_dashboard/build_seattle_basemap.py /path/to/downloaded/archives
   ```

## Design and development

See the [user stories](design/user_stories.md), [use cases](design/use_cases.md), and [component specifications](design/components.md). The [technology review](design/Seattle%20Renting%20Dashboard%20Technology%20Review.pdf) is also in the design folder.

From the repository root, install development tools and run the same lint and test commands as CI.

```bash
python -m pip install -e ".[dev]"
python -m ruff check src test
python -m pytest
```

## Team contributions

| Team member | Contributions |
| --- | --- |
| Shuhua Xu | Set up the project structure, contributed to user stories, and developed the rent trend functions and tests. |
| Jiahua Luo | Migrated the dashboard to Python and Streamlit, implemented the ZIP map and offline basemap, and contributed data-refresh tests and CI fixes. |
| Jiwei Zheng | Developed the initial web dashboard with interactive map design, rent trend, and output cvs for visualization, updated the use cases and other design documents, and contributed tests and environment configuration. |
| Xiyu Xie | Contributed the initial Python package configuration and wrote and revised tests for the rent data refresh workflow. |

## Use of generative AI

We used OpenAI Codex as a coding assistant to reorganize the Streamlit application into feature modules, implement parts of the rental comparison and research workflows, add reproducible data-conversion code, draft pytest cases, and edit the documentation. We checked the resulting changes by running pytest, rebuilding the processed datasets from their source files, and exercising the dashboard in a local browser.

This is an independent course project. Data Provided by Zillow Group.

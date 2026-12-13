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

The dashboard uses the bundled rent dataset. Run `refresh_data.py` only when you want to update it with a newer Zillow CSV.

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

**Budget results** lists the months at or below budget in the 12 months ending at **Selected month**. The summary shows how many months each ZIP met the budget. The screenshot shows the table sorted newest first. You can also sort by city, ZIP, or rent.

<p align="center">
  <img src="examples/step3.png" alt="Budget summary and monthly rent table for Seattle and Bellevue, sorted newest first" width="600">
</p>

Choose **Browse all ZIP codes** to start without filters or **Start over** to clear the search and return to the welcome screen.

## Dashboard features

### Rent map

The map shows typical rents for the selected month. Larger, darker blue dots indicate higher rents. Gray dots indicate missing data for the selected month. The map uses OpenStreetMap when available, and **Offline map** switches to the bundled basemap.

<p align="center">
  <img src="examples/step4.png" alt="Seattle-area rent map with blue ZIP markers, a gradient scale, and the Offline map switch" width="600">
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

## Team contributions

| Team member | Contributions |
| --- | --- |
| Shuhua Xu | Set up the project structure and contributed to the user stories and component design. Developed rent trend and comparison features, refactored the dashboard into Python modules, and refined the rent map and budget results UI. Added data-conversion scripts, pytest coverage, and Ruff linting in GitHub Actions. |
| Donald Jiahua Luo | Migrated the dashboard to Python and Streamlit, implemented the ZIP map and offline basemap, and contributed data-refresh tests  |
| Jiwei Zheng | Developed the initial web dashboard with interactive map design, rent trend, and output cvs for visualization, updated the use cases and other design documents, and contributed tests and environment configuration. Created and updated README.|
| Xiyu Xie | Contributed the initial Python package configuration and wrote and revised tests for the rent data refresh workflow. |

## Contribution and AI statement 

We used OpenAI Codex as a coding assistant to reorganize the Streamlit application into feature modules, implement parts of the rental comparison and research workflows, add reproducible data-conversion code and edit the documentation such as README format. 

Design
1我们构建了数个user story，并且给每一个user story 拟定了合适的story case，他们的用户画像包括，寻求租房的年轻人，对价格敏感的学生，还有希望从租房市场分一杯羹的专业分析师
2 我们总结不同story的cases，确定了我们网站的核心功能是显示租房价格
3 我们参考了zillow airbnb 以及seattle。gov，看到了现在租房软件或者网站的不足，商业网站往往拒接提供合适的trend（因为他们想要user尽早租房，而不是观望），政府网站的可视化程度则不足
4.有益的发现是，包括政府网站和商业网站都愿意提供房价数据，这让我们进一步探索成为了可能
5.通过结合政府和商业机构的数据我们确定了要以map为base 开发可视化租房趋势软件
6.我们在网站加入搜索功能， 地图，比价排序，让user可以直观的看到他们的需求对应的solution
7.针对专业分析，加入YoY，趋势，及多地同时比较的复杂功能（我们提供的功能超过了zillow能提供的范畴）

Src
1在代码中，我们为了实现地图功能，我们使用xx工具包 而非xx工具包，其中xx语句更加好用
2为实现比价功能 我们使用xx 而非xx，能做到同步比价一次性
3实现数据的导入，我们使用了xx方式，先将数据存入json，再通过读取json的预处理数据，大幅提高了网站响应的速度

AI
1.We drafted pytest cases, and used AI to verify our ideas will cover most cases in the project. We checked the resulting changes by running pytest, rebuilding the processed datasets from their source files. 
Based on our initial implementation of the python functions, AI assisted us to format and implement html code because we think implementing python functions is more important than display them in html. 
During the process of designing the dashboard, we made specialized designs for trends, Maps, sorting order, search format, and display format. These UI design parts were independently completed by the team members, while only the code implementation part was debugged and improved with the help of AI
We also used AI to help process geospatial data for the maps, build and debug Plotly visualizations in Streamlit, and convert source data to JSON.
We reviewed the test code and assertions ourselves to confirm that they checked the expected behavior.  We checked the resulting changes by running pytest and rebuilding the processed datasets from their source files.
During the process of designing the dashboard, we made our own design choices for trend charts, maps, sorting order, search controls, and results layout.  We designed these parts of the interface ourselves and used AI to help debug and improve the code that implemented them.  We also reviewed the application code and docstrings ourselves to check that the implementation followed our designs and that the docstrings explained each function’s purpose, inputs, and outputs clearly enough for a teammate to write tests.



# Seattle Renting Dashboard

## Team contributions

| Team member | Contributions |
| --- | --- |
| Shuhua Xu | Set up the project structure and contributed to the user stories and component design. Developed the rent-trend and comparison features, refactored the dashboard into Python modules, and refined the rent map and budget-results interface. Added data-conversion scripts, pytest coverage, and Ruff linting to GitHub Actions. |
| Donald Jiahua Luo | Migrated the dashboard to Python and Streamlit, implemented the ZIP map and offline basemap, improved the interactive map views, and contributed data-refresh tests. |
| Jiwei Zheng | Developed the initial web dashboard, including its interactive map, rent-trend visualization, and CSV output. Updated the use cases and other design documents, contributed tests and environment configuration, and created and maintained the README. |
| Xiyu Xie | Contributed the initial Python package configuration and wrote and revised tests for the rent-data refresh workflow. |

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

We used OpenAI Codex as a coding assistant during development. It helped us reorganize the Streamlit application into feature modules, debug and improve portions of the rental-comparison workflow, process geospatial data, build Plotly visualizations, convert source data to JSON, and edit documentation such as the README.

We first drafted the pytest cases and expected behavior, then used AI to check whether the proposed cases covered the main workflows and edge cases. We reviewed the resulting tests and assertions ourselves, ran the complete pytest suite, and rebuilt processed datasets from their source files to verify the results.

The team independently created the user stories and made the design choices for the trend charts, maps, sorting order, search controls, comparison features, and results layout. After we implemented the core Python functions, AI helped format portions of the Streamlit HTML/CSS and debug the code that implemented those designs. We reviewed the application code and docstrings ourselves to confirm that the implementation matched our design and that each function's purpose, inputs, and outputs were understandable to another team member.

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
  <img src="images/step1.png" alt="Welcome screen with ZIP and budget inputs" width="600">
</p>

On the results page, you can change the ZIP codes, budget, and county. Choose a time range for the map slider and trend chart. Use **Selected month** to choose the map snapshot and the end month for budget results.

<p align="center">
  <img src="images/step2.png" alt="Filters for ZIP codes, monthly budget, county, time range, and selected month" width="600">
</p>

**Budget results** lists the months at or below budget during the 12 months ending at **Selected month**. The summary shows how many months each ZIP met the budget. The screenshot shows the table sorted newest first; you can also sort by city, ZIP, or rent.

<p align="center">
  <img src="images/step3.png" alt="Budget summary and monthly rent table for Seattle and Bellevue, sorted newest first" width="600">
</p>

Choose **Browse all ZIP codes** to start without filters or **Start over** to clear the search and return to the welcome screen.

## Dashboard features

### Rent map

The map shows typical rents for the selected month. The default regional view colors each ZIP area while keeping the street map visible. **Hotspot view** replaces the region fills with price-scaled dots and retains light ZIP boundaries. In either view, hovering over an area or hotspot displays its ZIP, city, and monthly rent. Gray regions or dots indicate missing data. The map uses OpenStreetMap when available, while **Offline map** switches to the bundled basemap.

<p align="center">
  <img src="images/step4.png" alt="Seattle-area rent map with ZIP regions, hotspot controls, a rent scale, and the Offline map switch" width="600">
</p>



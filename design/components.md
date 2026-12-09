# Component Design

This document maps the three [implemented use cases](use_cases.md) to the modules in [the Python package](../src/seattle_renting_dashboard/) and the checks in [`test/`](../test/).

## Dashboard and shared filters

- **Responsibility.** `dashboard.py` is the Streamlit entry point. It loads the bundled data, restores preferences, and applies ZIP, city, county, budget, and snapshot filters.
- **Interactions.** It passes geography and budget filters to the directory, the matching ZIPs for the selected month to the map, and the selected end month to the comparison tab. The tabs stay separate while sharing those inputs.
- **Checks.** The browser is used for startup, filter behavior, and navigation. The data and calculation paths are also covered by the component tests below.

## Rental map

- **Responsibility.** `rental_map.py` places markers at ZIP centers and sizes them by typical rent. It displays matching ZIPs, supports inspecting a ZIP, and lets users add it to the trend comparison.
- **Interactions.** Plotly renders blue rent markers and gray markers for missing data. OpenStreetMap tiles are loaded when available. The bundled Census roads and water provide an offline basemap.
- **Checks.** Browser checks cover map rendering and the offline option. The Census geometry builder has automated tests for batching, missing polygons, and incomplete responses.

## Rent trends and comparison

- **Responsibility.** `rent_trend.py` loads rent histories, plots time series, and computes indexed rent, year-over-year change, monthly and annualized rent differences, period growth, and monthly volatility.
- **Interactions.** The map can add ZIPs to the comparison. A shared end month and a trend start month define the chart and statistics. Missing observations remain gaps, and unavailable statistics are blank.
- **Checks.** `test_rent_trend.py` covers trend plotting, indexing, and invalid inputs. `test_use_cases.py` checks the rent comparison baseline and ensures gaps do not count as consecutive changes.

## ZIP directory and research export

- **Responsibility.** `zip_directory.py` creates searchable and sortable ZIP-month records, flags missing rents, and provides attributed CSV for local analysis.
- **Interactions.** It uses the dashboard geography, budget, and end month and takes its own start month. The export uses the displayed rows and the dataset's source metadata.
- **Checks.** `test_use_cases.py` checks that filtering and export preserve missing observations and Zillow attribution. The browser is used to check the research workflow across multiple months.

## Data preparation and offline assets

- **Responsibility.** `refresh_data.py` converts Zillow CSV or Numbers files to the bundled rent dataset. `build_zcta_boundaries.py` retrieves Census geometries for the dataset's ZIP codes. `build_seattle_basemap.py` clips and simplifies Census roads and waterways and writes a compressed GeoJSON file.
- **Interactions.** The rent dataset determines the ZIPs to fetch. Those boundaries define the clipping extent for the offline basemap. The app loads the generated files at runtime. See the [README](../README.md#data-and-reproducibility) for data sources.
- **Checks.** `test_data_conversion.py` tests Numbers conversion and mocked Census responses. The refresh tests cover CSV parsing, filtering, and output. The offline builder was verified by regenerating the basemap from the six original Census archives and comparing the decompressed output.

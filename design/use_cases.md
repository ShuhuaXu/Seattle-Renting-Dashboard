# Seattle Area Rental Market Explorer — Use Case Analysis

## Use Case 1: Exploring and Comparing Rental Prices Across Seattle

### Use case being analyzed

**Title:** Exploring and Comparing Rental Prices Across Seattle

**Persona/role and context:** Prospective renter moving to the Seattle area who is unfamiliar with local rental prices and wants to identify affordable locations.

**User’s primary goal:** Explore and compare rental prices across Greater Seattle ZIP codes to identify locations that fit their budget.

**Primary tasks selected for this design:**
- Explore rental prices using an interactive map.
- Search for specific ZIP codes or cities.
- Compare rental prices across multiple locations.
- Filter locations based on a monthly rental budget.

**Standard workflow (user action → system response):**

1. User opens the rental explorer → System displays a map of Greater Seattle with ZIP-code-level rental prices and a color legend.
2. User enters a city, ZIP code, or maximum rental budget → System filters the displayed locations and highlights matching ZIP codes.
3. User selects two or more ZIP codes → System displays a side-by-side comparison of rental prices and calculates estimated monthly and annual price differences.

**Edge/exception condition (from use case or team assumption):**

A selected ZIP code does not have rental data for the requested month, or no ZIP codes satisfy the user's budget.

**System response and what the user can do next:**

The system displays a message explaining that data is unavailable or that no locations match the filters. The user can change the date, increase their budget, or select another ZIP code.

| System responsibility (verb phrase) | Use-case evidence (task, need, preference, or workflow) |
|---|---|
| Display rental prices geographically on an interactive map | User wants to explore rental prices across Seattle ZIP codes |
| Search and filter locations by ZIP code or city | User needs to find specific locations quickly |
| Filter rental locations by monthly budget | User wants to identify affordable locations |
| Compare rental prices across selected ZIP codes | User wants to evaluate multiple locations before choosing where to live |
| Calculate and display rental price differences | User needs understandable monthly and annual cost comparisons |

---

## Use Case 2: Analyzing Historical Rental Market Trends

### Use case being analyzed

**Title:** Analyzing Historical Rental Market Trends

**Persona/role and context:** Seattle resident or long-term renter interested in understanding rental price changes and identifying locations with stable or rapidly increasing rents.

**User’s primary goal:** Understand historical rental market trends and compare price changes across Greater Seattle locations.

**Primary tasks selected for this design:**
- View historical monthly rental prices for selected ZIP codes.
- Compare rental price growth across locations.
- Identify long-term trends, seasonal patterns, and unusual price changes.
- Evaluate historical rental price stability.

**Standard workflow (user action → system response):**

1. User selects one or more ZIP codes → System retrieves historical monthly rental prices and displays them in an interactive line chart.
2. User selects a historical time range → System updates the chart and calculates rental price changes within the selected period.
3. User chooses to compare rental growth or stability → System displays percentage changes, growth rankings, and historical fluctuation indicators.

**Edge/exception condition (from use case or team assumption):**

Some ZIP codes have missing historical observations, or the selected time period does not contain enough data to calculate meaningful trends.

**System response and what the user can do next:**

The system indicates missing observations and displays only valid historical values. It marks unavailable statistics rather than estimating them without explanation. The user can choose a different time range or ZIP code.

| System responsibility (verb phrase) | Use-case evidence (task, need, preference, or workflow) |
|---|---|
| Retrieve and display historical monthly rental prices | User wants to examine past rental market conditions |
| Generate interactive time-series charts | User needs clear historical trend visualizations |
| Filter historical observations by selected dates | User wants customizable time ranges |
| Calculate rental growth rates and percentage changes | User wants to compare price growth across locations |
| Calculate and visualize historical price stability | User wants to identify stable markets, seasonal patterns, and unusual fluctuations |

---

## Use Case 3: Conducting Rental Market Research

### Use case being analyzed

**Title:** Conducting Rental Market Research

**Persona/role and context:** Student or data analyst conducting academic or independent research on Seattle's rental market using historical rental datasets.

**User’s primary goal:** Access reliable, structured rental data for detailed analysis and research without manually processing nationwide datasets.

**Primary tasks selected for this design:**
- Access detailed rental statistics by ZIP code and month.
- Filter and examine historical rental observations.
- Understand data sources, definitions, and missing values.
- Export selected data for further analysis when permitted.

**Standard workflow (user action → system response):**

1. User selects geographic areas and historical dates → System filters the dataset and displays matching rental observations in a structured table.
2. User sorts the data or opens data documentation → System updates the table and provides information about data definitions, sources, and missing values.
3. User requests an export of selected observations → System provides an appropriately attributed downloadable file when permitted by the data provider.

**Edge/exception condition (from use case or team assumption):**

The selected dataset contains missing values, or the requested data export is not permitted by the source's redistribution terms.

**System response and what the user can do next:**

The system identifies missing data and explains relevant limitations. If exporting is restricted, it provides a link to the original source and allows the user to continue examining permitted visualizations and summary statistics.

| System responsibility (verb phrase) | Use-case evidence (task, need, preference, or workflow) |
|---|---|
| Filter and organize rental observations by ZIP code and date | User wants to investigate specific locations and periods |
| Display rental statistics in searchable and sortable tables | User needs structured data for detailed research |
| Identify and report missing historical observations | User needs data quality indicators |
| Provide source documentation and metric definitions | User wants reliable analysis and transparent data sources |
| Export selected data when authorized | User wants to conduct additional analysis using external tools |

---

# Future Implementation Use Cases

The following use cases require additional datasets or analytical models beyond the current Zillow ZIP-code rental dataset.

---

## Use Case 4: Evaluating Housing Affordability

### Use case being analyzed

**Title:** Evaluating Housing Affordability

**Persona/role and context:** Renter concerned about housing affordability who wants to understand whether rental prices are reasonable relative to personal income or local household income levels.

**User’s primary goal:** Identify Greater Seattle locations that are financially affordable based on income rather than rental price alone.

**Primary tasks selected for this design:**
- Compare rental prices with income levels.
- Calculate estimated rent-to-income ratios.
- Identify locations with relatively lower housing cost burdens.

**Standard workflow (user action → system response):**

1. User enters their annual income or selects local household income statistics → System calculates an estimated monthly income for affordability comparisons.
2. User selects ZIP codes to investigate → System retrieves rental price estimates and calculates rent-to-income ratios for each location.
3. User compares affordability results → System displays percentages, charts, and rankings showing the relative affordability of selected locations.

**Edge/exception condition (from use case or team assumption):**

The user enters an invalid income value, or income statistics are unavailable for a selected ZIP code.

**System response and what the user can do next:**

The system asks the user to correct invalid input or indicates that local income information is unavailable. The user can enter personal income instead or choose another ZIP code.

| System responsibility (verb phrase) | Use-case evidence (task, need, preference, or workflow) |
|---|---|
| Accept and validate user-provided income information | User wants affordability comparisons based on personal income |
| Integrate rental estimates with local income statistics | User needs both rental and income data |
| Calculate estimated rent-to-income ratios | User wants to measure rental affordability |
| Visualize affordability differences across locations | User needs clear visual comparisons |
| Rank locations by selected affordability metrics | User wants to identify areas with relatively lower housing cost burdens |

---

## Use Case 5: Finding Affordable Housing with Convenient Transportation

### Use case being analyzed

**Title:** Finding Affordable Housing with Convenient Transportation

**Persona/role and context:** Commuter working or studying in Greater Seattle who wants to balance rental expenses with access to public transportation.

**User’s primary goal:** Identify rental locations that provide a reasonable balance between affordable housing and convenient daily commuting.

**Primary tasks selected for this design:**
- Compare rental prices with public transportation accessibility.
- Explore ZIP codes near major transit stations.
- Identify locations offering a balance between rental cost and commuting convenience.

**Standard workflow (user action → system response):**

1. User enters their workplace or school destination → System identifies the destination and displays nearby public transportation information.
2. User selects a ZIP code or explores the map → System displays typical rental prices, nearby transit stations, and available transportation connections.
3. User compares multiple locations → System presents rental costs alongside estimated transit accessibility or commuting times to support location comparisons.

**Edge/exception condition (from use case or team assumption):**

A selected location has limited public transportation coverage, or transportation data is unavailable for the requested route.

**System response and what the user can do next:**

The system indicates unavailable routes or missing transportation information without inventing travel times. The user can choose another destination, select another ZIP code, or continue comparing rental prices independently.

| System responsibility (verb phrase) | Use-case evidence (task, need, preference, or workflow) |
|---|---|
| Accept workplace or school destinations | User wants to evaluate convenient commuting options |
| Retrieve and display nearby public transit information | User needs transportation accessibility information |
| Integrate rental prices and transit locations on a map | User wants to compare affordability and accessibility geographically |
| Estimate commuting times using available transportation data | User needs to evaluate daily commuting convenience |
| Compare rental costs and transportation accessibility across ZIP codes | User wants to balance housing expenses with transportation convenience |

---

## Use Case 6: Forecasting Future Rental Market Trends

### Use case being analyzed

**Title:** Forecasting Future Rental Market Trends

**Persona/role and context:** Housing market researcher or data analyst interested in using historical Seattle rental data to investigate possible future rental price changes.

**User’s primary goal:** Generate and evaluate short-term rental price forecasts for selected Greater Seattle ZIP codes.

**Primary tasks selected for this design:**
- Generate short-term rental price forecasts for selected ZIP codes.
- Compare predicted rental prices across locations.
- Evaluate forecasting accuracy and uncertainty.

**Standard workflow (user action → system response):**

1. User selects a ZIP code and forecast period → System retrieves available historical rental data and checks whether sufficient observations exist.
2. User requests a rental price forecast → System applies a forecasting model and displays predicted rental prices alongside historical trends.
3. User examines prediction results → System displays uncertainty ranges and available model accuracy metrics, allowing comparisons across locations.

**Edge/exception condition (from use case or team assumption):**

The selected ZIP code has insufficient historical observations for the forecasting model to produce a reliable prediction.

**System response and what the user can do next:**

The system explains that the available data is insufficient and does not generate an unsupported forecast. The user can select another ZIP code, shorten the forecast horizon, or explore historical trends instead.

| System responsibility (verb phrase) | Use-case evidence (task, need, preference, or workflow) |
|---|---|
| Retrieve historical rental observations for forecasting | User needs historical datasets for prediction |
| Validate data availability and forecasting requirements | User needs reliable forecasts and meaningful results |
| Generate rental price predictions using a forecasting model | User wants short-term rental price forecasts |
| Visualize predicted values alongside historical trends | User needs forecast charts for interpreting results |
| Calculate and present model accuracy and uncertainty | User wants to evaluate forecasting performance and prediction uncertainty |

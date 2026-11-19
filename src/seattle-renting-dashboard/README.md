# SoundRent · Greater Seattle Rental Market Explorer

An interactive, **fully local** rental market dashboard using the ZIP-code-level Zillow Observed Rent Index data from the supplied Apple Numbers workbook.

## Launch

1. Download and **extract the entire ZIP project folder**.
2. Open **`index.html`** in Chrome, Safari, Firefox, or Edge. No install, Python, server, API key, or internet connection is required.
3. Use the left-hand filters to choose King, Snohomish, or Pierce County; a city; a month; and a typical-rent budget. You can explore ZIP tiles and search the directory.
4. Add up to four ZIP codes to the trend chart. Switch between **rent**, **annual rent change**, and **indexed growth**; change the time range.
5. Click **Export filtered summary** to save a CSV of the visible monthly snapshot.

If your browser blocks local file loading, you can also start a server in this folder:

```bash
python3 -m http.server 8000
```

Then visit `http://localhost:8000`.

## What's inside

- `index.html` — dashboard layout and components
- `styles.css` — visual styling, desktop and mobile layouts
- `app.js` — filtering, charting, metric calculations, comparison and export logic, all vanilla JavaScript
- `data/zori_seattle.js` — embedded local dataset (loaded as a script to work even with `file://`)
- `data/zori_seattle.json` — equivalent JSON data for future development
- `refresh_data.py` — optional standard-library script to update with a new Zillow CSV of the **same** ZORI series

## Data and definitions

- **Source:** Zillow Research, [Housing Data](https://www.zillow.com/research/data/), data provided by Zillow Group
- **Uploaded file:** `Zip_zori_uc_sfrcondomfr_sm_month.numbers`
- **Measure:** monthly, smoothed Zillow Observed Rent Index (ZORI); **single-family residences and condominiums**. This series should **not** be labeled “average rent” or “rent for all homes.” It is not a current listing database.
- **Filtering:** rows where the Zillow source column `Metro` equals `Seattle-Tacoma-Bellevue, WA` and `State` is `WA`. This corresponds to available ZIP-level observations within King, Snohomish, and Pierce counties.
- **Availability:** 126 ZIP codes with rent data (54 city labels); 141 monthly dates from January 2015 to September 2026.
- **Snapshot:** ZIP-level ZORI for the month selected. For the same month one year earlier, annual change is `(ZORI_t / ZORI_(t-12) − 1) × 100`.
- **Comparison median:** median of **the filtered ZIP-level values**, not the official metro-wide ZORI and not weighted by ZIP population or number of rental units.
- **Price spread:** difference in ZIP-level ZORI, **not** savings guaranteed for any apartment.
- **Monthly budget:** filters areas by ZIP-level typical rent; does not mean rentals at that price are necessarily available.
- **ZIP tile heatmap:** cells are organized by county and ZIP number for browsing, **not** a geographic map.
- **Missing data:** absent observations are omitted from summaries and charts and never represented as zero.

## Updating from a new Zillow CSV

When a new version of the same **ZIP-level, single-family/condo, smoothed monthly ZORI** CSV is downloaded from Zillow Research, run:

```bash
python3 refresh_data.py /path/to/Zip_zori_uc_sfrcondomfr_sm_month.csv
```

This rewrites the local dataset files. Reopen the browser page. The one-file HTML snapshot does **not** update automatically.

## Future possibilities

True geographic ZIP polygons / map, market change decomposition, multi-city mode, transit and affordability overlays, bedroom-specific rental data, property-level amenities and upfront charges. These need additional verified datasets.

## Data usage

This is an independent analytical prototype made from the user's uploaded Zillow Research data. Attribute Zillow Research if you publish your figures or derivatives, review Zillow's latest [data use terms](https://www.zillow.com/research/data/), and confirm whether sharing the embedded/redistributed data is permitted before publishing this repository publicly. The dashboard works offline but does not update automatically.

_Not affiliated with or endorsed by Zillow Group._

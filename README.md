# Where to ski this El Niño winter

An interactive map guide to the 2026–27 super El Niño ski season: NOAA's seasonal outlook odds, snowpack from past super El Niños and this season's snowpack, mapped onto 53 destination resorts in the West and the Northeast, for two trip windows (late December–January and March).

Open `index.html` through any static host (GitHub Pages works as-is). Everything is static: no build step, no API keys, no tile server.

## Data and as-of dates

| Layer | Source | As of |
|---|---|---|
| Forecast odds | NOAA Climate Prediction Center 3-month outlooks (Dec–Feb, Feb–Apr) via the NWS map service | Issued Nov. 19, 2026 |
| This season so far | NRCS SNOTEL snow water equivalent, % of 1991–2020 median | Dec. 16, 2026 |
| Past super El Niños | NRCS SNOTEL, Feb. 1 and Apr. 1 averages of 1983, 1998, 2016 | Historical |
| Resorts | OpenSkiMap (© OpenStreetMap contributors, ODbL): locations and lift-served elevations | Dec. 2026 |
| Base map | Natural Earth 1:10m; US Census boundaries via us-atlas | — |
| Terrain | AWS Terrain Tiles (hillshade and elevation) | — |
| Editorial framing | D. Goodman, "A Super El Niño Is Here. What Does It Mean for Skiing?", The New York Times, Nov. 6, 2026 (paraphrased) | — |

The full method, including how the article's regions were drawn, is in the page's "Sources and method" section.

## Files

| Path | What it is |
|---|---|
| `index.html` | The page (styles and script inline) |
| `layers.json` | Outlook bands, article regions, SNOTEL stations and resorts |
| `base_w.json`, `base_ne.json` | Base map vectors for the two windows |
| `hs_*.jpg`, `el_*.png` | Shaded relief and elevation rasters |
| `leaflet.js`, `leaflet.css` | Leaflet 1.9.4 (BSD-2-Clause), bundled so the page has no CDN dependency |
| `data/raw/` | The primary data pulled for this build: CPC outlooks, SNOTEL readings, OpenSkiMap ski areas, resort list, unboosted hillshades, station names |
| `scripts/browser_fetch.js` | Console snippets used to pull CPC, OpenSkiMap and terrain data |
| `scripts/snotel_reports.md` | The NRCS Report Generator requests behind the SNOTEL files |
| `scripts/select_resorts.py` | Builds `data/raw/resorts.json` (resorts, passes, nearest SNOTEL stations) |
| `scripts/fetch_natural_earth.sh` | Downloads the Natural Earth layers (about 130 MB, not committed) |
| `scripts/make_boundaries.js` | Converts US Census boundaries from `us-atlas` to GeoJSON |
| `scripts/build.py` | Builds every data file the page loads, plus the header ridgelines |

## Rebuild from the raw data

```bash
npm install                      # leaflet, us-atlas, topojson-client
pip install -r requirements.txt  # shapely, numpy, pillow
./scripts/fetch_natural_earth.sh
npm run boundaries
python scripts/select_resorts.py
python scripts/build.py
```

Run from the repository root. With the committed `data/raw/` this reproduces `layers.json`, `base_*.json` and the hillshades exactly.
To refresh the forecast or snowpack, pull new CPC and SNOTEL data as described in `scripts/browser_fetch.js` and `scripts/snotel_reports.md`, then rerun the last two steps.

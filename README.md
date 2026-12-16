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

- `index.html`: the page (styles and script inline)
- `layers.json`: outlook bands, article regions, SNOTEL stations and resorts
- `base_w.json`, `base_ne.json`: base map vectors for the two windows
- `hs_*.jpg`, `el_*.png`: shaded relief and elevation rasters
- `leaflet.js`, `leaflet.css`: Leaflet 1.9.4 (BSD-2-Clause), bundled so the page has no CDN dependency
- `scripts/build.py`: the script that built the data files from the raw downloads (for reference; it expects the raw inputs locally)

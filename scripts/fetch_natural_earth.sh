#!/usr/bin/env bash
# Download the Natural Earth 1:10m layers the base map is built from (about 130 MB, not committed).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/natural_earth
B=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson
for f in ne_10m_admin_0_countries_lakes ne_10m_admin_1_states_provinces_lakes ne_10m_lakes \
         ne_10m_rivers_lake_centerlines ne_10m_roads ne_10m_populated_places_simple; do
  curl -fsSL -o "data/natural_earth/$f.geojson" "$B/$f.geojson"
  echo "fetched $f"
done

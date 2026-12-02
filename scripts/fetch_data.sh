#!/usr/bin/env bash
# Natural Earth layers (public domain) used by src/geo.py.
set -euo pipefail
mkdir -p "$(dirname "$0")/../data/raw"
cd "$(dirname "$0")/../data/raw"
base=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson
for f in ne_10m_admin_0_countries_chn ne_10m_admin_1_states_provinces_lines ne_10m_admin_1_states_provinces \
         ne_50m_rivers_lake_centerlines ne_10m_rivers_lake_centerlines ne_50m_lakes ne_10m_lakes \
         ne_10m_populated_places ne_10m_roads ne_10m_railroads ne_10m_urban_areas; do
  [ -f "$f.geojson" ] || curl -fsSL -o "$f.geojson" "$base/$f.geojson"
done
echo "map data ready"

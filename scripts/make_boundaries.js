// Convert the US Census state and county boundaries in the us-atlas package (TopoJSON)
// into GeoJSON for the build. Run after `npm install`:  node scripts/make_boundaries.js
const fs = require('fs');
const path = require('path');
const topojson = require('topojson-client');
const atlas = require('us-atlas/counties-10m.json');

const out = path.join(__dirname, '..', 'data', 'boundaries');
fs.mkdirSync(out, {recursive: true});
fs.writeFileSync(path.join(out, 'counties.geojson'), JSON.stringify(topojson.feature(atlas, atlas.objects.counties)));
fs.writeFileSync(path.join(out, 'states_usatlas.geojson'), JSON.stringify(topojson.feature(atlas, atlas.objects.states)));
console.log('wrote data/boundaries/counties.geojson and states_usatlas.geojson');

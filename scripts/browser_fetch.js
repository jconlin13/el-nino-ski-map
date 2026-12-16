/* -----------------------------------------------------------------------------
   Browser-console snippets used to pull the primary data.

   The build machine's network could not reach NOAA, OpenSkiMap or the terrain
   tiles directly, so each snippet was run in a browser tab open on the source's
   own site (paste into the DevTools console there). Each one leaves its result
   on `window`; copy it out with `copy(window.X)` and save it under data/raw/.
   ----------------------------------------------------------------------------- */

/* 1. NOAA CPC seasonal outlooks -> data/raw/cpc_raw.json
   Run on https://mapservices.weather.noaa.gov/ (any page).
   Leads 0-2 of the precipitation and temperature services are DJF, JFM and FMA
   for the outlook issued 2026-11-19. Polygons are clipped to the two map
   windows and lightly simplified (Douglas-Peucker, 0.008 degrees); "EC"
   (equal chances) polygons are dropped because unshaded land means EC. */
async function fetchCPC() {
  const clipRing = (ring, [x0, y0, x1, y1]) => {            // Sutherland-Hodgman against a box
    let pts = ring;
    const edges = [
      [p => p[0] >= x0, (a, b) => [x0, a[1] + (x0 - a[0]) / (b[0] - a[0]) * (b[1] - a[1])]],
      [p => p[0] <= x1, (a, b) => [x1, a[1] + (x1 - a[0]) / (b[0] - a[0]) * (b[1] - a[1])]],
      [p => p[1] >= y0, (a, b) => [a[0] + (y0 - a[1]) / (b[1] - a[1]) * (b[0] - a[0]), y0]],
      [p => p[1] <= y1, (a, b) => [a[0] + (y1 - a[1]) / (b[1] - a[1]) * (b[0] - a[0]), y1]],
    ];
    for (const [inside, cross] of edges) {
      const out = [];
      for (let i = 0; i < pts.length; i++) {
        const a = pts[(i + pts.length - 1) % pts.length], b = pts[i];
        if (inside(b)) { if (!inside(a)) out.push(cross(a, b)); out.push(b); }
        else if (inside(a)) out.push(cross(a, b));
      }
      pts = out; if (!pts.length) break;
    }
    return pts;
  };
  const dp = (pts, eps) => {                                   // Douglas-Peucker simplification
    if (pts.length < 4) return pts;
    const keep = new Uint8Array(pts.length); keep[0] = keep[pts.length - 1] = 1;
    const stack = [[0, pts.length - 1]];
    while (stack.length) {
      const [s, e] = stack.pop(); let md = 0, mi = -1;
      const [ax, ay] = pts[s], [bx, by] = pts[e], dx = bx - ax, dy = by - ay, L = Math.hypot(dx, dy) || 1e-9;
      for (let i = s + 1; i < e; i++) { const d = Math.abs(dy * pts[i][0] - dx * pts[i][1] + bx * ay - by * ax) / L; if (d > md) { md = d; mi = i; } }
      if (md > eps) { keep[mi] = 1; stack.push([s, mi], [mi, e]); }
    }
    return pts.filter((_, i) => keep[i]);
  };
  const boxes = {W: [-125, 30.5, -101, 43.5], NE: [-81, 39.5, -66, 48]};
  const res = [];
  for (const svc of ['cpc_sea_precip_outlk', 'cpc_sea_temp_outlk']) for (const lead of [0, 1, 2]) {
    const url = `/vector/rest/services/outlooks/${svc}/MapServer/${lead}/query?where=1%3D1&outFields=valid_seas,prob,cat,fcst_date` +
      `&geometry=-125,31,-65,48.5&geometryType=esriGeometryEnvelope&inSR=4326&spatialRel=esriSpatialRelIntersects&outSR=4326&geometryPrecision=3&f=geojson`;
    const fc = await fetch(url).then(r => r.json());
    for (const [bn, box] of Object.entries(boxes)) for (const f of fc.features) {
      if (f.properties.cat === 'EC') continue;
      const polys = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
      const coords = [];
      for (const poly of polys) {
        const rings = poly.map(r => dp(clipRing(r.slice(0, -1), box), 0.008).map(p => [+p[0].toFixed(3), +p[1].toFixed(3)])).filter(r => r.length >= 3);
        if (rings.length && rings[0].length >= 3) coords.push(rings);
      }
      if (coords.length) res.push({layer: `${svc}_${lead}`, box: bn, seas: f.properties.valid_seas, issued: f.properties.fcst_date,
                                   prob: f.properties.prob, cat: f.properties.cat, coords});
    }
  }
  window.CPC = JSON.stringify(res);
  return res.length;
}

/* 2. OpenSkiMap ski areas -> data/raw/skiareas_osm.json
   Run on https://openskimap.org/. Keeps US downhill ski areas whose centre falls in
   either map window, with OpenSkiMap's lift-served min/max elevation and run length. */
async function fetchSkiAreas() {
  const all = await fetch('https://tiles.openskimap.org/geojson/ski_areas.geojson').then(r => r.json());
  const inBox = (x, y) => (x > -125 && x < -101 && y > 30.5 && y < 43.5) || (x > -81 && x < -66 && y > 39.5 && y < 48);
  const centre = g => { if (g.type === 'Point') return g.coordinates; let sx = 0, sy = 0, n = 0;
    const walk = c => typeof c[0] === 'number' ? (sx += c[0], sy += c[1], n++) : c.forEach(walk); walk(g.coordinates); return [sx / n, sy / n]; };
  const out = [];
  for (const f of all.features) {
    const p = f.properties;
    if (!p.name || !(p.activities || []).includes('downhill')) continue;
    if (!(p.places || []).some(q => q.iso3166_1Alpha2 === 'US')) continue;
    const c = p.viewportHint?.center || centre(f.geometry);
    if (!inBox(c[0], c[1])) continue;
    const s = p.statistics || {};
    const km = Object.values(s.runs?.byActivity?.downhill?.byDifficulty || {}).reduce((a, b) => a + (b.lengthInKm || 0), 0);
    out.push({n: p.name, st: (p.places || []).map(q => q.iso3166_2).join('/'), x: +c[0].toFixed(4), y: +c[1].toFixed(4),
              zmin: s.minElevation, zmax: s.maxElevation, km: +km.toFixed(1), status: p.status, id: p.id, web: (p.websites || [])[0] || ''});
  }
  window.SKIAREAS = JSON.stringify(out);
  return out.length;
}

/* 3. Terrain -> hs_*_orig.jpg (shaded relief) and el_*.png (elevation / 16 m, 8-bit)
   Run on any https page. Uses AWS Terrain Tiles (Terrarium encoding):
   West window at zoom 7, Northeast at zoom 8; the resulting bounds are in data/raw/rasters_meta.json.
   Hillshade: sun azimuth 315, altitude 40, vertical exaggeration 2.2. The elevation PNG is
   downsampled 4x. build.py later boosts hillshade contrast 1.9x into hs_w.jpg / hs_ne.jpg. */
async function fetchTerrain() {
  const lon2x = (lon, z) => (lon + 180) / 360 * 2 ** z;
  const lat2y = (lat, z) => (1 - Math.log(Math.tan(lat * Math.PI / 180) + 1 / Math.cos(lat * Math.PI / 180)) / Math.PI) / 2 * 2 ** z;
  async function mosaic([w, s, e, n], z) {
    const x0 = Math.floor(lon2x(w, z)), x1 = Math.floor(lon2x(e, z)), y0 = Math.floor(lat2y(n, z)), y1 = Math.floor(lat2y(s, z));
    const W = (x1 - x0 + 1) * 256, H = (y1 - y0 + 1) * 256, c = new OffscreenCanvas(W, H), g = c.getContext('2d');
    const jobs = [];
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++)
      jobs.push(fetch(`https://s3.amazonaws.com/elevation-tiles-prod/terrarium/${z}/${x}/${y}.png`)
        .then(r => r.blob()).then(createImageBitmap).then(im => g.drawImage(im, (x - x0) * 256, (y - y0) * 256)));
    await Promise.all(jobs);
    const d = g.getImageData(0, 0, W, H).data, E = new Float32Array(W * H);
    for (let i = 0; i < W * H; i++) E[i] = d[i * 4] * 256 + d[i * 4 + 1] + d[i * 4 + 2] / 256 - 32768;   // Terrarium decode, metres
    return {W, H, E, z};
  }
  window.DEM = {W: await mosaic([-125.5, 30.5, -100.5, 43.5], 7), NE: await mosaic([-81.5, 39.3, -66, 48], 8)};
  return Object.keys(window.DEM);
  /* Hillshade and elevation PNGs were then rendered from window.DEM onto canvases
     (standard Horn-style slope/aspect with Mercator-corrected pixel size) and exported
     with canvas.convertToBlob; see the README for the parameters. */
}

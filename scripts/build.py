"""Build the data files for the El Nino ski map.

Inputs (primary or authoritative sources; see README for how each was pulled):
  - NOAA CPC seasonal outlooks (issued 2026-11-19) via the NWS mapservices ArcGIS REST service
  - NRCS SNOTEL snow water equivalent, % of 1991-2020 median (today + Feb 1 / Apr 1 of 1983, 1998, 2016)
  - OpenSkiMap (OpenStreetMap-derived) ski area locations and lift-served elevations
  - Natural Earth 1:10m vectors (land, states, lakes, rivers, roads, places)
  - US Census county/state boundaries via the us-atlas package
Outputs: layers.json, base_w.json, base_ne.json and the boosted hillshades at the repo root,
plus data/raw/ridge.json (the header ridgelines embedded in index.html).

Run from the repo root after the two fetch steps:  python scripts/build.py
"""
import json, csv, glob, math, os
from collections import defaultdict
from shapely.geometry import shape, mapping, box, Point
from shapely.ops import unary_union
import numpy as np
from PIL import Image

# Paths are relative to the repository root, so run this as: python scripts/build.py
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
NE_DIR = ROOT + 'data/natural_earth/'   # filled by scripts/fetch_natural_earth.sh
DATA = ROOT + 'data/raw/'               # primary data pulled for this build (see README)
BOUND = ROOT + 'data/boundaries/'       # filled by scripts/make_boundaries.js
SITE = ROOT                             # the page and its data files live at the root
meta = json.load(open(DATA + 'rasters_meta.json'))

# Window boxes match the hillshade raster bounds so every layer lines up
WIN = {}
for k, key in (('W', 'W'), ('NE', 'NE')):
    s, w, n, e = meta[key]['bounds']
    WIN[k] = box(w, s, e, n)


def rnd(geom, p=3):
    """Round coordinates to keep files small (3 decimals ~ 100 m)."""
    def r(c):
        if isinstance(c[0], (int, float)):
            return [round(c[0], p), round(c[1], p)]
        return [r(x) for x in c]
    m = mapping(geom)
    return {'type': m['type'], 'coordinates': r(m['coordinates'])}


def load(name):
    return json.load(open(NE_DIR + name + '.geojson'))['features']


def clip_feats(feats, win, tol, keep=lambda p: True, props=lambda p: {}):
    out = []
    for f in feats:
        p = f['properties']
        if not keep(p):
            continue
        g = shape(f['geometry'])
        if not g.intersects(win):
            continue
        g = g.intersection(win).simplify(tol, preserve_topology=True)
        if g.is_empty:
            continue
        out.append({'type': 'Feature', 'properties': props(p), 'geometry': rnd(g)})
    return out


# ---------- 1. Base map ----------
countries = load('ne_10m_admin_0_countries_lakes')
states = load('ne_10m_admin_1_states_provinces_lakes')
lakes = load('ne_10m_lakes')
rivers = load('ne_10m_rivers_lake_centerlines')
roads = load('ne_10m_roads')
places = load('ne_10m_populated_places_simple')

us_land = unary_union([shape(f['geometry']) for f in countries if f['properties']['ADM0_A3'] == 'USA'])

base = {}
for k, win in WIN.items():
    tol = 0.004 if k == 'NE' else 0.006
    land = clip_feats(countries, win, tol, keep=lambda p: p['ADM0_A3'] in ('USA', 'CAN', 'MEX'),
                      props=lambda p: {'c': p['ADM0_A3']})
    # state/province boundaries as lines (polygon boundaries), so shared borders are drawn once per side
    st_lines = []
    for f in states:
        p = f['properties']
        if p['adm0_a3'] not in ('USA', 'CAN', 'MEX'):
            continue
        g = shape(f['geometry'])
        if not g.intersects(win):
            continue
        st_lines.append(g.boundary)
    st_union = unary_union(st_lines).intersection(win)
    # remove coastline from the state-line layer: keep only parts inside land interior
    st_union = st_union.intersection(us_land.buffer(-0.01).union(
        unary_union([shape(f['geometry']) for f in countries if f['properties']['ADM0_A3'] in ('CAN', 'MEX')]).buffer(-0.01)))
    st_union = st_union.simplify(tol)
    state_names = []
    for f in states:
        p = f['properties']
        if p['adm0_a3'] != 'USA':
            continue
        g = shape(f['geometry'])
        c = g.representative_point()
        if win.contains(c):
            state_names.append({'n': p['name'], 'x': round(c.x, 2), 'y': round(c.y, 2)})
    lk = clip_feats(lakes, win, tol, keep=lambda p: (p.get('scalerank') or 9) <= 6, props=lambda p: {'n': p.get('name')})
    rv = clip_feats(rivers, win, tol, keep=lambda p: (p.get('scalerank') or 9) <= 6 and p.get('featurecla') == 'River',
                    props=lambda p: {'n': p.get('name'), 'r': p.get('scalerank')})
    rd = clip_feats(roads, win, tol, keep=lambda p: p.get('sov_a3') == 'USA' and p.get('level') == 'Interstate'
                    and p.get('type') in ('Major Highway', 'Beltway'), props=lambda p: {'n': p.get('name')})
    pl = []
    for f in places:
        p = f['properties']
        if p['adm0_a3'] != 'USA' or p['scalerank'] > 6:
            continue
        pt = Point(p['longitude'], p['latitude'])
        if win.contains(pt):
            pl.append({'n': p['name'], 'x': round(p['longitude'], 3), 'y': round(p['latitude'], 3),
                       'r': p['scalerank'], 'pop': p['pop_max']})
    base[k] = {'land': land, 'states': rnd(st_union), 'stateNames': state_names, 'lakes': lk,
               'rivers': rv, 'roads': rd, 'places': pl}

# ---------- 2. CPC outlooks: clip to US land, make non-overlapping probability bands ----------
cpc_raw = json.load(open(DATA + 'cpc_raw.json'))
issued_ms = cpc_raw[0]['issued']
LAYER = {'cpc_sea_precip_outlk_0': ('precip', 'DJF'), 'cpc_sea_precip_outlk_1': ('precip', 'JFM'),
         'cpc_sea_precip_outlk_2': ('precip', 'FMA'), 'cpc_sea_temp_outlk_0': ('temp', 'DJF'),
         'cpc_sea_temp_outlk_1': ('temp', 'JFM'), 'cpc_sea_temp_outlk_2': ('temp', 'FMA')}
groups = defaultdict(list)
for f in cpc_raw:
    var, seas = LAYER[f['layer']]
    polys = [shape({'type': 'Polygon', 'coordinates': [r + [r[0]] for r in P]}).buffer(0) for P in f['coords']]
    groups[(var, seas, f['cat'], f['prob'])].append(unary_union(polys))

cpc = {}       # cpc[win][var][seas] -> list of {c, p, geometry}
cpc_full = {}  # unclipped-to-window merged polygons for point lookups
for (var, seas, cat, prob), gs in groups.items():
    cpc_full.setdefault((var, seas, cat), {})[prob] = unary_union(gs)
for (var, seas, cat), byp in cpc_full.items():
    probs = sorted(byp)
    for i, p in enumerate(probs):
        band = byp[p]
        higher = [byp[q] for q in probs[i + 1:]]
        if higher:
            band = band.difference(unary_union(higher))
        band = band.intersection(us_land)
        for k, win in WIN.items():
            g = band.intersection(win).simplify(0.008, preserve_topology=True)
            if g.is_empty or g.area < 1e-4:
                continue
            cpc.setdefault(k, {}).setdefault(var, {}).setdefault(seas, []).append(
                {'type': 'Feature', 'properties': {'c': cat, 'p': p}, 'geometry': rnd(g)})


def cpc_at(var, seas, x, y):
    """Return (category, probability) of the CPC outlook at a point; EC when inside no band."""
    pt = Point(x, y)
    best = ('EC', 33)
    for (v, s, cat), byp in cpc_full.items():
        if v != var or s != seas:
            continue
        for p in sorted(byp):
            if byp[p].contains(pt):
                best = (cat, p)
    return best

# ---------- 3. Article regions from real boundaries ----------
counties = json.load(open(BOUND + 'counties.geojson'))['features']
ustates = json.load(open(BOUND + 'states_usatlas.geojson'))['features']
S = {f['properties']['name']: shape(f['geometry']) for f in ustates}
C = {f['id']: shape(f['geometry']) for f in counties}
cnames = {f['id']: f['properties']['name'] for f in counties}


def county_union(state_fips, codes):
    return unary_union([C[state_fips + c] for c in codes])

so_co = county_union('08', ['007', '021', '023', '033', '053', '067', '079', '083', '091', '105', '111', '113', '003', '109', '055', '071', '027'])
cen_co = county_union('08', ['037', '117', '097', '065', '015', '051', '049', '019', '093', '047'])
cs_ut = county_union('49', ['023', '039', '041', '027', '031', '055', '015', '001', '021', '017', '025', '053', '037', '019', '007'])

Q_MORE = ("Long-range forecasts suggest more snow than normal in California (including Mammoth Lakes and "
          "Lake Tahoe), Nevada, New Mexico, Southern Colorado and central and southern Utah.")
Q_CEN = "Forecasters say it is not yet clear how central Colorado will be affected; March and April are the best bet."
Q_NNE = "The forecast for northern New England is unclear, with the possibility of near or above average snowfall."
Q_NY = ("The Northeast, including upstate New York, is expected to be warmer, with above-normal precipitation; "
        "it is unclear whether that means snow or rain.")
Q_SNE = "Southern New England is among the regions likely to see less snow than average."

regions = [
    ('more', 'California', S['California'], Q_MORE),
    ('more', 'Nevada', S['Nevada'], Q_MORE),
    ('more', 'New Mexico', S['New Mexico'], Q_MORE),
    ('more', 'Southern Colorado', so_co, Q_MORE),
    ('more', 'Central and southern Utah', cs_ut, Q_MORE),
    ('unclear', 'Central Colorado', cen_co, Q_CEN),
    ('unclear', 'Northern New England', unary_union([S['Vermont'], S['New Hampshire'], S['Maine']]), Q_NNE),
    ('unclear', 'Upstate New York', S['New York'], Q_NY),
    ('less', 'Southern New England', unary_union([S['Massachusetts'], S['Connecticut'], S['Rhode Island']]), Q_SNE),
]
art = {}
for kind, name, g, q in regions:
    for k, win in WIN.items():
        gg = g.intersection(win).simplify(0.006, preserve_topology=True)
        if gg.is_empty:
            continue
        art.setdefault(k, []).append({'type': 'Feature', 'properties': {'k': kind, 'n': name, 'q': q}, 'geometry': rnd(gg)})


def region_at(x, y):
    pt = Point(x, y)
    for kind, name, g, q in regions:
        if g.contains(pt):
            return {'k': kind, 'n': name}
    return None

# ---------- 4. SNOTEL ----------
stations = {}
for f in glob.glob(DATA + 'snotel_now_*.csv'):
    stt = f[-6:-4]
    for r in csv.reader(open(f)):
        stations[r[0]] = {'id': r[0], 'st': stt, 'y': float(r[1]), 'x': float(r[2]), 'ft': int(r[3]), 'now': int(r[4])}
hist = defaultdict(dict)
for f in glob.glob(DATA + 'hist_*.txt'):
    tag = f.split('hist_')[1][:-4]  # e.g. 1983-02
    for line in open(f):
        sid, v = line.strip().split(',')
        hist[sid][tag] = int(v)


def analog(sid, month):
    """Mean % of median across the three very strong El Nino winters; zeros treated as missing."""
    vals = [hist[sid].get(f'{y}-{month}') for y in (1983, 1998, 2016)]
    vals = [v for v in vals if v]
    return (round(sum(vals) / len(vals)), len(vals)) if vals else (None, 0)

snotel = []
for sid, s in stations.items():
    a, na = analog(sid, '02')
    b, nb = analog(sid, '04')
    snotel.append({'id': sid, 'st': s['st'], 'x': s['x'], 'y': s['y'], 'ft': s['ft'], 'now': s['now'],
                   'a': a, 'na': na, 'b': b, 'nb': nb})

# ---------- 5. Resorts ----------
resorts = json.load(open(DATA + 'resorts.json'))


def km(a, b, c, d):
    return 6371 * math.acos(min(1, math.sin(math.radians(a)) * math.sin(math.radians(c)) +
                               math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.cos(math.radians(b - d))))

EXPERT = {
    'collentine': "Sam Collentine (OpenSnow) picks northern New Mexico and southern Colorado for late February into March",
    'collentine_b': "Sam Collentine (OpenSnow) names Lake Tahoe in February and March as a strong backup",
    'merrill': "Chad Merrill (AccuWeather) favors western Colorado, Utah and the Sierra, especially high-elevation resorts",
    'pastelok': "Paul Pastelok (AccuWeather) expects Colorado to get enough snow in the heart of the season",
    'cohen': "Judah Cohen (M.I.T.) says that when in doubt, go to Utah",
}
out_res = []
for r in resorts:
    x, y = r['lon'], r['lat']
    rec = {k: r[k] for k in ('name', 'region', 'win', 'lon', 'lat', 'base_m', 'top_m', 'runs_km')}
    rec['pass'] = r['pass_']
    for wkey, seas in (('a', 'DJF'), ('b', 'FMA')):
        rec['p' + wkey] = cpc_at('precip', seas, x, y)
        rec['t' + wkey] = cpc_at('temp', seas, x, y)
    rec['region_art'] = region_at(x, y)
    if r['win'] == 'W':
        near = sorted(snotel, key=lambda s: km(y, x, s['y'], s['x']))
        near = [s for s in near if km(y, x, s['y'], s['x']) <= 25][:3]
        if near:
            rec['sn'] = [s['id'] + ' ' + s['st'] for s in near]
            rec['now'] = round(sum(s['now'] for s in near) / len(near))
            av = [s['a'] for s in near if s['a']]
            bv = [s['b'] for s in near if s['b']]
            rec['ana'] = round(sum(av) / len(av)) if av else None
            rec['anb'] = round(sum(bv) / len(bv)) if bv else None
    ex = []
    n, reg = r['name'], r['region']
    if n in ('Taos', 'Ski Santa Fe', 'Wolf Creek', 'Telluride'):
        ex.append(EXPERT['collentine'])
    if reg == 'Lake Tahoe':
        ex.append(EXPERT['collentine_b'])
    if reg in ('Lake Tahoe', 'Eastern Sierra') or reg in ('Wasatch', 'Southern Utah') or n in ('Telluride', 'Crested Butte', 'Aspen Snowmass', 'Purgatory'):
        ex.append(EXPERT['merrill'])
    if reg in ('Wasatch', 'Southern Utah'):
        ex.append(EXPERT['cohen'])
    if 'Colorado' in reg:
        ex.append(EXPERT['pastelok'])
    rec['ex'] = ex
    out_res.append(rec)

# ---------- 6. Locator (very simplified states) ----------
loc = []
for name, g in S.items():
    if name in ('Alaska', 'Hawaii', 'Puerto Rico', 'Guam', 'American Samoa', 'Commonwealth of the Northern Mariana Islands', 'United States Virgin Islands'):
        continue
    loc.append({'type': 'Feature', 'properties': {}, 'geometry': rnd(g.simplify(0.15, preserve_topology=True), 2)})

# ---------- 5b. Station names ----------
# Names come from a public mirror of NRCS station metadata (data/raw/stations.geojson), with NRCS's own
# current names (from its Dec. 16, 2026 report header) overriding it for the 66 stations behind resort figures.
NRCS_NAMES = {"1041":"Beaver Ck Village","332":"Ben Lomond Peak","333":"Ben Lomond Trail","335":"Berthoud Summit","340":"Big Meadow","356":"Blue Lakes","366":"Brighton","380":"Butte","1067":"Carson Pass","387":"Cascade #2","1039":"Cascade Mountain","390":"Castle Valley","415":"Copper Mountain","428":"Css Lab","457":"Dry Lake","463":"Echo Peak","921":"Elk Cabin","1049":"Forestdale Creek","485":"Fremont Pass","505":"Grizzly Peak","508":"Hagans Meadow","518":"Heavenly Valley","531":"Hoosier Pass","1050":"Horse Meadow","935":"Jackwhacker Gulch","970":"Jones Pass","564":"Lake Eldora","580":"Lily Pond","582":"Little Bear","586":"Lizard Head Pass","602":"Loveland Basin","615":"Marlette Lake","1040":"Mccoy Park","626":"Midway Valley","628":"Mill-D North","629":"Mineral Creek","652":"Mt Rose Ski Area","669":"North Lost Trail","784":"Palisades Tahoe","1170":"Palo","701":"Porphyry Creek","709":"Rabbit Ears","713":"Red Mountain Pass","715":"Red River Pass #2","1100":"Saint Elmo","922":"Santa Fe","1128":"Sargents Mesa","737":"Schofield Pass","739":"Scotch Creek","766":"Snowbird","780":"Spud Mountain","809":"Tahoe City Cross","1168":"Taos Powderhorn","814":"Thaynes Canyon","820":"Timpanogos Divide","934":"Tolby","825":"Tower","834":"Truckee #2","840":"Upper San Juan","1141":"Upper Taylor","842":"Vail Mountain","846":"Virginia Lakes Ridge","848":"Ward Creek #3","853":"Webster Flat","854":"Wesner Springs","874":"Wolf Creek Summit","750":"Sheldon"}
mirror = {}
for f in json.load(open(DATA + 'stations.geojson'))['features']:
    p = f['properties']
    if p['network'] == 'SNOTEL':
        sid, st, _ = p['code'].split('_')
        mirror[(sid, st)] = p['name']
for s_ in snotel:
    s_['nm'] = NRCS_NAMES.get(s_['id']) or mirror.get((s_['id'], s_['st']))
byid = {(s_['id'], s_['st']): s_ for s_ in snotel}
for r in out_res:
    if r.get('sn'):
        r['snd'] = []
        for code in r['sn']:
            sid, st = code.split()
            s_ = byid[(sid, st)]
            r['snd'].append([s_['nm'] or 'SNOTEL ' + sid, round(km(r['lat'], r['lon'], s_['y'], s_['x'])), s_['ft']])

boundsJ = {k: meta[k]['bounds'] for k in meta}
payload = {
    'issued': issued_ms, 'bounds': boundsJ,
    'el': {k: {'w': meta[k]['elw'], 'h': meta[k]['elh']} for k in meta},
    'cpc': cpc, 'art': art, 'snotel': snotel, 'resorts': out_res, 'loc': loc,
}
json.dump(payload, open(SITE + 'layers.json', 'w'), separators=(',', ':'))
for k in base:
    json.dump(base[k], open(SITE + f'base_{k.lower()}.json', 'w'), separators=(',', ':'))

# ---------- 7. Hillshade contrast boost (multiply-blended in the page) ----------
for k in ('w', 'ne'):
    im = np.asarray(Image.open(DATA + f'hs_{k}_orig.jpg').convert('L')).astype(np.float32)
    im = 255 - np.clip((255 - im) * 1.9, 0, 255)
    Image.fromarray(im.astype(np.uint8)).save(SITE + f'hs_{k}.jpg', quality=78)

# ---------- 8. Header ridgelines ----------
# Two real west-east elevation transects across the Colorado Rockies (39.55N and 39.05N, -107.6 to -104.9),
# sampled from the same elevation raster as the map; index.html embeds these two SVG paths.
el = np.asarray(Image.open(SITE + 'el_w.png').convert('L')).astype(float) * 16
mercY = lambda lat: math.log(math.tan(math.pi/4 + math.radians(lat)/2))
s0, w0, n0, e0 = meta['W']['bounds']
def ridge(lat, lo=1200, hi=4400, h=100):
    row = int((mercY(n0) - mercY(lat)) / (mercY(n0) - mercY(s0)) * el.shape[0])
    xs = np.linspace((-107.6 - w0)/(e0 - w0)*el.shape[1], (-104.9 - w0)/(e0 - w0)*el.shape[1], 300)
    prof = np.convolve([el[row-1:row+2, int(x)].max() for x in xs], np.ones(3)/3, mode='same')
    pts = [(i/(len(prof)-1)*1000, min(h, max(0, h - (v-lo)/(hi-lo)*h))) for i, v in enumerate(prof)]
    return 'M0,%d ' % h + ' '.join(f'L{x:.1f},{y:.1f}' for x, y in pts) + f' L1000,{h} Z'
json.dump({'front': ridge(39.55), 'back': ridge(39.05)}, open(DATA + 'ridge.json', 'w'))

# quick report
for r in out_res:
    print(f"{r['name']:<18}{r['pass']:<12}DJF {r['pa']}  FMA {r['pb']}  now {r.get('now')}  ana {r.get('ana')} anb {r.get('anb')}  {r['region_art']}")
import os
for f in sorted(os.listdir(SITE)):
    print(f, os.path.getsize(SITE + f))

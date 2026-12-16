"""Build data/raw/resorts.json: the 53 destination resorts, matched to OpenSkiMap ski areas.

Input:  data/raw/skiareas_osm.json (US ski areas in the two map windows, pulled from OpenSkiMap's
        ski_areas.geojson with scripts/browser_fetch.js) and data/raw/snotel_now_*.csv.
Output: data/raw/resorts.json with location, lift-served elevation range and the nearest SNOTEL stations.
Pass affiliations are for the 2026-27 season ("Independent" = neither Epic nor Ikon).
"""
import json, math, csv, glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'data', 'raw')
areas = {a['n']: a for a in json.load(open(os.path.join(RAW, 'skiareas_osm.json')))}

# display name, OpenSkiMap name, pass, region, map window
RESORTS = [
    ("Palisades Tahoe", "Palisades Tahoe Olympic Valley", "Ikon", "Lake Tahoe", "W"),
    ("Northstar", "Northstar at Tahoe Resort", "Epic", "Lake Tahoe", "W"),
    ("Heavenly", "Heavenly Mountain Resort", "Epic", "Lake Tahoe", "W"),
    ("Kirkwood", "Kirkwood Mountain Resort", "Epic", "Lake Tahoe", "W"),
    ("Sugar Bowl", "Sugar Bowl Resort", "Ikon", "Lake Tahoe", "W"),
    ("Sierra-at-Tahoe", "Sierra-at-Tahoe Ski Resort", "Ikon", "Lake Tahoe", "W"),
    ("Mt. Rose", "Mount Rose Ski Tahoe", "Independent", "Lake Tahoe", "W"),
    ("Mammoth Mountain", "Mammoth Mountain", "Ikon", "Eastern Sierra", "W"),
    ("Alta", "Alta Ski Area", "Ikon", "Wasatch", "W"),
    ("Snowbird", "Snowbird", "Ikon", "Wasatch", "W"),
    ("Brighton", "Brighton Resort", "Ikon", "Wasatch", "W"),
    ("Solitude", "Solitude Mountain Resort", "Ikon", "Wasatch", "W"),
    ("Deer Valley", "Deer Valley Resort", "Ikon", "Wasatch", "W"),
    ("Park City", "Park City Mountain Resort", "Epic", "Wasatch", "W"),
    ("Snowbasin", "Snowbasin Resort", "Ikon", "Wasatch", "W"),
    ("Sundance", "Sundance Resort", "Independent", "Wasatch", "W"),
    ("Brian Head", "Brian Head Resort", "Independent", "Southern Utah", "W"),
    ("Vail", "Vail", "Epic", "Central Colorado", "W"),
    ("Beaver Creek", "Beaver Creek Resort (Arrowhead Mountain)", "Epic", "Central Colorado", "W"),
    ("Breckenridge", "Breckenridge Ski Resort", "Epic", "Central Colorado", "W"),
    ("Keystone", "Keystone", "Epic", "Central Colorado", "W"),
    ("Copper Mountain", "Copper Mountain", "Ikon", "Central Colorado", "W"),
    ("Arapahoe Basin", "Arapahoe Basin", "Ikon", "Central Colorado", "W"),
    ("Loveland", "Loveland Basin Ski Area", "Independent", "Central Colorado", "W"),
    ("Winter Park", "Winter Park Resort", "Ikon", "Central Colorado", "W"),
    ("Steamboat", "Steamboat Ski Resort", "Ikon", "Northern Colorado", "W"),
    ("Aspen Snowmass", "Aspen Snowmass", "Ikon", "Central Colorado", "W"),
    ("Crested Butte", "Crested Butte Mountain Resort", "Epic", "Central Colorado", "W"),
    ("Monarch", "Monarch Mountain", "Independent", "Central Colorado", "W"),
    ("Telluride", "Telluride Ski Area", "Epic", "Southern Colorado", "W"),
    ("Purgatory", "Purgatory Resort", "Independent", "Southern Colorado", "W"),
    ("Wolf Creek", "Wolf Creek Ski Area", "Independent", "Southern Colorado", "W"),
    ("Taos", "Taos Ski Valley", "Ikon", "Northern New Mexico", "W"),
    ("Ski Santa Fe", "Ski Santa Fe, Santa Fe, Q38555", "Independent", "Northern New Mexico", "W"),
    ("Angel Fire", "Angel Fire Resort", "Independent", "Northern New Mexico", "W"),
    ("Stowe", "Stowe Mountain Resort", "Epic", "Northern Vermont", "NE"),
    ("Jay Peak", "Jay Peak Resort", "Independent", "Northern Vermont", "NE"),
    ("Smugglers' Notch", "Smugglers' Notch Resort", "Independent", "Northern Vermont", "NE"),
    ("Sugarbush", "Sugarbush Resort", "Ikon", "Northern Vermont", "NE"),
    ("Mad River Glen", "Mad River Glen", "Independent", "Northern Vermont", "NE"),
    ("Killington", "Killington Resort", "Ikon", "Southern Vermont", "NE"),
    ("Okemo", "Okemo Mountain", "Epic", "Southern Vermont", "NE"),
    ("Stratton", "Stratton Mountain Resort", "Ikon", "Southern Vermont", "NE"),
    ("Mount Snow", "Mount Snow", "Epic", "Southern Vermont", "NE"),
    ("Sugarloaf", "Sugarloaf", "Ikon", "Maine", "NE"),
    ("Sunday River", "Sunday River", "Ikon", "Maine", "NE"),
    ("Loon", "Loon Mountain Resort", "Ikon", "White Mountains", "NE"),
    ("Cannon", "Cannon Mountain", "Independent", "White Mountains", "NE"),
    ("Bretton Woods", "Bretton Woods Ski Area", "Ikon", "White Mountains", "NE"),
    ("Wildcat", "Wildcat Mountain", "Epic", "White Mountains", "NE"),
    ("Attitash", "Attitash Mountain Resort", "Epic", "White Mountains", "NE"),
    ("Whiteface", "Whiteface Mountain Ski Center", "Independent", "Adirondacks", "NE"),
    ("Hunter", "Hunter Mountain", "Epic", "Catskills", "NE"),
]

stations = []
for f in glob.glob(os.path.join(RAW, 'snotel_now_*.csv')):
    st = f[-6:-4]
    for r in csv.reader(open(f)):
        stations.append(dict(id=r[0], st=st, lat=float(r[1]), lon=float(r[2]), ft=int(r[3]), pct=int(r[4])))

def km(a, b, c, d):
    """Great-circle distance in km between (lat a, lon b) and (lat c, lon d)."""
    return 6371 * math.acos(min(1, math.sin(math.radians(a)) * math.sin(math.radians(c)) +
                               math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.cos(math.radians(b - d))))

out = []
for name, osm, pas, region, win in RESORTS:
    o = areas[osm]
    rec = dict(name=name, pass_=pas, region=region, win=win, lon=o['x'], lat=o['y'],
               base_m=round(o['zmin']), top_m=round(o['zmax']), runs_km=o['km'], osm_id=o['id'], web=o['web'])
    if win == 'W':  # up to three SNOTEL stations, nearest first (build.py keeps those within 25 km)
        near = sorted(stations, key=lambda s: km(o['y'], o['x'], s['lat'], s['lon']))[:3]
        near = [s for s in near if km(o['y'], o['x'], s['lat'], s['lon']) < 35] or near[:1]
        rec['snotel'] = [(s['st'] + ':' + s['id'], round(km(o['y'], o['x'], s['lat'], s['lon']), 1), s['ft'], s['pct']) for s in near]
    out.append(rec)
json.dump(out, open(os.path.join(RAW, 'resorts.json'), 'w'), indent=0)
print(f'wrote {len(out)} resorts')

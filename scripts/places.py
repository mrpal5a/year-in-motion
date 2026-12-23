#!/usr/bin/env python3
"""Places and maps. Names are searched in lists kept on this computer; only the public lists themselves are downloaded.
usage: places.py find "NAME" [--country IN]       coordinates of a town; add the two-letter country for small places (beaches, temples, peaks)
       places.py trips PROJECT [--home LAT,LON]   days away from home, read from the photos' own GPS
Data: GeoNames (CC BY 4.0) and Natural Earth (public domain)."""
import argparse, functools, io, json, math, os, sys, unicodedata, urllib.request, zipfile
from collections import Counter
from datetime import date
from pathlib import Path
import numpy as np

CACHE = Path.home() / '.cache/year-in-motion'; GEO = 'https://download.geonames.org/export/dump/'; EARTH = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/'
VIEW = dict(zip('ar bd br cn de eg es fr gb gr id in il it jp kr ma np nl pk pl pt ps ru sa se tr tw ua us vn'.split(), 'arg bdg bra chn deu egy esp fra gbr grc idn ind isr ita jpn kor mar nep nld pak pol prt pse rus sau swe tur twn ukr usa vnm'.split()))  # borders as the home country draws them

def get(url, name):
    f = CACHE / name
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True); print(f'downloading {name} (once)', file=sys.stderr, flush=True); tmp = f.with_name(f'{name}.{os.getpid()}.part')
        try:
            with urllib.request.urlopen(url, timeout=90) as r, open(tmp, 'wb') as o:
                while chunk := r.read(1 << 20): o.write(chunk)
            if name.endswith('.geojson'): json.loads(tmp.read_text('utf-8'))
            if name.endswith('.zip') and zipfile.ZipFile(tmp).testzip(): raise ValueError('damaged file')
        except Exception as e: tmp.unlink(missing_ok=True); sys.exit(f'could not download {name}: {e}. Check the internet connection and run this again.')
        tmp.replace(f)
    return f

def towns(country=None):
    name = country.upper() if country else 'cities500'; z = zipfile.ZipFile(get(GEO + name + '.zip', name + '.zip'))
    for line in io.TextIOWrapper(z.open(name + '.txt'), 'utf-8'):
        c = line.rstrip('\n').split('\t'); yield dict(name=c[1], plain=c[2], other=c[3], lat=float(c[4]), lon=float(c[5]), kind=c[7], country=c[8], region=c[10], people=int(c[14] or 0))
@functools.lru_cache
def cities(): return sorted((t for t in towns() if t['people'] >= 60000 and t['kind'] != 'PPLX'), key=lambda t: -t['people'])
def regions(): return {l.split('\t')[0]: l.split('\t')[1] for l in get(GEO + 'admin1CodesASCII.txt', 'admin1.txt').read_text('utf-8').splitlines()}
def simple(s): return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c)).casefold().strip()
def km(a, b):
    p, q = math.radians(a[0]), math.radians(b[0]); h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))

def find(name, country=None):
    q, hits = simple(name), []
    for t in towns(country):
        names = [simple(t['name']), simple(t['plain'])]; near = 0 if q in names else 1 if q in t['other'].casefold().split(',') else 2 if any(n.startswith(q) for n in names) else 3 if q in names[0] else 9
        if near < 9: hits.append((near, -t['people'], len(hits), t))
    R = regions(); return [dict(t, region=R.get(f"{t['country']}.{t['region']}", '')) for *_, t in sorted(hits)[:8]]

def trips(P, home):
    items = [i for i in json.loads((P / 'library.json').read_text())['items'] if i.get('gps')]
    if not items: return print('no GPS in these photos: ask the user for places and dates')
    if not home: home, n = Counter((round(i['gps'][0], 1), round(i['gps'][1], 1)) for i in items).most_common(1)[0]; print(f'most photos with GPS ({n}) are from near {home[0]}, {home[1]}: probably home, ask to confirm')
    T, R, groups = list(towns()), regions(), []; xy = np.array([(t['lat'], t['lon']) for t in T])
    def near(g): t = T[int(np.argmin((xy[:, 0] - g[0]) ** 2 + ((xy[:, 1] - g[1]) * math.cos(math.radians(g[0]))) ** 2))]; return f"{t['name']}, {R.get(t['country'] + '.' + t['region'], '')}, {t['country']}"
    for i in items:
        d = date.fromisoformat(i['when'][:10])
        if km(home, i['gps']) < 40: continue
        if groups and (d - groups[-1]['end']).days <= 1 and km(groups[-1]['at'], i['gps']) < 60: groups[-1]['end'] = d; groups[-1]['ids'].append(i['id'])
        else: groups.append(dict(start=d, end=d, at=i['gps'], ids=[i['id']]))
    print(f'home looks like {near(home)}')
    for g in groups: print(f"{g['start']}{'' if g['end'] == g['start'] else ' to ' + str(g['end'])}  {near(g['at'])}  lat {g['at'][0]:.4f} lon {g['at'][1]:.4f}  {km(home, g['at']):.0f} km  {len(g['ids'])} shots: {', '.join(g['ids'][:6])}")
    if not groups: print('no photos more than 40 km from home')

# ---- maps: cut the land to what the camera will see, with detail only where it is seen close up
def flat(lat, lon): return (lon, -math.degrees(math.log(math.tan(math.pi / 4 + math.radians(max(-84, min(84, lat))) / 2))))
def thin(r, e, w):
    """drop points that move the line by less than e (Douglas-Peucker); w asks for more detail in some areas"""
    keep = np.zeros(len(r), bool); keep[[0, -1]] = 1; todo = [(0, len(r) - 1)]
    if np.allclose(r[0], r[-1]) and len(r) > 3: m = int(np.hypot(*(r - r[0]).T).argmax()); keep[m] = 1; todo = [(0, m), (m, len(r) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2: continue
        d, q = r[b] - r[a], r[a + 1:b] - r[a]; n = math.hypot(*d); h = (np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / n if n > 1e-9 else np.hypot(q[:, 0], q[:, 1])) * w[a + 1:b]; i = int(h.argmax())
        if h[i] > e: i += a + 1; keep[i] = 1; todo += [(a, i), (i, b)]
    return r[keep]
def crop(r, box):
    for axis, limit, side in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        if len(r) < 3: return r[:0]
        ins = (r[:, axis] - limit) * side >= 0
        if ins.all(): continue
        out = []
        for i in range(len(r)):
            p, q = r[i - 1], r[i]
            if ins[i] != ins[i - 1]: out.append(p + (q - p) * ((limit - p[axis]) / (q[axis] - p[axis])))
            if ins[i]: out.append(q)
        r = np.array(out).reshape(-1, 2)
    return r
@functools.lru_cache
def shapes(kind, cc=''):
    name = {'land': 'ne_10m_admin_0_countries' + (f'_{VIEW[cc.lower()]}' if cc.lower() in VIEW else ''), 'states': 'ne_10m_admin_1_states_provinces', 'lakes': 'ne_10m_lakes', 'rivers': 'ne_10m_rivers_lake_centerlines'}[kind]; S = []
    for f in json.loads(get(EARTH + name + '.geojson', name + '.geojson').read_text('utf-8'))['features']:
        g = f['geometry'] or {'type': '', 'coordinates': []}; c = g['coordinates']; one = []
        for r in {'Polygon': c[:1], 'MultiPolygon': [p[0] for p in c] if g['type'] == 'MultiPolygon' else [], 'LineString': [c], 'MultiLineString': c}.get(g['type'], []):
            r = np.array([p[:2] for p in r], float); r[:, 1] = -np.degrees(np.log(np.tan(np.pi / 4 + np.radians(np.clip(r[:, 1], -84, 84)) / 2))); one.append((r, r.min(0), r.max(0)))
        if one: S.append(one)
    return S
def inside(p, r): x, y = r.T; x2, y2 = np.roll(x, 1), np.roll(y, 1); m = (y > p[1]) != (y2 > p[1]); return bool(np.sum(p[0] < (x2 - x)[m] * (p[1] - y[m]) / (y2 - y)[m] + x[m]) % 2)
def draw(features, box, z, zooms=(), line=False, least=5, loose=.9):
    n, out = max(1, math.ceil(math.log10(max(z, *[k for _, k in zooms] or [z]))) + 1), []
    for one in features:
        for r, lo, hi in one:
            for turn in (-360, 0, 360):                      # the world repeats, so flights may cross the date line
                a, b = lo + (turn, 0), hi + (turn, 0)
                if b[0] < box[0] or a[0] > box[2] or b[1] < box[1] or a[1] > box[3] or max(b - a) * z < least: continue
                q = r + (turn, 0); w = np.ones(len(q))
                for v, k in zooms: w = np.maximum(w, np.where((q[:, 0] > v[0]) & (q[:, 0] < v[2]) & (q[:, 1] > v[1]) & (q[:, 1] < v[3]), k / z, 1))
                q = thin(q, loose / z, w)
                if not line: q = crop(q, box)
                if len(q) > (1 if line else 2): out.append('M' + 'L'.join(f'{x:.{n}f} {y:.{n}f}' for x, y in q) + ('' if line else 'Z'))
    return ''.join(out)
def around(p, z): return (p[0] - 1400 / z, p[1] - 3700 / z, p[0] + 1400 / z, p[1] + 2000 / z)   # what ground() in engine.js can show
def union(*b): return (min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b))
def layer(box, z, cc, zooms=(), south=False):
    near, L = z > 30, shapes('land', cc)
    if not south: L = [[q for q in one if q[1][1] < 78] for one in L]   # Antarctica would only show as a hard edge
    return dict(land=draw(L, box, z, zooms), coast=draw(L, box, z, least=16, loose=5), lakes=draw(shapes('lakes'), box, z, zooms, least=14), states=draw(shapes('states'), box, z, zooms, least=26, loose=1.3) if near else '', rivers=draw(shapes('rivers'), box, z, zooms, line=True, least=90, loose=1.2) if near else '')
def trip_map(home, to, cc=''):
    O, Z = flat(home['lat'], home['lon']), flat(to['lat'], to['lon']); Z = (Z[0] + 360 * round((O[0] - Z[0]) / 360), Z[1])   # fly the short way round
    z = min(620 / max(.01, math.hypot(O[0] - Z[0], O[1] - Z[1])), 6000); mid = ((O[0] + Z[0]) / 2, (O[1] + Z[1]) / 2); box = union(around(mid, z), around(Z, z)); M = layer(box, z, cc, south=min(home['lat'], to['lat']) < -58)
    if km((home['lat'], home['lon']), (to['lat'], to['lon'])) > 150:
        real = ((Z[0] + 180) % 360 - 180, Z[1]); hit = next((one for one in shapes('states') if any((lo <= real).all() and (hi >= real).all() and inside(real, r) for r, lo, hi in one)), None)
        if hit: M['region'] = draw([hit], box, z)
    names = []
    for t in cities():
        p = flat(t['lat'], t['lon']); p = (p[0] + 360 * round((mid[0] - p[0]) / 360), p[1]); far = lambda q, w, h: abs(p[0] - q[0]) * z > w or abs(p[1] - q[1]) * z > h
        if abs(p[0] - mid[0]) * z < 470 and abs(p[1] - mid[1]) * z < 560 and far(O, 150, 170) and far(Z, 150, 170) and all(far(q, 260, 130) for _, q in names): names.append((t['name'], p))
        if len(names) == 6: break
    return dict(M, **{'from': O, 'to': Z}, z=z, cities=names)
def year_map(home, places, cc=''):
    O = flat(home['lat'], home['lon']); ps = sorted({p['name']: p for p in places}.values(), key=lambda p: km((home['lat'], home['lon']), (p['lat'], p['lon']))); at = []
    for p in ps: x, y = flat(p['lat'], p['lon']); at.append((x + 360 * round((O[0] - x) / 360), y))
    def frame(pts): a = np.array(pts); lo, hi = a.min(0), a.max(0); return dict(cam=[float(v) for v in (lo + hi) / 2], z=float(np.clip(min(680 / max(hi[0] - lo[0], 1e-6), 620 / max((hi[1] - lo[1]) * .9, 1e-6)), 1.3, 1100)))
    keys = [dict(frame([O, at[0]]), i=0)]
    for i in range(1, len(at)):                              # step back only when the next place is out of view
        k = keys[-1]
        if abs(at[i][0] - k['cam'][0]) * k['z'] > 420 or abs(at[i][1] - k['cam'][1]) * k['z'] * .9 > 360: keys.append(dict(frame([O, *at[:i + 1]]), i=i))
    for a, b in zip(keys, [*keys[1:], dict(i=len(at))]): a['last'] = b['i'] - 1
    near = [((k['cam'][0] - 700 / k['z'], k['cam'][1] - 1100 / k['z'], k['cam'][0] + 700 / k['z'], k['cam'][1] + 900 / k['z']), k['z']) for k in keys[:-1]]
    return dict(layer(union(*[around(k['cam'], k['z']) for k in keys]), keys[-1]['z'], cc, near, min(p['lat'] for p in [home, *ps]) < -58), home=O, places=[dict(name=p['name'], at=q) for p, q in zip(ps, at)], keys=keys)

if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = a.add_subparsers(dest='do', required=True); f = s.add_parser('find'); f.add_argument('name'); f.add_argument('--country'); t = s.add_parser('trips'); t.add_argument('project'); t.add_argument('--home'); a = a.parse_args()
    if a.do == 'find':
        hits = find(a.name, a.country)
        for h in hits: print(f"{h['name']}, {h['region']}, {h['country']}   lat {h['lat']:.4f} lon {h['lon']:.4f}   people {h['people']:,}   {h['kind']}")
        if not hits: print('nothing found: check the spelling, add --country XX, or ask the user for a map pin (latitude, longitude)')
    else: trips(Path(a.project).expanduser(), tuple(map(float, a.home.split(','))) if a.home else None)

#!/usr/bin/env python3
"""Turn plan.json into a ready-to-draw reel: checks the plan, prepares photos, clips, cut-outs and maps, and prints the timeline.
usage: build.py PROJECT [--dry]      --dry only checks the plan and prints the timeline"""
import argparse, hashlib, json, math, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.dont_write_bytecode = True
import places, prep

ASSETS = Path(__file__).resolve().parent.parent / 'assets'; FPS = 30
# look: fewest shots, most shots, beats, extra beats for each shot after the first, shortest
LOOKS = dict(full=(1, 1, 2.5, 0, 1.5), depth=(1, 1, 2.5, 0, 1.5), card=(1, 3, 2.5, 1.5, 2), split=(2, 2, 2.5, 0, 2), trio=(3, 3, 3.5, 0, 3), prints=(1, 3, 2, .75, 2), popout=(1, 1, 2.5, 0, 2), sticker=(1, 4, 2, 1, 1.5), duo=(2, 2, 3, 0, 2),
             film=(3, 5, 1.5, 1, 3), windows=(2, 4, 2, 1.75, 3), counter=(1, 1, 3.5, 0, 3), colour=(1, 1, 4, 0, 3), blob=(1, 3, 2, 2, 2), lights=(1, 3, 6, 1, 5), mandala=(1, 1, 4, 0, 3), confetti=(1, 1, 4, 0, 3), snow=(1, 1, 4, 0, 3), party=(1, 6, 4, 1, 4))
MOMENTS = ('colour', 'lights', 'mandala', 'confetti', 'snow', 'party')
WORDS = dict(months='January February March April May June July August September October November December'.split(), weekdays=list('SMTWTFS'), days_with_a_photo='days with a photo', places='places', one_year='one year', party='dance', date='d M Y')

class Stop(Exception): pass
def colour_table(f, kind, n=33):
    """turns phone HDR video into normal colours in any ffmpeg; the numbers were fitted to Apple's own conversion (hlg = iPhone; pq = some Android phones, same curve, not compared)"""
    if f.exists(): return
    v = np.linspace(0, 1, n); b, g, r = np.meshgrid(v, v, v, indexing='ij'); e = np.stack([r, g, b], -1).reshape(-1, 3)
    if kind == 'pq': q = e ** (1 / 78.84375); d = (np.maximum(q - .8359375, 0) / (18.8515625 - 18.6875 * q)) ** (1 / .1593017578125) * 10000 / 203 * .32
    else: s = np.where(e <= .5, e * e / 3, (np.exp((e - .55991073) / .17883277) + .28466892) / 12); d = 1.044 * s * np.maximum(s @ [.2627, .678, .0593], 1e-6)[:, None] ** -.11
    d = np.maximum(d @ np.array([[1.6605, -.5876, -.0728], [-.1246, 1.1329, -.0083], [-.0182, -.1006, 1.1187]]).T, 0); k = lambda m: np.where(m <= .75, m, 1 - .25 * np.exp((.75 - m) / .25)); m = np.maximum(d.max(-1, keepdims=True), 1e-6)
    f.parent.mkdir(parents=True, exist_ok=True); np.savetxt(f, np.clip(.94 * d * k(m) / m + .06 * k(d), 0, 1) ** (1 / 2.191), '%.5f', header=f'LUT_3D_SIZE {n}', comments='')

def ink(c): r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)); return '#fff' if .3 * r + .59 * g + .11 * b < .62 else '#17120f'
def lighter(c, k=.22): return '#' + ''.join(f'{round(int(c[i:i + 2], 16) * (1 - k) + 255 * k):02x}' for i in (1, 3, 5))

def day_of(text, year, where):
    try: d = date.fromisoformat(text)
    except (TypeError, ValueError): raise Stop(f'{where}: "date" must look like {year}-03-04, got {text!r}')
    if d.year != year: raise Stop(f'{where}: {text} is not in {year}')
    return d

class Reel:
    def __init__(s, P):
        s.P = P; s.plan = json.loads((P / 'plan.json').read_text('utf-8')); s.beats = json.loads((P / 'beats.json').read_text()); s.lib = {i['id']: i for i in json.loads((P / 'library.json').read_text('utf-8'))['items']}
        s.year = int(s.plan['year']); s.out = set(s.plan.get('leave_out', [])); s.shots, s.scenes, s.used, s.turn, s.bar, s.tripdays = {}, [], [], 0, [], []; s.specs = []
        s.at = 0.0; s.pace = float(s.plan.get('pace', 1)); s.words = WORDS | s.plan.get('words', {}); s.words.setdefault('months_short', [m[:3].upper() for m in s.words['months']])
        for k in s.out - set(s.lib): raise Stop(f'leave_out: there is no {k}')

    def shot(s, spec, where):
        spec = dict(spec) if isinstance(spec, dict) else dict(id=spec); i = spec.get('id')
        if i not in s.lib: raise Stop(f'{where}: there is no photo or video called {i!r}')
        if i in s.out: raise Stop(f'{where}: {i} is on the leave_out list')
        s.specs.append(spec); extra = {k: v for k, v in spec.items() if k != 'id'}; bad = set(extra) - {'start', 'focus', 'zoom', 'cut'}
        if bad: raise Stop(f'{where}: {i} has unknown settings {sorted(bad)}')
        key = i + ('_' + hashlib.md5(json.dumps(extra, sort_keys=True).encode()).hexdigest()[:4] if extra else '')
        if key not in s.shots:
            L = s.lib[i]; d = date.fromisoformat(L['when'][:10]); f = spec.get('focus') or L.get('focus') or [.5, .42]
            s.shots[key] = dict(src=L['path'], video=L['video'], w=L['w'], h=L['h'], fx=f[0], fy=f[1], zoom=spec.get('zoom', 1), m=d.month - 1, d=d.day, sure=L['sure'] and d.year == s.year, start=spec.get('start'), cut=spec.get('cut', True), need=0, id=i, hdr=L.get('hdr'), length=L.get('length', 0))
        return key

    def add(s, look, d, tr=None, td=.6, **k):
        s.scenes.append(dict(s=round(s.at, 3), d=d, look=look, tr=tr, td=min(td, d * .4) if tr else 0, v=len(s.scenes), shots=[]) | {a: b for a, b in k.items() if b is not None}); s.at += d
    def change(s): s.turn += 1; return ['up', 'bars', 'left', 'flip', 'hbars', 'zoom', 'diag', 'tiles', 'right'][s.turn % 9]
    def good(s, k): x = s.shots[k]; return dict(cut=bool(x.get('cutout')), room=bool(x.get('cutout')) and x['top'] > .14, sticker=bool(x.get('sticker')) and not x.get('edge'), land=x['w'] > x['h'] * 1.1)

    def photos(s, look, keys, where, first=None, **k):
        lo, hi, d, more, least = LOOKS[look]
        if not lo <= len(keys) <= hi: raise Stop(f'{where}: "{look}" takes {lo}{"" if lo == hi else f" to {hi}"} shots, got {len(keys)}')
        if look == 'counter' and not k.get('number'): raise Stop(f'{where}: "counter" needs a "number"')
        if look == 'depth' and not s.good(keys[0])['room']: look = 'full'
        if look == 'popout' and not s.good(keys[0])['cut']: look = 'card' if k.get('text') else 'full'
        beats = k.pop('beats', None); d = float(beats) if beats else max(least, round((d + more * (len(keys) - 1)) * s.pace * 2) / 2)
        if beats and d < 1: raise Stop(f'{where}: a scene needs at least 1 beat')
        x = s.shots[keys[0]]; low = look == 'full' and x['fy'] < .5
        s.add(look, d, first or s.change(), shots=keys, low=low or None, **k); s.used = [u for u in s.used if u != look] + [look]

    def arrange(s, keys, where, text=None, sub=None, decor=None, first=None):
        """group loose photos into scenes, always taking the look that was used longest ago"""
        while keys:
            n, g = len(keys), [s.good(k) for k in keys]; can = [('full', 1), ('card', min(n, 2))]
            if n >= 2: can += [('split', 2), ('prints', 2)] + ([('duo', 2)] if all(q['sticker'] for q in g[:2]) else [])
            if n >= 3: can += [('trio', 3), ('film', min(n, 4)), ('prints', 3)]
            if g[0]['room'] and text: can += [('depth', 1)] * 2
            if g[0]['cut'] and g[0]['land']: can.append(('popout', 1))
            if g[0]['sticker'] and not text: can.append(('sticker', next((i for i, q in enumerate(g[:3]) if not q['sticker']), min(n, 3))))
            if n >= 5: can = [c for c in can if c[1] > 1]    # many photos: show them in groups
            age = lambda c: s.used.index(c[0]) if c[0] in s.used else -1
            look, take = min(can, key=lambda c: (age(c), -c[1])); s.photos(look, keys[:take], where, first, text=text, sub=sub, decor=decor); keys, text, sub, first = keys[take:], None, None, None

    def chapter(s, c, n, prev):
        kind = c.get('type'); where = f'chapter {n} ({c.get("title") or c.get("place", {}).get("name") or c.get("month") or kind})'; t0 = s.at
        if kind not in ('month', 'trip', 'moment'): raise Stop(f'{where}: "type" must be month, trip or moment')
        scenes = [dict(q) for q in c.get('scenes', [])]
        for q in scenes: q['shots'] = [s.shot(x, where) for x in q['shots']]
        loose = [s.shot(x, where) for x in c.get('shots', [])]
        if not scenes and not loose: raise Stop(f'{where}: no photos')
        if s.pass_ == 1: return
        if kind == 'month':
            m = int(c['month']) - 1
            if not 0 <= m <= 11: raise Stop(f'{where}: "month" must be 1 to 12')
            when = date(s.year, m + 1, 10); text, first = c.get('title', s.words['months'][m]), None
        else: when = day_of(c.get('date'), s.year, where); text, first = c.get('title') or c.get('place', {}).get('name'), 'circle'
        for i, k in enumerate([k for q in scenes for k in q['shots']] + loose):    # a photo without a sure date belongs to its chapter
            if not s.shots[k]['sure']: s.shots[k].update(m=when.month - 1, d=min(28, 4 + 5 * i) if kind == 'month' else when.day)
        m, d = when.month - 1, when.day; s.bar.append([s.at, when.timetuple().tm_yday])
        if kind == 'trip':
            p, H = c.get('place', {}), s.plan.get('home')
            if not all(k in p for k in ('name', 'lat', 'lon')): raise Stop(f'{where}: a trip needs a place with name, lat and lon')
            if not H: raise Stop('trips need a "home" with name, lat and lon')
            s.tripdays.append(f'{m + 1}-{d}'); same = prev and prev[0] == m; seq = [*prev[1], d] if same else [d]; far = places.km((H['lat'], H['lon']), (p['lat'], p['lon']))
            if far < 1: raise Stop(f'{where}: this place is at home, use "moment" instead of "trip"')
            cal = c.get('calendar') or ('hop' if same else ['wall', 'wheel', 'yearzoom'][s.cal % 3]); s.cal += not same
            if cal not in ('wall', 'wheel', 'yearzoom', 'hop'): raise Stop(f'{where}: "calendar" must be wall, wheel, yearzoom or hop')
            s.add(cal, dict(wall=4, wheel=2.5, yearzoom=4, hop=2 if same else 2.5)[cal], s.change(), m=m, day=d, seq=seq)
            s.add('fly', 4 if far < 150 else 5 if far < 800 else 6, 'circle', .7, o='day' if cal in ('wall', 'hop') else None, om=m, od=d, map=f'trip{n}', at=[p['lon'], p['lat']], name=p['name'], sub=p.get('sub'), m=m, day=d); s.scenes[-1]['at'] = [p['lon'], p['lat']]; s.trips.append((f'trip{n}', p)); prev = (m, seq)
            if not scenes: s.photos(c.get('look') or ('depth' if s.good(loose[0])['room'] and len(s.trips) % 2 else 'full'), loose[:1], where, 'circle', text=text, decor=c.get('decor')); s.scenes[-1]['o'] = [540, 1120]; loose = loose[1:]; text = None
            first = None
        if kind == 'moment' and not scenes:
            look = c.get('look', 'confetti')
            if look not in LOOKS: raise Stop(f'{where}: there is no look called {look!r}')
            hi = LOOKS[look][1]; s.photos(look, loose[:hi], where, first, text=text, decor=c.get('decor')); loose = loose[hi:]; text = first = None
            if look == 'colour' and loose: s.photos('blob', loose[:1], where); loose = loose[1:]
        for i, q in enumerate(scenes):
            look = q.pop('look', None); keys = q.pop('shots')
            if look and look not in LOOKS: raise Stop(f'{where}: there is no look called {look!r}. Choose from: {", ".join(LOOKS)}')
            bad = set(q) - {'text', 'sub', 'beats', 'decor', 'number', 'unit'}
            if bad: raise Stop(f'{where}: unknown scene settings {sorted(bad)}')
            if i == 0: q.setdefault('text', text)
            if look: s.photos(look, keys, where, 'circle' if i == 0 and first else None, **q)
            else: q.pop('beats', None); s.arrange(keys, where, q.get('text'), q.get('sub'), q.get('decor'), 'circle' if i == 0 and first else None)
            if kind == 'trip' and i == 0: s.scenes[-1].update(tr='circle', o=[540, 1120])
        s.arrange(loose, where, None if scenes else text, decor=c.get('decor'), first=first)
        gap = math.ceil(s.at - t0 - 1e-6) - (s.at - t0); s.scenes[-1]['d'] += gap; s.at += gap    # every chapter starts on a full beat
        return prev

    def lay(s, pass_):
        s.pass_, s.scenes, s.used, s.turn, s.bar, s.tripdays, s.trips, s.cal, s.at, prev = pass_, [], [], 0, [], [], [], 0, 0.0, None
        if not s.plan.get('chapters'): raise Stop('the plan has no chapters')
        if pass_ == 2: s.add('opening', 8); s.add('title', 4, text=str(s.plan.get('title') or s.year), shots=[])
        starts = []
        for n, c in enumerate(s.plan['chapters'], 1): starts.append(len(s.scenes)); prev = s.chapter(c, n, prev)
        if pass_ == 1: return
        firsts = [s.scenes[i + (2 if s.scenes[i]['look'] in ('wall', 'wheel', 'yearzoom', 'hop') else 0)]['shots'][0] for i in starts]; every = list(dict.fromkeys(k for q in s.scenes for k in q['shots'])); one = {}
        for k in [*firsts, *every]: one.setdefault(s.shots[k]['id'], k)
        s.pops = sorted([*one.values()][:15], key=lambda k: (s.shots[k]['m'], s.shots[k]['d'])); star = [k for k in one.values() if s.good(k)['sticker']]; pick = star if len(star) >= 3 else [*star, *[k for k in one.values() if k not in star]]
        s.scenes[1]['shots'] = [pick[i * len(pick) // min(5, len(pick))] for i in range(min(5, len(pick)))]
        s.barend = s.at
        if len({p['name'] for _, p in s.trips}) >= 2: s.add('yearmap', 7 + max(0, len(s.trips) - 6) * .5 // 1, 'circle', .8)
        s.barend = s.at if s.trips and s.scenes[-1]['look'] != 'yearmap' else s.barend; wall = [k for k in one.values()]
        if len(wall) >= 8: g = next((q for q in ((6, 7), (5, 7), (5, 6), (4, 6), (4, 5), (3, 5), (3, 4), (2, 4)) if q[0] * q[1] <= len(wall)), (2, 4)); s.add('photowall', 3, 'zoom', .5, shots=[wall[i * len(wall) // (g[0] * g[1])] for i in range(g[0] * g[1])], grid=g)
        s.add('ending', 10 if s.plan.get('signature') or s.plan.get('name') else 7, 'tiles', .9, lines=s.plan.get('ending', ['See you', 'next year']), name=s.plan.get('name', ''))

    # ---- media
    def clip(s, k):
        x = s.shots[k]; n = max(2, int(math.ceil(x['need'] / s.bps * FPS)) + 2); room = max(0, x['length'] - n / FPS - .1); t = min(x['start'], max(0, x['length'] - .3)) if x['start'] is not None else room * .35; out = s.P / 'media/clips' / k; note = out / 'made.json'; want = [x['src'], round(t, 2), n]
        if not note.exists() or json.loads(note.read_text())[:2] != want[:2] or json.loads(note.read_text())[2] < n:
            out.mkdir(parents=True, exist_ok=True); size = "scale='if(gt(iw,ih),-2,1080)':'if(gt(iw,ih),1080,-2)'"; tone = ''
            if x['hdr']: colour_table(out.parent / f"{x['hdr']}.cube", x['hdr']); tone = f"scale=in_color_matrix=bt2020:in_range=tv,format=gbrp10le,lut3d={x['hdr']}.cube,"; size += ':out_color_matrix=bt601:out_range=pc,format=yuvj420p'
            r = prep.run('ffmpeg', '-v', 'error', '-y', '-ss', t, '-i', x['src'], '-frames:v', n, '-vf', f'fps={FPS},{tone}{size}', '-q:v', 3, out / '%04d.jpg', cwd=out.parent)
            for f in out.glob('*.jpg'):
                if int(f.stem) > n: f.unlink()
            if not (out / '0001.jpg').exists(): raise Stop(f"{x['id']}: could not read this video at {t:.1f} s. {r.stderr.decode()[-160:]}")
            note.write_text(json.dumps(want))
        x['clip'] = len(list(out.glob('*.jpg'))); im = Image.open(out / '0001.jpg').convert('RGB'); x['w'], x['h'] = im.size; im.thumbnail((640, 640)); im.save(s.P / 'media/small' / f'{k}.jpg', quality=86)
    def photo(s, k):
        x, f = s.shots[k], s.P / 'media/img' / f'{k}.jpg'
        if not f.exists():
            if not Path(x['src']).exists(): raise Stop(f"{x['id']}: the original is gone: {x['src']}")
            im = prep.open_photo(Path(x['src'])).convert('RGB'); im.thumbnail((2600, 2600), Image.LANCZOS); im.save(f, quality=89); im.thumbnail((640, 640)); im.save(s.P / 'media/small' / f'{k}.jpg', quality=86)
        x['w'], x['h'] = Image.open(f).size
    def cutouts(s):
        C, keys = s.P / 'media/cut', [k for k, x in s.shots.items() if not x['video'] and x['cut']]; todo = [k for k in keys if not (C / f'{k}.png').exists() and not (C / f'{k}.none').exists()]
        if todo:
            files = [s.P / 'media/img' / f'{k}.jpg' for k in todo]; got = prep.vision('cut', str(C), files)
            if not got:
                try:
                    from rembg import new_session, remove; model = new_session()
                    for k, f in zip(todo, files): remove(Image.open(f), session=model).save(C / f'{k}.png')
                except ImportError: print('note: no cut-out tool on this computer (Mac with Xcode tools, or "pip install rembg onnxruntime"), so photos stay whole'); return
        def one(k):
            f, st, x = C / f'{k}.png', C / f's_{k}.png', s.shots[k]
            if not f.exists(): (C / f'{k}.none').touch(); return
            im = Image.open(f).convert('RGBA'); a = np.asarray(im.getchannel('A')) > 128; part = a.mean()
            if not .03 < part < .8: return
            if not s.lib[x['id']].get('faces') and not any(isinstance(q, dict) and q.get('id') == x['id'] and q.get('focus') for q in s.specs): ys, xs = np.where(a); x['fx'], x['fy'] = float(xs.mean() / a.shape[1]), float((ys.min() + .22 * np.ptp(ys)) / a.shape[0])   # no face found: aim at the cut-out
            x['top'] = float(np.argmax(a.mean(1) > .02) / a.shape[0]); x['cutout'] = 1; x['edge'] = bool(max(a[:, 0].mean(), a[:, -1].mean()) > .1 or a[0].mean() > .1)
            if not st.exists():
                if max(im.size) > 1700: im.thumbnail((1700, 1700), Image.LANCZOS); im.save(f)
                p = im.crop(im.getchannel('A').point(lambda v: 255 * (v > 40)).getbbox()); p.thumbnail((1300, 1300), Image.LANCZOS); e = max(6, round(max(p.size) * .009)); big = Image.new('RGBA', (p.width + 4 * e, p.height + 4 * e)); big.paste(p, (2 * e, 2 * e)); al = big.getchannel('A')
                rim = al.filter(ImageFilter.GaussianBlur(e)).point(lambda v: min(255, max(0, (v - 22) * 9))); base = Image.new('RGBA', big.size, 'white'); base.putalpha(rim); base.alpha_composite(big); base.save(st)
            x['sticker'] = list(Image.open(st).size)
        with ThreadPoolExecutor(6) as ex: list(ex.map(one, keys))
    def signature(s):
        """clean the paper away, then number every ink pixel in the order a pen would reach it"""
        from collections import deque
        from scipy import ndimage as nd
        f = Path(s.plan['signature']).expanduser()
        if not f.exists(): raise Stop(f'signature: file not found: {f}')
        im = prep.open_photo(f).convert('RGBA'); page = Image.new('RGBA', im.size, 'white'); page.alpha_composite(im); im = page.convert('L').rotate(float(s.plan.get('signature_turn', 0)), expand=True, fillcolor=255, resample=Image.BICUBIC); im.thumbnail((1400, 1400))
        g = np.asarray(im, float); paper = nd.gaussian_filter(nd.maximum_filter(g, 41), 20); a = np.clip((paper - g) / np.maximum(paper, 1) * 2.4, 0, 1); a[a < .22] = 0; lab, n = nd.label(a > .3, np.ones((3, 3)))
        if not n: raise Stop('signature: no ink found, use dark ink on light paper')
        size = nd.sum(a > .3, lab, range(1, n + 1)); keep = [i + 1 for i in range(n) if size[i] > max(30, size.max() * .004)]; box = {i: q for i, q in enumerate(nd.find_objects(lab), 1) if i in keep}; wide = lambda i: (box[i][1].stop - box[i][1].start) / max(1, box[i][0].stop - box[i][0].start)
        keep.sort(key=lambda i: (len(keep) > 1 and wide(i) > 7, box[i][1].start)); order, T = np.full(g.shape, -1.0), 0           # long flat strokes (underlines) are drawn last
        for i in keep:
            ys, xs = np.where(lab == i); k = int(xs.argmin()); far = {(ys[k], xs[k]): 0}; q = deque(far)
            while q:
                y, x = q.popleft()
                for p in ((y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                    if p not in far and 0 <= p[0] < g.shape[0] and 0 <= p[1] < g.shape[1] and lab[p] == i: far[p] = far[(y, x)] + 1; q.append(p)
            for p, v in far.items(): order[p] = T + v
            T += max(far.values()) + 20
        o = np.clip(order[tuple(nd.distance_transform_edt(order < 0, return_distances=False, return_indices=True))] / T * 65535, 0, 65535).astype(int); al = np.where(nd.binary_dilation(np.isin(lab, keep), iterations=3), a, 0) * 255; ys, xs = np.where(al > 0)
        Image.fromarray(np.dstack([o >> 8, o & 255, al]).astype('u1')[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(s.P / 'media/signature.png')

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('project'); a.add_argument('--dry', action='store_true'); a = a.parse_args(); P = Path(a.project).expanduser().resolve()
    for f, how in (('plan.json', 'write the plan'), ('library.json', 'run prep.py'), ('beats.json', 'run beats.py')):
        if not (P / f).exists(): sys.exit(f'{f} is missing: {how} first')
    try:
        R = Reel(P); R.bps = R.beats['bpm'] / 60; R.lay(1)
        for d in ('img', 'small', 'cut', 'clips'): (P / 'media' / d).mkdir(parents=True, exist_ok=True)
        if not a.dry:
            with ThreadPoolExecutor(6) as ex: list(ex.map(R.photo, [k for k, x in R.shots.items() if not x['video']]))
            R.cutouts()
        R.lay(2)
        for q in R.scenes:
            for k in q['shots']: R.shots[k]['need'] = max(R.shots[k]['need'], q['d'] + 1 + (5 if q['look'] == 'party' else 0))
        if not a.dry:
            vids = [k for k, x in R.shots.items() if x['video']]
            with ThreadPoolExecutor(3) as ex: list(ex.map(R.clip, vids))
            if R.plan.get('signature'): R.signature()
    except Stop as e: sys.exit(f'Plan problem: {e}')
    except KeyError as e: sys.exit(f'Plan problem: {e} is missing')
    B = np.array(R.beats['beats'][:int(R.at) + 6]) * FPS
    if len(B) < R.at + 2 or (R.beats['song'] and B[min(len(B) - 1, int(R.at))] / FPS > R.beats['length']): sys.exit(f"The reel needs {R.at / R.bps:.0f} s of music but the song has {R.beats['length']:.0f} s after the start. Start the song earlier (beats.py --start) or lower \"pace\" in the plan.")
    frames = int(round(float(np.interp(R.at, np.arange(len(B)), B)))); sec = lambda b: float(np.interp(b, np.arange(len(B)), B)) / FPS
    for q in R.scenes: print(f"{int(sec(q['s']) // 60)}:{sec(q['s']) % 60:04.1f}  beat {q['s']:>5g} +{q['d']:<4g} {q['look']:<10} {(q.get('text') or q.get('name') or '')[:26]:<27}{', '.join(R.shots[k]['id'] for k in q['shots'][:5]) if q['look'] not in ('photowall', 'title') else ''}")
    print(f"total {sec(R.at):.1f} s, {R.at:g} beats, {frames} frames, {len({x['id'] for x in R.shots.values()})} photos and videos")
    if a.dry: return
    st = dict(accent='#d30d0c', paper='#f7f7f7', ink='#0b0b0c', palette=['#0b6673', '#ff7d3c', '#f2b51d', '#c2255c', '#2f7d4f']) | R.plan.get('style', {}); st |= dict(on=ink(st['accent']), bright=lighter(st['accent']), ontint=[ink(c) for c in st['palette']]); H = R.plan.get('home'); maps, cache = {}, P / 'maps.json'
    if R.trips:
        want = {n: hashlib.md5(json.dumps([H, p['lat'], p['lon'], 4]).encode()).hexdigest() for n, p in R.trips}; many = R.scenes[-1]['look'] and any(q['look'] == 'yearmap' for q in R.scenes); old = json.loads(cache.read_text()) if cache.exists() else {}; cc = H.get('country', ''); new = {}
        for n, p in R.trips: new[want[n]] = old.get(want[n]) or places.trip_map(H, p, cc); maps[n] = new[want[n]]
        if many: h = hashlib.md5(json.dumps([H, [p for _, p in R.trips], 4], sort_keys=True).encode()).hexdigest(); new[h] = old.get(h) or places.year_map(H, [p for _, p in R.trips], cc); maps['year'] = new[h]
        cache.write_text(json.dumps(new))
    eq = None
    if any(q['look'] == 'party' for q in R.scenes) and R.beats['song']:
        import librosa
        y, sr = librosa.load(P / 'song.wav', sr=22050, offset=R.beats['start'], duration=frames / FPS + 1); M = librosa.feature.melspectrogram(y=y, sr=sr, n_fft=2048, hop_length=735, n_mels=12, fmax=9000) ** .4; eq = np.clip(M / np.percentile(M, 98, axis=1, keepdims=True) * 99, 0, 99).astype(int).T[:frames + 2].tolist()
    ok = [i for i in R.lib.values() if i['when'][:4] == str(R.year) and i['sure'] and i['id'] not in R.out and not {'screenshot', 'text', 'code'} & set(i['flags'])]
    shots = {k: {a: x[a] for a in ('w', 'h', 'fx', 'fy', 'zoom', 'm', 'd', 'sure', 'clip', 'sticker', 'top') if x.get(a) is not None} for k, x in R.shots.items()}
    D = dict(year=R.year, words=R.words, style=st, bt=FPS / R.bps, beats=[round(float(v), 3) for v in B], week=1 if R.plan.get('week_starts') == 'monday' else 0, locale=R.plan.get('locale', 'en'), units=R.plan.get('units', 'km'), home=dict(name=H['name'], at=[H['lon'], H['lat']]) if H else None, days=sorted({f"{int(i['when'][5:7])}-{int(i['when'][8:10])}" for i in ok}), tripdays=R.tripdays, pops=R.pops, bar=R.bar, barend=R.barend, signature='media/signature.png' if R.plan.get('signature') else None, shots=shots, scenes=R.scenes, maps=maps, eq=eq)
    for f in ('page.html', 'engine.js', 'looks.js', 'InterTight.ttf'): shutil.copy2(ASSETS / f, P / f)
    if not (P / 'custom.js').exists(): (P / 'custom.js').write_text('// your own scenes: LOOK.myscene=(b,s,c)=>{...} (see looks.js for examples)\n')
    (P / 'data.js').write_text('window.DATA=' + json.dumps(D, ensure_ascii=False) + ';', 'utf-8')
    # one fingerprint per frame, so render.mjs draws only what changed
    h = lambda *v: hashlib.md5(json.dumps(v, sort_keys=True, default=str).encode()).hexdigest()[:10]; code = [(P / f).read_text('utf-8') for f in ('engine.js', 'looks.js', 'custom.js', 'page.html')]; every = h(code, st, R.words, D['beats'], R.bar, R.barend, D['week'], D['locale'], D['units'], D['home'])
    mt = lambda k: [p.stat().st_mtime for p in ((P / 'media/clips' / k / 'made.json') if R.shots[k]['video'] else (P / 'media/img' / f'{k}.jpg'),)]; one = [h(every, q, [(shots[k], mt(k)) for k in [*q['shots'], *(R.pops if q['look'] == 'opening' else [])]], maps.get(q.get('map') or ('year' if q['look'] == 'yearmap' else '')), D['days'] if q['look'] in ('opening', 'yearzoom') else 0, eq if q['look'] == 'party' else 0) for q in R.scenes]; keys, i = [], 0
    for n in range(frames):
        b = float(np.interp(n, B, np.arange(len(B))))
        while i + 1 < len(R.scenes) and b >= R.scenes[i + 1]['s'] - 1e-3: i += 1
        q = R.scenes[i]; keys.append(one[i] + (one[i - 1] if i and b < q['s'] + q['td'] + .1 else ''))
    (P / 'timeline.json').write_text(json.dumps(dict(frames=frames, beats=D['beats'], title=str(R.plan.get('title') or R.year), scenes=[{k: q.get(k) for k in ('s', 'd', 'look')} for q in R.scenes], keys=keys)))
    cuts = sum(bool(x.get('cutout')) for x in R.shots.values()); print(f'ready to draw. {cuts} photos have a cut-out person or object. Next: look.py to check the scenes.')

if __name__ == '__main__': main()

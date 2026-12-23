#!/usr/bin/env python3
"""Make a pretend photo folder, song and plan, to try the skill without any real photos.
usage: demo.py FOLDER [--small]      then run the commands it prints"""
import json, math, random, subprocess, sys, wave
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
args = [a for a in sys.argv[1:] if a != '--small']; small = '--small' in sys.argv
if not args: sys.exit(__doc__)
F = Path(args[0]).expanduser().resolve(); (F / 'photos').mkdir(parents=True, exist_ok=True); (F / 'project/media/cut').mkdir(parents=True, exist_ok=True); rnd = random.Random(4)
def picture(n, w, h):
    top, low, skin = [tuple(rnd.randrange(a, b) for _ in range(3)) for a, b in ((90, 235), (30, 150), (120, 220))]; im = Image.new('RGB', (w, h)); d = ImageDraw.Draw(im)
    for y in range(h): d.line((0, y, w, y), fill=tuple(int(a + (b - a) * y / h) for a, b in zip(top, low)))
    d.ellipse((w * .62, h * .08, w * .62 + h * .2, h * .28), fill='#ffe9b0'); d.polygon([(0, h * .75)] + [(w * i / 8, h * (.55 + .12 * rnd.random())) for i in range(9)] + [(w, h), (0, h)], fill=tuple(int(c * .7) for c in low))
    me = Image.new('RGBA', (w, h)); p = ImageDraw.Draw(me); x, s = w * (.35 + .3 * rnd.random()), h * .1; coat = tuple(rnd.randrange(40, 240) for _ in range(3)); p.rounded_rectangle((x - s * 1.6, h * .5, x + s * 1.6, h * 1.2), s, fill=coat); p.ellipse((x - s, h * .26, x + s, h * .5), fill=skin)
    for e in (-.35, .35): p.ellipse((x + s * e - s * .1, h * .36, x + s * e + s * .1, h * .36 + s * .2), fill='#222')
    im.paste(me, (0, 0), me); d.text((30, 30), str(n), fill='white', font_size=h // 14); return im, me
# someone in Lima who flies south, east and over the Pacific: checks the southern and western halves of the map and the date line
trips = [('2027-02-18', 'Cusco', 'Peru', -13.5319, -71.967), ('2027-05-09', 'San Carlos de Bariloche', 'Patagonia, Argentina', -41.1335, -71.3103), ('2027-05-21', 'Buenos Aires', 'Argentina', -34.6132, -58.3772), ('2027-10-02', 'Tokyo', 'Japan', 35.6895, 139.6917)]
days = [f'2027-{m:02d}-{d:02d}' for m, d in ((1, 9), (1, 9), (1, 23), (3, 3), (6, 11), (8, 20), (8, 21), (8, 21), (9, 14), (12, 24), (12, 31))] + [t[0] for t in trips for _ in range(4)]
if small: days, trips = ['2027-01-05', '2027-03-12', '2027-03-13', '2027-06-30', '2027-11-02', '2027-11-03'], []
def one(i, day):
    land = i % 3 == 1; w, h = (1600, 1200) if land else (1200, 1600); im, me = picture(i, w, h); f = F / 'photos' / f'demo {i:02d}.jpg'; e = Image.Exif(); e.get_ifd(0x8769)[36867] = (datetime.fromisoformat(day) + timedelta(hours=9, minutes=7 * i)).strftime('%Y:%m:%d %H:%M:%S')
    t = next((t for t in trips if t[0] == day), None); lat, lon = (t[3], t[4]) if t else (-12.0432, -77.0282); dms = lambda v: (int(v), int(v * 60 % 60), round(v * 3600 % 60, 2)); g = e.get_ifd(0x8825); g[1], g[2], g[3], g[4] = 'NS'[lat < 0], dms(abs(lat)), 'EW'[lon < 0], dms(abs(lon)); im.save(f, quality=88, exif=e); me.save(F / 'project/media/cut' / f'img_{i:04d}.png')
for i, day in enumerate(sorted(days), 1): one(i, day)
ids = {f'img_{i:04d}': d for i, d in enumerate(sorted(days), 1)}; of = lambda *q: [k for k, d in ids.items() if d in q]
if small: plan = dict(title='Our little year', year=2027, chapters=[dict(type='month', month=m, shots=[k for k, d in ids.items() if d[5:7] == f'{m:02d}']) for m in (1, 3, 6, 11)])
else:
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=1280x720:rate=30:duration=6', '-metadata', 'creation_time=2027-08-21T15:00:00Z', '-pix_fmt', 'yuv420p', str(F / 'photos/demo clip.mp4')], check=True); sr, bpm = 44100, 97.3; n = sr * 120; t = np.arange(n) / sr; y = np.zeros(n)
    for b in range(int(119 * bpm / 60)):
        k = int((.37 + b * 60 / bpm) * sr); m = np.arange(min(9000, n - k)); loud = .5 if b < 24 else 1; y[k:k + len(m)] += loud * (.9 if b % 4 == 0 else .6) * np.sin(2 * np.pi * (55 + 60 * np.exp(-m / 900)) * m / sr) * np.exp(-m / 2600); q = k + int(30 / bpm * sr); m = m[:1800]
        if q + 1800 < n: y[q:q + 1800] += .18 * loud * np.array([rnd.uniform(-1, 1) for _ in range(1800)]) * np.exp(-m / 350)
    y += .08 * np.sin(2 * np.pi * 220 * t) * (t > 15)
    with wave.open(str(F / 'song.wav'), 'wb') as o: o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr); o.writeframes((np.clip(y * .8, -1, 1) * 32767).astype('<i2').tobytes())
    T = [dict(type='trip', date=d, place=dict(name=a, sub=b, lat=la, lon=lo), shots=of(d)) for d, a, b, la, lo in trips]; T[1]['decor'] = 'hill'; M = lambda m, *d: dict(type='month', month=m, shots=of(*d))
    plan = dict(title='My 2027', year=2027, name='Demo Person', home=dict(name='Lima', lat=-12.0432, lon=-77.0282, country='PE'), chapters=[M(1, '2027-01-09', '2027-01-23'), T[0], M(3, '2027-03-03'), T[1], T[2], M(6, '2027-06-11'), dict(type='moment', look='party', title='Dance night', date='2027-08-21', shots=[*of('2027-08-20', '2027-08-21'), 'vid_0001']), M(9, '2027-09-14'), T[3], dict(type='moment', look='snow', title='Christmas', date='2027-12-24', shots=of('2027-12-24')), dict(type='moment', look='lights', title="New Year's Eve", date='2027-12-31', shots=of('2027-12-31'))])
(F / 'project/plan.json').write_text(json.dumps(plan, indent=1)); S = Path(__file__).resolve().parent; q = lambda *a: ' '.join(f'"{x}"' if ' ' in str(x) else str(x) for x in a); py = sys.executable
print('photos, song and plan are made up. Now run:', q(py, S / 'prep.py', F / 'project', F / 'photos', '--year', 2027), q(py, S / 'beats.py', F / 'project', *(['--silent'] if small else [F / 'song.wav'])), q(py, S / 'build.py', F / 'project'), q(py, S / 'look.py', F / 'project'), q('node', S / 'render.mjs', F / 'project'), q(py, S / 'finish.py', F / 'project'), sep='\n')

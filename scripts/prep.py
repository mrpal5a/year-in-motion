#!/usr/bin/env python3
"""Read photo and video folders (never changing them) into a project: dates, GPS, quality flags and one numbered sheet per month.
usage: prep.py PROJECT --year 2026 FOLDER [FOLDER ...]"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
try:
    import pillow_heif; pillow_heif.register_heif_opener()
except ImportError: pass

HERE, CACHE = Path(__file__).resolve().parent, Path.home() / '.cache/year-in-motion'
PHOTO, VIDEO = {'.jpg', '.jpeg', '.png', '.heic', '.heif', '.webp'}, {'.mp4', '.mov', '.m4v', '.avi', '.mkv', '.webm', '.3gp'}
MONTHS = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()

def run(*a, cwd=None): return subprocess.run([str(x) for x in a], capture_output=True, cwd=cwd)

def open_photo(path):
    try: return ImageOps.exif_transpose(Image.open(path))
    except Exception:
        if path.suffix.lower() not in ('.heic', '.heif'): raise
        with tempfile.TemporaryDirectory() as t:             # no HEIC library: let macOS or ffmpeg convert a copy
            out = Path(t) / 'x.jpg'
            if shutil.which('sips'): run('sips', '-s', 'format', 'jpeg', path, '--out', out)
            else: run('ffmpeg', '-v', 'error', '-i', path, '-frames:v', '1', out)
            im = Image.open(out); im.load(); return ImageOps.exif_transpose(im)

def exif_of(path):
    """date and position from a photo's own data"""
    when = gps = None
    try: e = Image.open(path).getexif()
    except Exception: return None, None, False
    x = e.get_ifd(0x8769)
    for v in (x.get(36867), x.get(36868), e.get(306)):
        try: when = datetime.strptime(str(v).strip('\0 ')[:19], '%Y:%m:%d %H:%M:%S'); break
        except ValueError: pass
    g = e.get_ifd(0x8825)
    try:
        deg = lambda t: float(t[0]) + float(t[1]) / 60 + float(t[2]) / 3600
        lat, lon = deg(g[2]) * (-1 if g[1] == 'S' else 1), deg(g[4]) * (-1 if g[3] == 'W' else 1)
        if (lat or lon) and abs(lat) <= 90 and abs(lon) <= 180: gps = [round(lat, 5), round(lon, 5)]
    except Exception: pass
    return when, gps, bool(e.get(271))

def probe(path):
    r = run('ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', path)
    j = json.loads(r.stdout or b'{}'); v = next((s for s in j.get('streams', []) if s.get('codec_type') == 'video'), None)
    if not v: raise ValueError('no picture in this video')
    tags = {k.lower(): t for s in (v, j['format']) for k, t in (s.get('tags') or {}).items()}
    when = None
    for k in ('com.apple.quicktime.creationdate', 'creation_time'):      # stored in UTC or with a zone: turn into local time
        try: when = datetime.fromisoformat(re.sub(r'([+-]\d\d)(\d\d)$', r'\1:\2', tags[k].replace('Z', '+00:00')))
        except (KeyError, ValueError): continue
        when = when.replace(tzinfo=None) if k.startswith('com') else when.astimezone().replace(tzinfo=None)
        break
    m = re.match(r'([+-]\d+\.?\d*)([+-]\d+\.?\d*)', next((t for k, t in tags.items() if 'location' in k), ''))
    turn = next((abs(int(d['rotation'])) for d in v.get('side_data_list', []) if 'rotation' in d), 0)
    w, h = v['width'], v['height']
    return dict(when=when, gps=[float(m[1]), float(m[2])] if m else None, length=float(j['format'].get('duration', 0)), w=h if turn in (90, 270) else w, h=w if turn in (90, 270) else h, hdr={'arib-std-b67': 'hlg', 'smpte2084': 'pq'}.get(v.get('color_transfer')))

NAME = re.compile(r'(?<!\d)(20\d\d)[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?:[-_ .T]*([01]\d|2[0-3])[-_.]?([0-5]\d)[-_.]?([0-5]\d))?')
def name_date(path):
    m = NAME.search(path.stem)
    try: return datetime(*[int(x or 0) for x in m.groups()]) if m else None
    except ValueError: return None

def read(path, thumb):
    video = path.suffix.lower() in VIDEO; d = dict(path=str(path), video=video)
    if video:
        p = probe(path); when, camera = p.pop('when'), True; d.update(p)
        r = run('ffmpeg', '-v', 'error', '-y', '-ss', d['length'] * .35, '-i', path, '-frames:v', '1', '-vf', 'scale=900:900:force_original_aspect_ratio=decrease', thumb)
        if not thumb.exists(): raise ValueError(r.stderr.decode()[-120:] or 'no frame')
        im = Image.open(thumb).convert('RGB')
    else:
        when, d['gps'], camera = exif_of(path); im = open_photo(path).convert('RGB'); d['w'], d['h'] = im.size
        im.thumbnail((900, 900)); im.save(thumb, quality=86)
    if when and not 2000 <= when.year <= datetime.now().year + 1: when = None
    named = name_date(path); d['sure'] = bool(when or named)
    d['when'] = (when or named or datetime.fromtimestamp(path.stat().st_mtime)).isoformat(timespec='seconds')
    g = np.asarray(im.convert('L').resize((256, 256)), float)
    d['sharp'] = round(float(np.var(g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])), 1)
    s = np.asarray(im.convert('L').resize((9, 8)), int); d['look'] = ''.join('1' if x else '0' for x in (s[:, 1:] > s[:, :-1]).ravel())
    flags = []
    if re.search(r'screen[ _-]?(shot|rec)', path.name, re.I) or (path.suffix.lower() == '.png' and not camera and max(im.size) / min(im.size) > 1.7): flags.append('screenshot')
    if d['sharp'] < 60 and not video: flags.append('blurry')
    d['flags'] = flags; return d

def vision(*args):
    """Apple's on-device picture reader, compiled once. Returns {} on other systems."""
    if sys.platform != 'darwin' or not shutil.which('swiftc'): return {}
    exe, code = CACHE / 'vision', HERE / 'vision.swift'
    if not exe.exists() or exe.stat().st_mtime < code.stat().st_mtime:
        CACHE.mkdir(parents=True, exist_ok=True); r = run('swiftc', '-O', code, '-o', exe)
        if r.returncode: print('note: the Mac picture reader did not build, going on without it'); return {}
    files, head, out = list(args[-1]), args[:-1], {}
    def part(p): return [json.loads(l) for l in run(exe, *head, *p).stdout.decode().splitlines() if l.startswith('{')]
    with ThreadPoolExecutor(2) as ex:
        for rows in ex.map(part, [files[i:i + 40] for i in range(0, len(files), 40)]): out.update({r['id']: r for r in rows})
    return out

def font(size): return ImageFont.truetype(str(HERE.parent / 'assets/InterTight.ttf'), size)

def sheets(items, out):
    out.mkdir(exist_ok=True); f, made = font(17), []
    by = defaultdict(list)
    for i in items: by[i['when'][:7]].append(i)
    for month, group in sorted(by.items()):
        for n in range(0, len(group), 40):
            part = group[n:n + 40]; W = Image.new('RGB', (8 * 240, -(-len(part) // 8) * 262), '#161618'); d = ImageDraw.Draw(W)
            for k, i in enumerate(part):
                x, y = k % 8 * 240, k // 8 * 262; t = Image.open(out.parent / 'thumbs' / f"{i['id']}.jpg"); t.thumbnail((232, 206)); W.paste(t, (x + (240 - t.width) // 2, y + 26 + (206 - t.height) // 2))
                d.text((x + 6, y + 3), i['id'] + (f"  {i['length']:.0f}s" if i['video'] else ''), fill='#ffd24a', font=f)
                d.text((x + 6, y + 236), i['when'][8:16].replace('T', '  ') + ('' if i['sure'] else '  date?') + ''.join('  ' + q for q in i['flags']), fill='#ff8a7a' if i['flags'] else '#c9c9cf', font=font(15))
            p = out / f"{month}-{n // 40 + 1}.jpg"; W.save(p, quality=84); made.append(p)
    return made

def main():
    a = argparse.ArgumentParser(description=__doc__); a.add_argument('project'); a.add_argument('folders', nargs='+'); a.add_argument('--year', type=int, required=True); a = a.parse_args()
    P = Path(a.project).expanduser().resolve(); (P / 'thumbs').mkdir(parents=True, exist_ok=True); roots = [Path(f).expanduser().resolve() for f in a.folders]
    for r in roots:
        if not r.is_dir(): sys.exit(f'Folder not found: {r}')
        if P == r or P in r.parents: sys.exit(f'The project folder must not contain the photo folder: {P}')
    files = sorted({f for r in roots for f in r.rglob('*') if f.suffix.lower() in PHOTO | VIDEO and not any(p.startswith('.') for p in f.relative_to(r).parts) and P not in f.parents})
    stems = {(f.parent, f.stem) for f in files if f.suffix.lower() in PHOTO}
    old = {i['path']: i for i in json.loads((P / 'library.json').read_text())['items']} if (P / 'library.json').exists() else {}
    num = Counter(); [num.__setitem__(i['id'][:3], max(num[i['id'][:3]], int(i['id'][4:]))) for i in old.values()]
    todo, items, bad = [], [], []
    for f in files:                                          # a photo keeps its number for good, so plans stay valid when more photos are added
        if str(f) in old: items.append(old[str(f)]); continue
        k = 'vid' if f.suffix.lower() in VIDEO else 'img'; num[k] += 1; todo.append((f, f'{k}_{num[k]:04d}'))
    def one(t):
        try: return dict(id=t[1], **read(t[0], P / 'thumbs' / f'{t[1]}.jpg'))
        except Exception as e: bad.append(f'{t[0].name}: {str(e)[:90]}')
    with ThreadPoolExecutor(min(8, os.cpu_count() or 4)) as ex:
        for n, r in enumerate(ex.map(one, todo), 1):
            if r and not (r['video'] and r['length'] < 4 and (Path(r['path']).parent, Path(r['path']).stem) in stems): items.append(r)  # skip the video half of a Live Photo
            if n % 200 == 0: print(f'  read {n} of {len(todo)}', flush=True)
    fresh = [i for i in items if 'faces' not in i]; seen = vision('scan', [P / 'thumbs' / f"{i['id']}.jpg" for i in fresh])
    for i in fresh:
        v = seen.get(i['id'], {}); i['faces'] = len(v.get('faces', []))
        if v.get('faces'):
            b = max(v['faces'], key=lambda q: q[2] * q[3]); near = [q for q in v['faces'] if q[2] * q[3] > b[2] * b[3] * .3]
            i['focus'] = [round(sum(q[0] + q[2] / 2 for q in near) / len(near), 3), round(sum(q[1] + q[3] / 2 for q in near) / len(near), 3)]
        elif v.get('subject'): i['focus'] = v['subject']
        if v.get('text', 0) > 120: i['flags'].append('text')
        if v.get('codes'): i['flags'].append('code')
    items.sort(key=lambda i: i['when']); year = [i for i in items if i['when'][:4] == str(a.year)]
    for n, i in enumerate(year):                             # same moment taken twice: flag the softer one
        for j in year[max(0, n - 6):n]:
            if 'copy' not in j['flags'] + i['flags'] and i['video'] == j['video'] and sum(x != y for x, y in zip(i['look'], j['look'])) <= 6 and (datetime.fromisoformat(i['when']) - datetime.fromisoformat(j['when'])).total_seconds() < 120:
                min(i, j, key=lambda q: q['sharp'])['flags'].append('copy')
    (P / 'library.json').write_text(json.dumps(dict(year=a.year, items=items), indent=0, ensure_ascii=False)); made = sheets(year, P / 'sheets')
    print(f'{len(files)} files found, {len(year)} from {a.year}: ' + ', '.join(f"{MONTHS[int(m) - 1]} {c}" for m, c in sorted(Counter(i['when'][5:7] for i in year).items())))
    print(f"videos {sum(i['video'] for i in year)}, with GPS {sum(bool(i['gps']) for i in year)}, date uncertain {sum(not i['sure'] for i in year)}, flagged: {dict(Counter(f for i in year for f in i['flags'])) or 'none'}")
    if not seen and fresh: print('note: faces, text and codes were not checked on this system, so look for them on the sheets')
    if bad: print(f'could not read {len(bad)}:', *bad[:12], sep='\n  ')
    print('sheets to look at:', *made, sep='\n  ')

if __name__ == '__main__': main()

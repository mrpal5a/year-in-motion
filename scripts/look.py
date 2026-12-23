#!/usr/bin/env python3
"""Draw small pictures of the scenes and tile them, to check the reel before the full render.
usage: look.py PROJECT [FROM-TO in beats] [--every BEATS]      default: two moments of every scene"""
import argparse, json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).resolve().parent))
from prep import font

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('project'); a.add_argument('beats', nargs='?', default='0-100000'); a.add_argument('--every', type=float); a = a.parse_args()
P = Path(a.project).expanduser().resolve(); T = json.loads((P / 'timeline.json').read_text()); lo, hi = map(float, a.beats.split('-')); B = np.array(T['beats']); end = T['scenes'][-1]['s'] + T['scenes'][-1]['d']; hi = min(hi, end - .1)
if a.every: want = [(b, next(q['look'] for q in reversed(T['scenes']) if q['s'] <= b)) for b in np.arange(lo, hi, a.every)]
else: want = [(q['s'] + q['d'] * k, q['look']) for q in T['scenes'] for k in ((.2, .4, .6, .85) if q['look'] in ('opening', 'fly', 'yearmap', 'party', 'ending') else (.45, .9)) if lo <= q['s'] + q['d'] * k <= hi]
frames = [min(T['frames'] - 1, int(np.interp(b, np.arange(len(B)), B))) for b, _ in want]; D = P / 'look'; D.mkdir(exist_ok=True)
r = subprocess.run(['node', str(Path(__file__).with_name('render.mjs')), str(P), '--frames', ','.join(map(str, dict.fromkeys(frames))), '--out', str(D), '--scale', '.25']); f = font(17); per = 28
for n in range(0, len(want), per):
    part = list(zip(want, frames))[n:n + per]; W = Image.new('RGB', (min(len(part), 7) * 276, -(-len(part) // 7) * 508), '#444'); d = ImageDraw.Draw(W)
    for i, ((b, look), k) in enumerate(part):
        x, y = i % 7 * 276, i // 7 * 508; p = D / f'f{k + 1:05d}.png'
        if p.exists(): W.paste(Image.open(p).convert('RGB').resize((270, 480)), (x + 3, y + 25))
        d.text((x + 6, y + 3), f'beat {b:.1f}  {look}', fill='#fff', font=f)
    o = D / f'sheet-{n // per + 1}.jpg'; W.save(o, quality=86); print(o)
sys.exit(r.returncode)

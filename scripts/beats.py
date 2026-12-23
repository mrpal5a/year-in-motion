#!/usr/bin/env python3
"""Find the beat of a song, so every cut can land on it.
usage: beats.py PROJECT SONG [--start SECONDS] [--bpm N]      without --start it suggests good starting points
       beats.py PROJECT --silent [--bpm 110]                  no song: an even beat"""
import argparse, json, subprocess, sys
from pathlib import Path
import numpy as np

SR, HOP = 22050, 128
def clock(s): return f'{int(s // 60)}:{s % 60:04.1f}'

def grid(on, fps, bpm=None):
    """steady tempo that fits best, then a slow correction so live or drifting songs stay in sync"""
    t = np.arange(len(on)) / fps; o = on - on.mean(); n = 1 << 21; X = np.abs(np.fft.rfft(o, n)); hz = fps / n
    lo, hi = (bpm * .985, bpm * 1.015) if bpm else (75, 150); b = np.arange(lo, hi, .01); at = lambda k: X[np.minimum((b / 60 * k / hz).round().astype(int), len(X) - 1)]
    s = at(1) + at(2) + .5 * at(4)
    if not bpm: s = s * np.exp(-.5 * (np.log2(b / 112) / .7) ** 2)
    best = []
    for i in np.argsort(-s):
        if all(abs(b[i] / q - 1) > .03 for q in best): best.append(float(b[i]))
        if len(best) == 3: break
    f = best[0] / 60; w = o * np.exp(-2j * np.pi * f * t); L = int(12 * fps); mid, ph, ok = [], [], []
    for a in range(0, max(1, len(o) - L), int(4 * fps)):
        z = w[a:a + L].sum(); mid.append((a + L / 2) / fps); ph.append(np.angle(z)); ok.append(abs(z))
    ph, mid, keep = np.unwrap(ph), np.array(mid), np.array(ok) > .35 * np.median(ok); mid, ph = mid[keep], ph[keep]
    if len(ph) >= 5: ph = np.array([np.median(ph[max(0, i - 2):i + 3]) for i in range(len(ph))])
    k = np.arange(int(len(on) / fps * f) + 2); steady = np.ptp(ph) / 2 / np.pi / f < .03
    return best, (k - (np.median(ph) if steady else np.interp(k / f, mid, ph)) / 2 / np.pi) / f, bool(steady)

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('project'); a.add_argument('song', nargs='?'); a.add_argument('--start', type=float); a.add_argument('--bpm', type=float); a.add_argument('--silent', action='store_true'); a = a.parse_args()
    P = Path(a.project).expanduser(); P.mkdir(parents=True, exist_ok=True)
    if a.silent or not a.song:
        bpm = a.bpm or 110; (P / 'beats.json').write_text(json.dumps(dict(bpm=bpm, start=0, song=None, length=600, beats=[round(i * 60 / bpm, 4) for i in range(int(10 * bpm))])))
        return print(f'silent reel with an even {bpm:g} BPM beat')
    song = Path(a.song).expanduser()
    if not song.exists(): sys.exit(f'Song not found: {song}')
    wav = P / 'song.wav'                                     # one decoded copy for everything, so nothing can shift
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(song), '-vn', '-ar', '44100', '-ac', '2', str(wav)], capture_output=True)
    if r.returncode: sys.exit('ffmpeg could not read this song: ' + r.stderr.decode()[-200:])
    import librosa
    y, _ = librosa.load(wav, sr=SR); on = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP, n_fft=1024); fps = SR / HOP; total = len(y) / SR
    if total < 20: sys.exit(f'This song is only {total:.0f} s long')
    best, beats, steady = grid(on, fps, a.bpm); beats = beats[(beats >= 0) & (beats < total)]; bpm = 60 / float(np.median(np.diff(beats)))
    low = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP, n_fft=2048, fmax=160, n_mels=12); bass = lambda ts: np.array([low[max(0, int(t * fps) - 4):int(t * fps) + 9].max(initial=0) for t in ts]); half = beats[:-1] + np.diff(beats) / 2
    if bass(half).mean() > 1.25 * bass(beats).mean(): beats = half    # the grid sat on the off-beat (hi-hats): the drum is on the other half
    hit = bass(beats); bar = int(np.argmax([hit[k::4].mean() for k in range(4)]))
    rms = librosa.feature.rms(y=y, hop_length=512)[0]; loud = np.array([rms[int(beats[i] * SR / 512):int(beats[i + 4] * SR / 512) + 1].mean() for i in range(bar, len(beats) - 4, 4)])
    print(f'{song.name}: {clock(total)} long, {bpm:.2f} BPM' + ('' if steady else ' (the tempo drifts, so it is followed beat by beat)') + '; other readings: ' + ', '.join(f'{b:.1f}' for b in best[1:]))
    if a.start is None:                                      # the title lands on beat 8, so start two bars before the music lifts
        lift = sorted(((1.4 * loud[i:i + 8].mean() - loud[i - 2:i].mean(), i) for i in range(2, len(loud) - 8)), reverse=True); picks = []
        for _, i in lift:
            if all(abs(i - j) > 8 for j in picks): picks.append(i)
            if len(picks) == 3: break
        picks = picks or [2]; print('good starts (the music lifts 8 beats later, where the title lands):')
        for i in picks: t = beats[bar + 4 * (i - 2)]; print(f'  --start {t:.2f}   ({clock(t)}, {total - t:.0f} s of song left)')
        a.start = float(beats[bar + 4 * (picks[0] - 2)])
    bars = np.arange(bar, len(beats), 4); first = int(bars[np.argmin(np.abs(beats[bars] - a.start))]); start = float(beats[first])
    (P / 'beats.json').write_text(json.dumps(dict(bpm=round(bpm, 4), start=round(start, 4), song='song.wav', length=round(total - start, 2), beats=[round(float(t - start), 4) for t in beats[first:]])))
    s = int(start * SR); part = y[s:s + 20 * SR].copy() * .7; tick = np.sin(2 * np.pi * 1500 * np.arange(900) / SR) * np.exp(-np.arange(900) / 180)
    for i, t in enumerate(beats[first:] - start):
        k = int(t * SR)
        if k + 900 < len(part): part[k:k + 900] += tick * (.9 if i % 4 == 0 else .45)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', str(P / 'beat-check.m4a')], input=np.clip(part, -1, 1).astype('f4').tobytes())
    print(f'using start {start:.2f} s ({clock(start)}). Listen to {P / "beat-check.m4a"}: the ticks must sit on the beat. If they do not, run again with --bpm (try the other readings).')

if __name__ == '__main__': main()

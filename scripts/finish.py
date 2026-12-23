#!/usr/bin/env python3
"""Join the frames and the song into a video, then check the result. Never overwrites an earlier video.
usage: finish.py PROJECT [--beats 0-36]      --beats makes a short sample"""
import argparse, json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image

FPS = 30
def ff(*a, **k): return subprocess.run(['ffmpeg', '-hide_banner', *[str(x) for x in a]], capture_output=True, **k)
def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('project'); a.add_argument('--beats'); a = a.parse_args(); P = Path(a.project).expanduser().resolve()
    T, S = json.loads((P / 'timeline.json').read_text()), json.loads((P / 'beats.json').read_text()); B = np.array(T['beats']); have = json.loads((P / 'frames/keys.json').read_text()) if (P / 'frames/keys.json').exists() else {}
    lo, hi = [int(round(float(np.interp(float(b), np.arange(len(B)), B)))) for b in a.beats.split('-')] if a.beats else (0, T['frames']); hi = min(hi, T['frames']); n = hi - lo; old = [i for i in range(lo, hi) if have.get(str(i)) != T['keys'][i] or not (P / f'frames/f{i + 1:05d}.png').exists()]
    if old: sys.exit(f'{len(old)} frames are missing or older than the plan. Run render.mjs first' + (f' (beats {a.beats})' if a.beats else '') + '.')
    name = (re.sub(r'[\s/\\:*?"<>|]+', '-', T['title']).strip('-. ') or 'reel') + ('-sample' if a.beats else ''); out = P / 'videos'; out.mkdir(exist_ok=True); v = 1
    while (O := out / f'{name}{"" if v == 1 else f"-v{v}"}.mp4').exists(): v += 1
    dur = n / FPS; silent = O.with_name(O.stem + '-no-music.mp4')
    r = ff('-v', 'error', '-y', '-framerate', FPS, '-start_number', lo + 1, '-i', P / 'frames/f%05d.png', '-frames:v', n, '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', 17, '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-movflags', '+faststart', silent)
    if r.returncode: sys.exit('could not join the frames: ' + r.stderr.decode()[-300:])
    if S['song']:
        cut = f"atrim=start={S['start'] + lo / FPS:.4f}:duration={dur:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st={max(0, dur - 1.2):.3f}:d=1.2"; m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', ff('-i', P / S['song'], '-af', cut + ',loudnorm=I=-14:TP=-1:LRA=11:print_format=json', '-f', 'null', '-').stderr.decode())
        if not m: sys.exit('could not read the song, is song.wav complete? Run beats.py again')
        j = json.loads(m[0])
        level = f"loudnorm=I=-14:TP=-1:LRA=11:linear=true:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}"
        r = ff('-v', 'error', '-y', '-i', silent, '-i', P / S['song'], '-filter_complex', f'[1:a]{cut},{level},aresample=48000,apad,atrim=0:{dur:.4f}[a]', '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', O)
        if r.returncode: sys.exit('could not add the song: ' + r.stderr.decode()[-300:])
    else: silent.replace(O); silent = None
    bad = []
    def pictures():
        """decode the finished file once: count frames, find empty ones, make the stills sheet"""
        w, h = 180, 320; p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', str(O), '-vf', f'scale={w}:{h}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE); e, tiles = [], []; every = max(1, n // 84)
        while len(q := p.stdout.read(w * h * 3)) == w * h * 3:
            g = np.frombuffer(q, 'u1').reshape(h, w, 3); e.append(float((np.abs(np.diff(g.astype('i2'), axis=0)).sum(2) > 14).mean()))
            if (len(e) - 1) % every == 0 and len(tiles) < 84: tiles.append(Image.fromarray(g))
        err = p.stderr.read().decode().strip(); p.wait(); s = Image.new('RGB', (min(14, len(tiles)) * 140, -(-len(tiles) // 14) * 246), '#444')
        for i, t in enumerate(tiles): s.paste(t.resize((136, 242)), (i % 14 * 140 + 2, i // 14 * 246 + 2))
        s.save(O.with_name(O.stem + '-stills.jpg'), quality=86); thin = [i for i in range(2, len(e) - 2) if e[i] < .45 * min(max(e[i - 2:i]), max(e[i + 1:i + 3])) and min(max(e[i - 2:i]), max(e[i + 1:i + 3])) > .02]
        if len(e) != n: bad.append(f'the video has {len(e)} frames, expected {n}')
        if err: bad.append('the video does not play cleanly: ' + err[:200])
        if e and e[0] < .01: bad.append('the first frame is almost empty, so the video looks blank before it plays')
        return f'{len(e)} of {n} frames play' + (f"; look at these, they may be empty: " + ', '.join(f'frame {i + lo} (beat {np.interp(i + lo, B, np.arange(len(B))):.1f})' for i in thin[:8]) if thin else ', none empty')
    def sound():
        if not S['song']: return 'no music'
        raw = ff('-v', 'error', '-i', O, '-ar', 22050, '-ac', 1, '-f', 'f32le', '-').stdout; y = np.frombuffer(raw, 'f4'); import librosa
        on = librosa.onset.onset_strength(y=y, sr=22050, hop_length=128, n_fft=1024); fps = 22050 / 128; b = (B - lo)[(B >= lo + 30) & (B < hi - 45)] / FPS; k = np.arange(-40, 41); near = np.array([on[np.clip((t * fps + k).round().astype(int), 0, len(on) - 1)] for t in b]).mean(0); off = float(k[near.argmax()] / fps * 1000)
        low = librosa.onset.onset_strength(y=y, sr=22050, hop_length=128, n_fft=2048, fmax=160, n_mels=12); bass = lambda ts: np.mean([low[max(0, int(t * fps) - 4):int(t * fps) + 9].max(initial=0) for t in ts])
        if len(b) > 4 and bass(b[:-1] + np.diff(b) / 2) > 1.25 * bass(b): bad.append('the cuts land between the beats, on the off-beat: run beats.py again')
        if abs(off) > 45: bad.append(f'the beat is {off:+.0f} ms away from the cuts')
        if abs(len(y) / 22050 - dur) > .08: bad.append(f'the sound is {len(y) / 22050:.2f} s, the picture {dur:.2f} s')
        l = re.findall(r'I:\s+(-?[\d.]+) LUFS', ff('-i', O, '-af', 'ebur128', '-f', 'null', '-').stderr.decode()); return f'music {off:+.0f} ms from the cuts (a frame is 33 ms), loudness {l[-1]} LUFS'
    with ThreadPoolExecutor(2) as ex: p, s = ex.submit(pictures), ex.submit(sound); print(p.result()); print(s.result())
    print(f'{O}   {dur:.1f} s, 1080x1920, {O.stat().st_size / 1e6:.0f} MB' + (f'\n{silent.name} is the same video without music' if silent else ''))
    if bad: print('PROBLEMS:', *bad, sep='\n  '); sys.exit(1)

if __name__ == '__main__': main()

#!/usr/bin/env python3
"""Is this computer ready? Prints what is missing and how to get it."""
import importlib.util, os, re, shutil, subprocess, sys
from pathlib import Path
mac, win = sys.platform == 'darwin', os.name == 'nt'; missing, notes = [], []
def out(*a):
    try: r = subprocess.run(a, capture_output=True, text=True, timeout=30); return r.stdout + r.stderr
    except Exception: return ''
pip = [p for p, m in (('numpy', 'numpy'), ('pillow', 'PIL'), ('scipy', 'scipy'), ('librosa', 'librosa')) if not importlib.util.find_spec(m)]
if sys.version_info < (3, 9): missing.append('Python 3.9 or newer')
if pip: v = Path.home() / '.year-in-motion-venv'; missing.append(f'Python libraries {", ".join(pip)}:  python3 -m venv {v} && {v}/{"Scripts" if win else "bin"}/pip install numpy pillow scipy librosa pillow-heif     (then use that python for every script)')
if not (shutil.which('ffmpeg') and shutil.which('ffprobe')): missing.append('ffmpeg:  ' + ('brew install ffmpeg' if mac else 'winget install ffmpeg' if win else 'sudo apt install ffmpeg'))
elif 'libx264' not in out('ffmpeg', '-hide_banner', '-encoders'): missing.append('an ffmpeg with libx264')
m = re.match(r'v(\d+)', out('node', '--version'))
if not m or int(m[1]) < 18: missing.append('Node.js 18 or newer:  ' + ('brew install node' if mac else 'https://nodejs.org'))
src = Path(__file__).with_name('render.mjs').read_text(); paths = [p.replace('\\\\', '\\') for p in re.findall(r"'((?:/Applications|C:)[^']+)'", src)]
if not (os.environ.get('CHROME') or any(os.path.exists(p) for p in paths) or any(shutil.which(c) for c in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge'))): missing.append('Google Chrome:  https://www.google.com/chrome')
free = shutil.disk_usage(Path.home()).free / 1e9
if free < 15: missing.append(f'disk space: {free:.0f} GB free, about 15 GB is needed while drawing')
if not importlib.util.find_spec('pillow_heif') and not mac: notes.append('pillow-heif is not installed, iPhone photos (HEIC) may not open:  pip install pillow-heif')
if not (mac and shutil.which('swiftc')) and not importlib.util.find_spec('rembg'): notes.append('no cut-out tool, people will not step in front of the text:  ' + ('xcode-select --install' if mac else 'pip install rembg onnxruntime'))
print(*[f'MISSING  {x}' for x in missing], *[f'optional {x}' for x in notes], 'READY' if not missing else 'NOT READY', sep='\n'); sys.exit(bool(missing))

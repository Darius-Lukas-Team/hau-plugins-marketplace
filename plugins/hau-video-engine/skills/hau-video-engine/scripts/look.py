"""Lets Claude see footage it can't watch: a sheet of stills with their times for each file, and a score for every
second (sharp, steady, well lit) with the best moments for a recap or montage.
Writes look/<file>.png (the sheet) and look/moments.json. Works on any number of files, with or without speech.
Usage: python look.py --work <folder> <video> [<video> …] [--tiles 24]"""
import argparse, json
from pathlib import Path
import numpy as np
from common import probe, run, ffmpeg, save, clock, FFMPEG, FONT

a = argparse.ArgumentParser()
a.add_argument('--work', required=True); a.add_argument('videos', nargs='+'); a.add_argument('--tiles', type=int, default=24)
args = a.parse_args()
out = Path(args.work) / 'look'; out.mkdir(parents=True, exist_ok=True)
SW, SH = 160, 90  # small grey frames are enough to score sharpness, movement and light


def scores(path, dur):
    raw = run([FFMPEG, '-v', 'error', '-i', path, '-vf', f'fps=2,scale={SW}:{SH},format=gray', '-f', 'rawvideo', '-'],
              f'Looking at {Path(path).name}', binary=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, SH, SW).astype(np.float32)
    lap = f[:, 1:-1, 1:-1] * 4 - f[:, :-2, 1:-1] - f[:, 2:, 1:-1] - f[:, 1:-1, :-2] - f[:, 1:-1, 2:]
    sharp = lap.var(axis=(1, 2))
    move = np.r_[0, np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))]
    light = f.mean(axis=(1, 2))
    per = []
    for t in range(int(dur)):  # two frames a second, reported per second
        sl = slice(t * 2, t * 2 + 2)
        if not len(sharp[sl]): break
        per.append({'t': t, 'sharp': round(float(sharp[sl].mean()), 1), 'move': round(float(move[sl].mean()), 1),
                    'light': round(float(light[sl].mean()))})
    if not per: return per, []
    s = np.array([p['sharp'] for p in per]); m = np.array([p['move'] for p in per]); l = np.array([p['light'] for p in per])
    good = (s / (np.median(s) + 1e-6)).clip(0, 2) - np.abs(m - 4).clip(0, 20) / 10 - (l < 40) * 1.5 - (l > 235) * 1.0
    best, used = [], np.zeros(len(per), bool)
    win = min(3, len(per))
    for i in np.argsort(-np.convolve(good, np.ones(win) / win, 'valid')):
        if used[i:i + win].any(): continue
        if l[i:i + win].mean() < 40: continue  # too dark to use
        used[max(0, i - 1):i + win + 1] = True
        best.append({'s': int(i), 'e': int(i + win), 'score': round(float(good[i:i + win].mean()), 2)})
        if len(best) == 6: break
    return per, sorted(best, key=lambda b: -b['score'])


result = []
for v in args.videos:
    info = probe(v); dur = info['duration']; name = Path(v).stem
    if any(r['sheet'].endswith(f'/{name}.png') for r in result): name = f'{Path(v).parent.name} {name}'  # two IMG_0001s from different days
    if dur < 0.5: print(f'WARN {Path(v).name} is too short to use.'); continue
    n = max(1, min(args.tiles, int(dur)))
    step = dur / n
    cols = 6 if n > 12 else 4 if n > 4 else n
    label = f"drawtext=fontfile='{FONT}':text='%{{eif\\:t/60\\:d}}\\:%{{eif\\:mod(t\\,60)\\:d\\:2}}':x=6:y=h-th-6:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=4"
    ffmpeg(['-i', v, '-vf', f"fps=1/{step:.3f},scale=320:-2,{label},tile={cols}x{-(-n // cols)}:padding=4",
            '-frames:v', '1', out / f'{name}.png'], f'Making the stills of {Path(v).name}')
    per, best = scores(v, dur)
    shaky = sum(p['move'] > 25 for p in per); dark = sum(p['light'] < 40 for p in per)
    result.append({'file': str(Path(v).resolve()), 'duration': round(dur, 2), 'size': f'{info["width"]}x{info["height"]}',
                   'sound': info['audio'], 'sheet': str(out / f'{name}.png'), 'best': best, 'seconds': per})
    note = ', '.join(x for x in [f'{shaky}s shaky' if shaky else '', f'{dark}s dark' if dark else ''] if x) or 'steady and well lit'
    tops = ', '.join(f"{clock(b['s'])}–{clock(b['e'])}" for b in best[:4]) or 'none'
    print(f'OK look: {Path(v).name}, {clock(dur)}, {info["width"]}x{info["height"]}, {note}. Best moments: {tops}. Stills: {out / (name + ".png")}')
save(out / 'moments.json', result)

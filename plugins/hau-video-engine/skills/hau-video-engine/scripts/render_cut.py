"""Renders cut.mp4 from the source video and cuts.json, never touching the source. Every cut snaps to the
nearest word edge, with a 10 ms fade so joins don't click. Also writes transcript_cut.json with the new times.
With --clean-sound, hum and steady background noise are turned down and the voice evened out (for bad audio).
Usage: python render_cut.py --work <folder> [--clean-sound]"""
import argparse
from pathlib import Path
import numpy as np
from common import load, save, probe, ffmpeg, run, clock, stop, tree, FFMPEG, CLEAN_SOUND, keep_awake
keep_awake()

a = argparse.ArgumentParser(); a.add_argument('--work', required=True); a.add_argument('--clean-sound', action='store_true')
args = a.parse_args(); work = Path(args.work)
t = load(work / 'transcript.json'); src = t['source']; words = t['words']
duration = probe(src)['duration']

def snap(x):
    """A cut edge inside a word moves to that word's nearest edge."""
    for w in words:
        if w['s'] < x < w['e']:
            return w['s'] if x - w['s'] < w['e'] - x else w['e']
    return x

cuts = sorted((snap(c['s']), snap(c['e'])) for c in load(work / 'cuts.json')['removed'])
merged = []
for s, e in cuts:
    if e <= s: continue
    if merged and s <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], e)
    else: merged.append([s, e])
fps = probe(src)['fps']
grid = lambda x: round(x * fps) / fps  # cut on frame edges, so picture and sound stay the same length
keep, pos = [], 0.0
for s, e in merged:
    if s - pos > 0.05: keep.append((grid(pos), grid(s)))
    pos = max(pos, e)
if duration - pos > 0.05: keep.append((grid(pos), duration))

# Picture: one select filter (hundreds of trims in a row are many times slower).
if not keep: stop('Every part of the video would be cut. Check the cut list.')
# Half a frame either side, so rounding never drops a part's first frame (that made the picture run ahead of the sound).
pick = tree([f'between(t,{s - 0.5 / fps:.5f},{e - 0.5 / fps:.5f})' for s, e in keep])
(work / 'cut_graph.txt').write_text(f"[0:v]fps={fps},select='{pick}',setpts=N/FRAME_RATE/TB[v]")

# Sound: decoded once and cut here, with a 10 ms fade at each join so it doesn't click.
RATE = 48000
clean = ['-af', CLEAN_SOUND] if args.clean_sound else []
pcm = np.frombuffer(run([FFMPEG, '-v', 'error', '-i', src, '-vn', *clean, '-ac', '2', '-ar', str(RATE), '-f', 's16le', '-'],
                        'Reading the sound', binary=True).stdout, dtype=np.int16).reshape(-1, 2)
fade = np.linspace(0, 1, RATE // 100, dtype=np.float32)[:, None]
parts = []
for s, e in keep:
    part = pcm[round(s * RATE):round(e * RATE)].astype(np.float32)
    n = min(len(fade), len(part) // 4)
    part[:n] *= fade[:n]; part[len(part) - n:] *= fade[:n][::-1]
    parts.append(part)
np.concatenate(parts).astype(np.int16).tofile(work / 'cut_sound.raw')
ffmpeg(['-i', src, '-f', 's16le', '-ac', '2', '-ar', str(RATE), '-i', work / 'cut_sound.raw',
        '-/filter_complex', work / 'cut_graph.txt', '-map', '[v]', '-map', '1:a',
        '-c:v', 'libx264', '-crf', '17', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '320k',
        '-movflags', '+faststart', '-shortest', work / 'cut.mp4'], 'Cutting the video')
(work / 'cut_sound.raw').unlink()

before = [sum(b - a for a, b in keep[:i]) for i in range(len(keep))]  # time kept ahead of each part
new_words = []
for w in words:  # a word survives if it sits inside a kept part; its new time shifts by what was cut before it
    for (s, e), b in zip(keep, before):
        if s - 0.6 / fps <= w['s'] and w['e'] <= e + 0.6 / fps:
            new_words.append({**w, 's': round(max(w['s'], s) - s + b, 3), 'e': round(min(w['e'], e) - s + b, 3)}); break
new_len = probe(work / 'cut.mp4')['duration']
save(work / 'transcript_cut.json', {'source': str(work / 'cut.mp4'), 'language': t['language'], 'duration': new_len, 'words': new_words})
print(f'OK cut: {clock(duration)} -> {clock(new_len)}, {len(keep)} parts kept. {work / "cut.mp4"}')

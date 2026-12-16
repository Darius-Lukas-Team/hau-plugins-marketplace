"""Quality check of a finished video: sound and picture in sync, loudness for the platforms, peaks, clicks and pops,
black frames, long silences. Writes <video>.qc.md. Every line is PASS or FLAG with what was measured.
Usage: python qc.py <video> [--platforms "YouTube, Instagram"] [--loudness -14] [--music-led] [--expect-length 12:30]
--music-led: the music carries the video (a recap, an ad without speech), so drum hits aren't taken for clicks."""
import argparse, re, subprocess
import numpy as np
from pathlib import Path
from common import probe, ffmpeg, clock, loudness_for, stop, FFMPEG

a = argparse.ArgumentParser()
a.add_argument('video'); a.add_argument('--platforms'); a.add_argument('--loudness', type=float, help='overrides the platforms')
a.add_argument('--music-led', action='store_true'); a.add_argument('--expect-length')
args = a.parse_args()
v = Path(args.video); info = probe(v)
target = args.loudness if args.loudness is not None else loudness_for(args.platforms)


def pops(R=48000, edge=0.5):
    """Clicks and pops: where FFmpeg's declicker would change the sound by more than -26 dB, and by more than the sound
    around it (under loud music, 5 times more). Streams, so an hour is fine."""
    p = subprocess.Popen([FFMPEG, '-nostdin', '-v', 'error', '-i', str(v), '-filter_complex',
                          f'[0:a]aresample={R},aformat=channel_layouts=stereo,adelay={edge}s:all=1,apad=pad_dur={edge},'
                          'asplit[a][b];[b]adeclick=t=5[c];[a][c]amerge=inputs=2', '-f', 'f32le', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    found, n = [], 0
    while chunk := p.stdout.read(R * 10 * 16):  # 10 seconds of 4 channels: the sound and its declicked copy
        x = np.frombuffer(chunk[:len(chunk) // 16 * 16], np.float32).reshape(-1, 4)
        r = np.abs(x[:, :2] - x[:, 2:]).max(1)
        for i in np.flatnonzero(r > 0.05):
            t = (n + i) / R - edge
            if found and t - found[-1] <= 0.25: continue
            near = x[max(0, i - 1200):i + 1200, :2]
            if r[i] >= (5 if args.music_led else 1) * np.sqrt((near ** 2).mean()): found.append(t)  # louder than the sound around it: loud speech has sharp edges too
        n += len(x)
    if p.wait(): stop('Listening for clicks failed.\n' + p.stderr.read().decode(errors='replace')[-400:])
    return found
checks = []
add = lambda ok, what, measured: checks.append(('PASS' if ok else 'FLAG', what, measured))

add(info['audio'], 'Has sound', 'yes' if info['audio'] else 'no sound track')
if info['audio']:
    gap = abs(info['video_duration'] - info['audio_duration'])
    add(gap < 0.15, 'Sound and picture the same length', f'{gap:.2f}s apart')
    err = ffmpeg(['-nostats', '-i', v, '-af', 'ebur128=peak=true', '-f', 'null', '-'], 'Measuring the sound').stderr
    summary = err[err.rindex('Summary:'):]
    i = float(re.search(r'I:\s+(-?[\d.]+|-inf) LUFS', summary)[1]); peak = float(re.search(r'Peak:\s+(-?[\d.]+|-inf) dBFS', summary)[1])
    add(abs(i - target) <= 1.5 or i < -60, f'Loudness about {target:g} LUFS{" for " + args.platforms if args.platforms else ""}',
        f'{i:g} LUFS' if i >= -60 else 'silent (no voice or music)')
    add(peak <= -0.5, 'No clipping (peaks under -0.5 dB)', f'{peak:g} dB')
    clicks = pops()
    add(not clicks, 'No clicks or pops', ', '.join(clock(t) for t in clicks[:10]) + (f' and {len(clicks) - 10} more' if len(clicks) > 10 else '') or 'none')
    err = ffmpeg(['-nostats', '-i', v, '-af', 'silencedetect=n=-45dB:d=3', '-f', 'null', '-'], 'Looking for silence').stderr
    # a quiet end card or outro isn't a gap: only silences that end before the video does count
    quiet = [st for st, en in re.findall(r'silence_start: ([\d.]+)(?:.|\n)*?silence_end: ([\d.]+)', err) if float(en) < info['duration'] - 0.2]
    add(not quiet, 'No silence longer than 3 seconds', ', '.join(clock(float(s)) for s in quiet) or 'none')
err = ffmpeg(['-nostats', '-i', v, '-vf', 'blackdetect=d=0.5:pix_th=0.08', '-an', '-f', 'null', '-'], 'Looking for black frames').stderr
black = re.findall(r'black_start:([\d.]+)', err)
add(not black, 'No black frames (0.5 s or more)', ', '.join(clock(float(s)) for s in black) or 'none')
if args.expect_length:
    want = sum(float(p) * 60 ** k for k, p in enumerate(reversed(args.expect_length.split(':'))))
    add(abs(info['duration'] - want) <= max(5, want * 0.05), f'Length about {args.expect_length}', clock(info['duration']))
lines = [f'# Quality check: {v.name}', '', f'{info["width"]}x{info["height"]}, {info["fps"]:g} fps, {clock(info["duration"])}', '',
         '| Result | Check | Measured |', '| --- | --- | --- |', *[f'| {r} | {w} | {m} |' for r, w, m in checks], '']
report = v.with_suffix('.qc.md'); report.write_text('\n'.join(lines))
flags = [c for c in checks if c[0] == 'FLAG']
print(f'OK qc: {len(checks) - len(flags)} passed, {len(flags)} flagged. Report: {report}')
for r, w, m in flags: print(f'FLAG {w}: {m}')

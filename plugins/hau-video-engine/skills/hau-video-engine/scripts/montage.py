"""Builds a video from chosen moments of one or more files (a holiday or event recap, an ad from b-roll, or parts
of one recording joined), in any format. With --music, every cut lands on a beat of the track.
Claude writes work/shots.json first, in the order they should play:
  {"shots": [{"file": "/path/a.mp4", "s": 12.0, "e": 17.5, "x": 0.5, "y": 0.5, "fit": false, "sound": false}, …]}
  s, e: the usable moment in seconds (the cut takes the best-timed part of it); x, y: what to keep when cropping
  (0 left/top, 1 right/bottom); fit: show the whole picture over a blurred copy; sound: keep this shot's own sound.
Writes cut.mp4, transcript_cut.json (no words), montage.json and cut_report.md (the shot list for approval 2).
Usage: python montage.py --work <folder> [--format 9:16] [--music track.mp3] [--length 60] [--beats-per-shot 2] [--plan]
                         [--shot-sound -6]"""
import argparse
from pathlib import Path
import numpy as np
from common import load, save, probe, run, ffmpeg, stop, clock, keep_awake, FFMPEG

SIZES = {'16:9': (1920, 1080), '9:16': (1080, 1920), '4:5': (1080, 1350), '1:1': (1080, 1080)}
FPS, RATE = 30, 48000
a = argparse.ArgumentParser()
a.add_argument('--work', required=True); a.add_argument('--format', choices=SIZES, default='16:9')
a.add_argument('--plan', action='store_true', help='only write the shot list (cut_report.md), render nothing')
a.add_argument('--music'); a.add_argument('--length', type=float, help='stop at about this many seconds')
a.add_argument('--beats-per-shot', type=int, default=2, help='1 or 2 is fast, 4 is calm')
a.add_argument('--shot-sound', type=float, default=-6, help='dB for shots with "sound": true')


def beats(path):
    """Beat times of a music track: spectral flux onsets, tempo from their autocorrelation, then the best-fitting grid
    nudged to the nearest onset."""
    sr, hop = 22050, 512
    pcm = np.frombuffer(run([FFMPEG, '-v', 'error', '-i', path, '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'],
                            'Reading the music', binary=True).stdout, np.float32)
    if len(pcm) < sr * 4: stop('The music track is shorter than 4 seconds.')
    frames = np.lib.stride_tricks.sliding_window_view(pcm, 2048)[::hop] * np.hanning(2048)
    mag = np.log1p(10 * np.abs(np.fft.rfft(frames, axis=1)))
    flux = np.maximum(np.diff(mag, axis=0), 0).sum(axis=1)
    flux = (flux - np.convolve(flux, np.ones(16) / 16, 'same')).clip(0)
    fr = sr / hop
    lags = np.arange(int(fr * 60 / 180), int(fr * 60 / 70) + 1)
    ac = np.array([np.dot(flux[:-l], flux[l:]) for l in lags])
    bpm = 60 * fr / lags
    ac *= np.exp(-0.5 * (np.log2(bpm / 120) / 0.9) ** 2)  # prefer tempos near 120 when two fit
    period = lags[ac.argmax()]
    phase = max(range(period), key=lambda p: flux[p::period].sum())
    grid = np.arange(phase, len(flux), period)
    w = max(1, period // 10)
    beat = [g - w + flux[max(0, g - w):g + w + 1].argmax() if g >= w else g for g in grid]
    return round(float(60 * fr / period), 1), [round(b / fr, 3) for b in beat], len(pcm) / sr


args = a.parse_args()
work = Path(args.work); work.mkdir(parents=True, exist_ok=True)
shots = load(work / 'shots.json')['shots']
if not shots: stop('shots.json has no shots.')
W, H = SIZES[args.format]
keep_awake()
tempo, grid, music_len = (None, [], 0)
if args.music:
    if not Path(args.music).exists(): stop(f'The music file {args.music} is missing.')
    tempo, grid, music_len = beats(args.music)
    if not args.length: args.length = music_len
    step = 60 / tempo * args.beats_per_shot
    if args.length and len(shots) * step < args.length:  # too few moments for the length: each shot gets more beats
        step *= -(-args.length // (len(shots) * step))
    cuts = [b for b in grid[::args.beats_per_shot]]
    cuts = [0.0] + [c for c in cuts if c > 0.5 * step]  # the video starts at 0 with the music

plan, t = [], 0.0
for i, sh in enumerate(shots):
    info = probe(sh['file']); avail = min(sh['e'], info['duration']) - sh['s']
    if avail < 0.4: stop(f'Shot {i + 1} ({Path(sh["file"]).name} {clock(sh["s"])}–{clock(sh["e"])}) is too short or outside the file.')
    if args.music:
        nxt = [c for c in cuts if c > t + 0.4 and c - t <= avail + 0.02]
        end = min(nxt, key=lambda c: abs(c - (t + min(avail, step)))) if nxt else t + avail
    else:
        end = t + avail
    if args.length and end > args.length:
        if args.length - t < 0.8: break
        end = args.length
    f0, f1 = round(t * FPS), round(end * FPS)
    start = sh['s'] + (avail - (f1 - f0) / FPS) / 2  # the middle of the moment
    plan.append({**sh, 'from': round(start, 3), 'frames': f1 - f0, 'at': round(t, 3), 'length': round((f1 - f0) / FPS, 3),
                 'audio': info['audio']})
    t = f1 / FPS
    if args.length and t >= args.length - 0.01: break

inputs, graph, pairs = [], [], ''
for i, p in enumerate(plan):
    inputs += ['-ss', f'{p["from"]:.3f}', '-t', f'{p["length"] + 0.5:.3f}', '-i', p['file']]
    x, y = p.get('x', 0.5), p.get('y', 0.5)
    if p.get('fit'):
        pic = (f'split[b{i}][f{i}];[b{i}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=60:4,eq=brightness=-0.07[bb{i}];'
               f'[f{i}]scale={W}:{H}:force_original_aspect_ratio=decrease[ff{i}];[bb{i}][ff{i}]overlay=(W-w)/2:(H-h)/2')
    else:
        pic = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:(iw-{W})*{x}:(ih-{H})*{y}'
    graph.append(f'[{i}:v]fps={FPS},{pic},setsar=1,format=yuv420p,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={p["frames"]},setpts=PTS-STARTPTS[v{i}]')
    n = p['frames'] * RATE // FPS
    if p.get('sound') and p['audio']:
        graph.append(f'[{i}:a]aresample={RATE},aformat=channel_layouts=stereo,volume={args.shot_sound}dB,'
                     f'atrim=end_sample={n},apad=whole_len={n},afade=t=in:d=0.02,afade=t=out:st={p["length"] - 0.03:.3f}:d=0.03[a{i}]')
    else:
        graph.append(f'anullsrc=r={RATE}:cl=stereo,atrim=end_sample={n}[a{i}]')
    pairs += f'[v{i}][a{i}]'
graph.append(f'{pairs}concat=n={len(plan)}:v=1:a=1[v][a]')
(work / 'montage_graph.txt').write_text(';\n'.join(graph))
if not args.plan: ffmpeg([*inputs, '-/filter_complex', work / 'montage_graph.txt', '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '17',
        '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-c:a', 'aac', '-b:a', '320k', '-movflags', '+faststart',
        work / 'cut.mp4'], 'Building the video from the shots')
length = t if args.plan else probe(work / 'cut.mp4')['duration']
if not args.plan: save(work / 'transcript_cut.json', {'source': str(work / 'cut.mp4'), 'language': '', 'duration': length, 'words': []})
save(work / 'montage.json', {'format': args.format, 'music': args.music, 'tempo': tempo, 'beats': grid, 'shots': plan})
rows = [f'| {k} | {clock(p["at"])} | {p["length"]:.1f}s | {Path(p["file"]).name} {clock(p["from"])} | {"yes" if p.get("sound") else ""} |'
        for k, p in enumerate(plan, 1)]
unused = len(shots) - len(plan)
(work / 'cut_report.md').write_text('\n'.join([
    '# Shot list', '', f'{len(plan)} shots, {clock(length)}, {args.format}' + (f', cut on the beat of the music ({tempo:g} BPM, a cut every {args.beats_per_shot} beats)' if tempo else '') + '.',
    *([f'{unused} chosen moments didn\'t fit in the length.'] if unused else []), '',
    '| # | At | Length | From | Own sound |', '| --- | --- | --- | --- | --- |', *rows, '']))
if args.length and length < args.length - 1:
    print(f'NOTE {clock(length)} is shorter than the {clock(args.length)} asked: add more moments to shots.json, or use more beats per shot.')
print(f'OK montage{" plan (nothing rendered)" if args.plan else ""}: {len(plan)} shots, {clock(length)}, {args.format}' + (f', {tempo:g} BPM, every cut on a beat' if tempo else '')
      + (f'. {unused} moments left out: they did not fit in {clock(args.length)}' if unused else '') + f'. {work / ("cut_report.md" if args.plan else "cut.mp4")}')

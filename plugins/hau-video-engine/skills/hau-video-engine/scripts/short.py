"""Cuts one short from the cut video and makes it vertical. Writes shorts/<name>/clip.mp4, its own
transcript.json and preview.png (one still, to check the framing). Then finish it with finish.py.
Usage: python short.py --work <folder> --name <slug> --start 1:02.5 --end 1:48 [--x 0.5] [--mode crop|fit] [--format 9:16|4:5|1:1|16:9]
--x is where the speaker's face is across the picture (0 left, 1 right). Use --mode fit for screen recordings."""
import argparse
from pathlib import Path
from common import load, save, probe, ffmpeg, stop, clock, keep_awake

a = argparse.ArgumentParser()
a.add_argument('--work', required=True); a.add_argument('--name', required=True)
a.add_argument('--start', required=True); a.add_argument('--end', required=True)
a.add_argument('--x', type=float, default=0.5); a.add_argument('--mode', choices=['crop', 'fit'], default='crop')
SIZES = {'9:16': (1080, 1920), '4:5': (1080, 1350), '1:1': (1080, 1080), '16:9': (1920, 1080)}
a.add_argument('--format', choices=SIZES, default='9:16')
a.add_argument('--exact', action='store_true', help='keep --start and --end as given (a whole video in another format)')
args = a.parse_args()
secs = lambda v: sum(float(p) * 60 ** i for i, p in enumerate(reversed(v.split(':'))))
start, end = secs(args.start), secs(args.end)
work = Path(args.work); video = work / 'clean.mp4' if (work / 'clean.mp4').exists() else work / 'cut.mp4'
info = probe(video)
if not 0 <= start < end <= info['duration'] + 0.1: stop(f'{args.start}–{args.end} is outside the video (0:00–{clock(info["duration"])}).')
words = load(work / 'transcript_cut.json')['words']
inside = [w for w in words if w['s'] >= start - 0.05 and w['e'] <= end + 0.05]
if inside and not args.exact:  # start and end on word edges, with a little air
    start, end = max(0, inside[0]['s'] - 0.1), min(info['duration'], inside[-1]['e'] + 0.3)
out = work / 'shorts' / args.name; out.mkdir(parents=True, exist_ok=True)
ow, oh = SIZES[args.format]
W, H = info['width'], info['height']
if args.mode == 'crop':
    cw, ch = min(W, round(H * ow / oh)) // 2 * 2, min(H, round(W * oh / ow)) // 2 * 2
    cx = min(max(0, round(args.x * W - cw / 2)), W - cw)
    vf = f'crop={cw}:{ch}:{cx}:{(H - ch) // 2},scale={ow}:{oh}'
else:  # the whole picture in the middle, over a blurred, zoomed copy of itself
    vf = (f'split[bg][fg];[bg]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},boxblur=60:4,eq=brightness=-0.07[b];'
          f'[fg]scale={ow}:{oh}:force_original_aspect_ratio=decrease[f];[b][f]overlay=(W-w)/2:(H-h)/2')
keep_awake()
ffmpeg(['-ss', f'{start:.3f}', '-i', video, '-t', f'{end - start:.3f}', '-vf', vf,
        '-af', f'afade=t=in:d=0.01,afade=t=out:st={max(0, min(end, info["duration"]) - start - 0.01):.3f}:d=0.01', '-c:v', 'libx264', '-crf', '16', '-preset', 'fast',
        '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '320k', out / 'clip.mp4'], 'Cutting the short')
ffmpeg(['-ss', f'{min(2, (end - start) / 2):.2f}', '-i', out / 'clip.mp4', '-frames:v', '1', '-vf', 'scale=540:-2', out / 'preview.png'], 'Making the preview')
save(out / 'transcript.json', {'source': str(out / 'clip.mp4'), 'duration': end - start,
                               'words': [{**w, 's': round(w['s'] - start, 3), 'e': round(w['e'] - start, 3)} for w in inside]})
print(f'OK short: {args.name}, {clock(end - start)} from {clock(start)}. Check the framing: {out / "preview.png"}')

"""A copy of a finished video small enough to upload to Notion (under 20 MB, or under 5 MB for Notion's free plan),
so the member can post it from their phone and the Content Engine can use it. The finished file stays as it is.
Usage: python post_copy.py <video.mp4> [--max-mb 19]"""
import argparse
from pathlib import Path
from common import probe, ffmpeg, stop, keep_awake

a = argparse.ArgumentParser(); a.add_argument('video'); a.add_argument('--max-mb', type=float, default=19)
args = a.parse_args()
src = Path(args.video); info = probe(src); keep_awake()
out = src.with_name(f'{src.stem} (for posting).mp4')
audio = 96 if args.max_mb < 10 else 128
kbps = min(8000, int(args.max_mb * 8192 * 0.90 / info['duration']) - audio)  # room for the sound and the file's overhead
small = kbps < 2500 and max(info['width'], info['height']) > 1280  # a lower bitrate looks better at 720p
if kbps < 350: stop(f'{src.name} is too long to fit in {args.max_mb:g} MB at a quality worth posting. Keep the finished file and post that.')
ffmpeg(['-i', src, *(['-vf', 'scale=w=1280:h=1280:force_original_aspect_ratio=decrease:force_divisible_by=2'] if small else []), '-c:v', 'libx264', '-preset', 'medium', '-b:v', f'{kbps}k', '-maxrate', f'{kbps * 3 // 2}k', '-bufsize', f'{kbps * 2}k',
        '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', f'{audio}k', '-movflags', '+faststart', out], 'Making the copy for posting')
mb = out.stat().st_size / 1048576
if mb > args.max_mb: out.unlink(); stop(f'The copy came out at {mb:.1f} MB, over {args.max_mb:g} MB. Run it again with --max-mb {args.max_mb * 0.9:.1f}.')
print(f'OK post copy: {out} ({mb:.1f} MB, {kbps} kb/s)')

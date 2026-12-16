"""Shared helpers for the Video Engine scripts. Run every script with the Python that setup.sh installed."""
import json, os, shutil, subprocess, sys
from pathlib import Path

BIN = Path(sys.executable).parent
ROOT = BIN.parent.parent  # ~/.hau-video-engine
FFMPEG, FFPROBE, TESSERACT = str(BIN / 'ffmpeg'), str(BIN / 'ffprobe'), str(BIN / 'tesseract')
os.environ.setdefault('HF_HOME', str(ROOT / 'models'))  # where setup.sh put the speech model
CLEAN_SOUND = 'highpass=f=80,afftdn=nr=14:nf=-40:tn=1,deesser,dynaudnorm=f=250:g=15:p=0.9'  # hum and steady noise down, voice evened out
FONT = next((f for f in ['/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/System/Library/Fonts/Supplemental/Arial.ttf',
                         '/System/Library/Fonts/Helvetica.ttc'] if Path(f).exists()), '')  # for labels on stills


def loudness_for(platforms):
    """LUFS target for where the video goes: podcast apps ask for -16 (Apple's spec), and so does a video only for the
    member's website; social feeds and ads play around -14 and don't turn a quieter video up."""
    p = [x.strip().lower() for x in (platforms or '').split(',') if x.strip()]
    return -16 if any('podcast' in x for x in p) or (p and all('website' in x for x in p)) else -14


def keep_awake():
    """The Mac doesn't go to sleep while this script runs (it still does if the lid is closed on battery)."""
    if shutil.which('caffeinate'): subprocess.Popen(['caffeinate', '-i', '-w', str(os.getpid())])


def notify(message):
    """A Mac notification, so the member can do something else while a render runs."""
    if shutil.which('osascript'):
        subprocess.run(['osascript', '-e', f'display notification {json.dumps(message)} with title "Video Engine" sound name "Glass"'],
                       capture_output=True)


def stop(message):
    """Plain-English failure: one line Claude can pass on, then exit."""
    print(f'FAIL {message}')
    sys.exit(1)


def run(cmd, what, binary=False, cwd=None):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=not binary, cwd=cwd)
    if p.returncode:
        err = p.stderr.decode(errors='replace') if binary else p.stderr
        tail = '\n'.join(err.strip().splitlines()[-8:])
        stop(f'{what} failed.\n{tail}')
    return p


def ffmpeg(args, what, cwd=None):
    return run([FFMPEG, '-hide_banner', '-nostdin', '-y', *args], what, cwd=cwd)


def probe(path):
    p = run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration:stream=codec_type,width,height,r_frame_rate,avg_frame_rate,duration:stream_side_data=rotation',
             '-of', 'json', path], f'Reading {Path(path).name}')
    info = json.loads(p.stdout)
    video = next((s for s in info['streams'] if s['codec_type'] == 'video'), None)
    audio = next((s for s in info['streams'] if s['codec_type'] == 'audio'), None)
    if not video: stop(f'{Path(path).name} has no picture. Is it a video file?')
    num, den = (int(x) for x in video['avg_frame_rate'].split('/'))  # the real rate: phone and screen recordings vary theirs
    if not num or not den or num / den > 120: num, den = (int(x) for x in video['r_frame_rate'].split('/'))
    turned = abs(int(next((d.get('rotation', 0) for d in video.get('side_data_list', [])), 0))) % 180 == 90  # phones store some videos sideways
    return {'duration': float(info['format'].get('duration', 0)), 'width': video['height' if turned else 'width'], 'height': video['width' if turned else 'height'],
            'fps': round(num / den, 3) if num and den else 30.0, 'audio': audio is not None,
            'video_duration': float(video.get('duration') or 0), 'audio_duration': float((audio or {}).get('duration') or 0)}


def tree(terms):
    """a+b+c+… nested as a balanced tree: FFmpeg's expression parser runs out of room on a long flat chain."""
    return terms[0] if len(terms) == 1 else f'({tree(terms[:len(terms) // 2])}+{tree(terms[len(terms) // 2:])})'


def load(path):
    return json.loads(Path(path).read_text())


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False))


def clock(t):
    m, s = divmod(round(max(t, 0), 1), 60)
    h, m = divmod(int(m), 60)
    return f'{h}:{m:02d}:{s:04.1f}' if h else f'{m}:{s:04.1f}'

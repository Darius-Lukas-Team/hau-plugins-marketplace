"""Finishes a cut video in one render: zooms, logo, captions and graphics in the brand, an end card, music ducked under
speech, sound effects if wanted, and loudness for the platforms. With --snapshots it renders a labelled sheet of stills
instead (approval 3): every graphic, the caption style and the end card, so nothing long is rendered before a yes.
The graphics and captions are drawn by HyperFrames (motion.py); on videos over 3 minutes the captions are stills, one
per highlighted word. FFmpeg does the zooms, the corner logo, the sound and the render.

brand.json (in the Video Engine folder) holds the look; every field is optional:
  {"font": "Inter", "font_file": "/path/Inter.ttf", "text": "#FFFFFF", "accent": "#FFD400",
   "captions": "highlight" | "plain" | "off", "caption_size": 1.0, "logo": "/path/logo.png", "logo_corner": "top-right",
   "music_volume_db": -20, "sound_effects": false, "emoji": false, "loudness": <only to override the platforms' -14 or -16>}
work/graphics.json (Claude writes it from the approved plan; every part is optional, times in seconds of the cut video):
  {"title": {"text": "Winter boiler checks", "sub": "3 things to do before it gets cold", "s": 0, "e": 3},
   "words": [{"text": "PRESSURE", "s": 12.3, "e": 13.5}],
   "lower": [{"text": "Sam Hartley", "sub": "Gas Safe engineer, Hartley Plumbing", "s": 4, "e": 8}],
   "points": [{"title": "Before winter", "side": "right", "s": 10, "e": 30,
               "items": [{"text": "Check the pressure", "s": 10.5}, {"text": "Bleed the radiators", "s": 17}]}],
   "numbers": [{"value": 95, "prefix": "£", "suffix": "", "label": "for an annual service", "s": 40, "e": 44, "side": "left"}],
   "zooms": [{"s": 20, "e": 24, "scale": 1.15, "x": 0.5, "y": 0.4, "ease": 0}],
   "emoji": [{"emoji": "🔥", "s": 31.2, "e": 33.0}],
   "custom": [{"file": "custom/price-chart.html", "s": 50, "e": 56}],
   "end": {"text": "Book your boiler check", "sub": "hartleyplumbing.co.uk", "seconds": 3}, "caption_x": 0.5}
  words: one key word on screen per beat of the story. lower: who is speaking, once, early. Both take y (top, 0 to 1)
  to sit where the footage has room. points: a list that builds
  as each point is said (side: right or left of a landscape video). numbers: a figure from the footage that counts up
  (side: left or right, beside a face in the middle; without it, top centre).
  zooms: a punch-in (ease 0) on a talking head, or a slow zoom (ease 0.4) on what matters in a screen recording; x, y
  is the centre (0 to 1). emoji (only if brand.json has "emoji": true): one at the end of the caption line while a phrase is said,
  never during the title, a key word, a number or the end card. custom: a scene Claude wrote for this video
  (references/graphics.md). end: the call to action, over a blurred last frame with the logo. caption_x: where the
  captions are centred, 0.3 to 0.7 of the width (default 0.5); off centre only to clear a webcam bubble in a corner.
  A list ([{"s": 95, "e": 400, "x": 0.3}]) moves them only while the bubble is there.
  captions_off: [{"s": 379, "e": 383}] where the footage shows its own text in the captions' place.
Usage: python finish.py --work <folder> --out <file.mp4> [--video clean.mp4] [--transcript transcript_cut.json]
                        [--brand brand.json] [--graphics graphics.json] [--music track.mp3] [--music-volume -20]
                        [--platforms "YouTube, Instagram"] [--declick 14.2,188.5] [--snapshots [--sheet name.png]]
--declick: smooths the sound around clicks qc.py found (times as qc.py prints them, 0:03.0, or seconds)."""
import argparse, json, re, shutil
import numpy as np
from pathlib import Path
from common import load, probe, ffmpeg, run, stop, clock, tree, keep_awake, notify, loudness_for, FONT, FFMPEG
from motion import render as draw, stills, colours

a = argparse.ArgumentParser()
a.add_argument('--work', required=True); a.add_argument('--out')
a.add_argument('--video'); a.add_argument('--transcript'); a.add_argument('--brand'); a.add_argument('--graphics')
a.add_argument('--music'); a.add_argument('--music-volume', type=float, help='dB; default from brand.json, -20 under speech')
a.add_argument('--snapshots', action='store_true', help='render the snapshot sheet instead of the video')
a.add_argument('--sheet', default='snapshot_sheet.png', help='the sheet\'s file name in the work folder')
a.add_argument('--platforms', help='where the video goes, for the loudness'); a.add_argument('--declick')
a.add_argument('--loudness', type=float, help='LUFS; overrides the platforms')
args = a.parse_args()
work = Path(args.work).resolve()  # FFmpeg runs inside it, so filters only see short names: any folder name works
video = Path(args.video or (work / 'clean.mp4' if (work / 'clean.mp4').exists() else work / 'cut.mp4')).resolve()
if args.music: args.music = str(Path(args.music).resolve())
words = load(args.transcript or work / 'transcript_cut.json')['words']
brand = load(args.brand) if args.brand else {}
gfile = Path(args.graphics or work / 'graphics.json')
gfx = load(gfile) if gfile.exists() else {}
info = probe(video); W, H, D = info['width'], info['height'], info['duration']
vertical = H > W
end = gfx.get('end')
E = float(end.get('seconds', 3)) if end else 0.0
total = D + E
logo = brand.get('logo') and str(Path(brand['logo']).expanduser().resolve())
if logo and not Path(logo).exists(): stop(f'The logo file {logo} is missing. Check the logo in brand.json.')
if logo: brand = {**brand, 'logo': logo}
C = colours(brand)


def is_dark(path):
    """True when a logo's visible pixels are mostly dark (made for a white page)."""
    px = np.frombuffer(run([FFMPEG, '-v', 'error', '-i', path, '-vf', 'scale=64:-2,format=rgba', '-f', 'rawvideo', '-'], 'Reading the logo', binary=True).stdout, np.uint8).reshape(-1, 4)
    solid = px[px[:, 3] > 128]
    return bool(len(solid)) and float((solid[:, :3] @ [0.299, 0.587, 0.114]).mean()) < 110


EMOJI = re.compile('[\U0001F000-\U0001FAFF⌀-⏿☀-➿⬀-⯿️‍]')
style = 'off' if brand.get('captions') == 'off' else 'highlight' if vertical else brand.get('captions', 'plain')  # shorts always highlight
# HyperFrames draws the captions: animated up to 3 minutes (and on every short); longer, one still per spoken word, which
# FFmpeg shows at that word's time (drawing every frame of a long video would take too long)
motion_caps = style != 'off' and (vertical or D <= 180)
cap_size = round(H * (0.05 if vertical else 0.055) * brand.get('caption_size', 1.0))
cap_margin = round(H * (0.25 if vertical else 0.08))  # vertical: above the platforms' buttons and caption, under the face


def cap_at(t):
    """Where the captions are centred at t and the widest they can be there, as shares of the width. Off centre only to
    clear a webcam bubble in a bottom corner: "caption_x" is one number, or a list of {"s", "e", "x"} for parts."""
    home = 0.46 if vertical else 0.5  # upright: a little left, clear of the platforms' buttons down the right edge
    x = gfx.get('caption_x', home)
    if isinstance(x, list): x = next((r['x'] for r in x if r['s'] <= t < r['e']), home)
    x = min(0.7, max(0.3, float(x)))
    return x, min(0.74 if vertical else 0.86, 2 * min(x, 1 - x) - 0.04)


def chunks():
    """Short chunks of words, broken at sentence ends and pauses."""
    most = 3 if vertical else 6
    out, cur = [], []
    for i, w in enumerate(words):
        if not cur: longest = (18 / 0.74 if vertical else 34 / 0.86) * cap_at(w['s'])[1]  # characters on one line
        if cur and len(' '.join(x['w'] for x in cur + [w])) > longest: out.append(cur); cur = []  # a long word starts the next
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if not nxt or len(cur) >= most or re.search(r'[.!?]$', w['w']) or (w['w'].endswith(',') and len(cur) > 2) \
                or nxt['s'] - w['e'] > 0.35:
            out.append(cur); cur = []
    return out


cs = chunks() if style != 'off' and words else []
ends = []  # when each chunk leaves the screen: up until the next chunk if it follows closely, never over it
for n, c in enumerate(cs):
    stop_at = c[-1]['e'] + 0.25
    if n + 1 < len(cs):
        nxt = cs[n + 1][0]['s']
        stop_at = nxt if nxt - c[-1]['e'] < 0.6 else min(stop_at, nxt)
    ends.append(min(stop_at, total))
if cs:
    srt_t = lambda t: f'{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d},{int(t * 1000 % 1000):03d}'
    (work / 'captions.srt').write_text('\n'.join(x for n, c in enumerate(cs, 1) for x in
                                                 (str(n), f'{srt_t(c[0]["s"])} --> {srt_t(ends[n - 1])}', ' '.join(w['w'] for w in c), '')))
# none burned in while the footage shows its own text there (the captions file keeps them all)
off = [(r['s'], r['e']) for r in gfx.get('captions_off', [])]
keep = [i for i, c in enumerate(cs) if not any(s < ends[i] and c[0]['s'] < e for s, e in off)]
cs, ends = [cs[i] for i in keep], [ends[i] for i in keep]


def backing():
    """For each caption chunk: is the footage behind it bright (a white page, a sunny wall) or busy with small text (a
    screen recording)? Outlined white text reads badly on both, so those chunks get a dark backing. Measured twice a
    second on the band where the captions sit: brightness, and the share of sharp edges (text has many, a face few)."""
    band = round(cap_size * 1.7); y = max(0, H - cap_margin - band); n = 670; h = max(2, round(band * n / (W * 0.96)))  # the edge test is tuned to this scale
    raw = run([FFMPEG, '-v', 'error', '-i', video, '-an', '-vf', f'fps=2,crop={round(W * 0.96)}:{band}:{round(W * 0.02)}:{y},scale={n}:{h},format=gray',
               '-f', 'rawvideo', '-'], 'Looking at the footage behind the captions', binary=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(-1, h, n).astype(np.int16) if raw else np.zeros((1, h, n), np.int16)
    out = []
    for c, e in zip(cs, ends):
        x, w = cap_at(c[0]['s']); col = lambda f: max(0, min(n, round((f - 0.02) / 0.96 * n)))
        p = a[max(0, int(c[0]['s'] * 2)):max(int(c[0]['s'] * 2) + 1, int(e * 2) + 1), :, col(x - w * 0.4):col(x + w * 0.4)]
        out.append(bool(p.size) and bool(((p.mean((1, 2)) > 150) | ((np.abs(np.diff(p, axis=2)) > 40).mean((1, 2)) > 0.03)).any()))
    # one look for the whole video: when many chunks need the backing, they all get it, so it doesn't come and go
    return [True] * len(out) if sum(out) >= 0.15 * len(out) else out


def graphic_list():
    """Everything HyperFrames draws, checked: times inside the video, text where text is needed."""
    items, notes = [], []
    def add(kind, x, need='text'):
        s, e = float(x.get('s', 0)), min(float(x.get('e', 0)), total)
        if e - s < 0.3 or s < 0: notes.append(f'{kind} at {clock(s)} left out: it ends before it starts, or is outside the video.'); return
        if need and not str(x.get(need, '')).strip(): notes.append(f'{kind} at {clock(s)} left out: it has no {need}.'); return
        items.append({**x, 'kind': kind, 's': s, 'e': e})
    if gfx.get('title'): add('title', {'s': 0, 'e': 3, **gfx['title']})
    for x in gfx.get('words', []): add('word', x)
    for x in gfx.get('lower', []): add('lower', x)
    for x in gfx.get('points', []):
        x = {**x, 'items': [p for p in x.get('items', []) if str(p.get('text', '')).strip()]}
        add('points', x, need='title' if x.get('title') else 'items')
    for x in gfx.get('numbers', []): add('number', {**x, 'clear': x['side']} if x.get('side') in ('left', 'right') else x, need='value')
    for x in gfx.get('custom', []): add('custom', x, need='file')
    for x in items:  # a number on screen with a list: beside it (landscape) or under it (vertical), not over it
        if x['kind'] == 'number':
            card = next((c for c in items if c['kind'] == 'points' and c['s'] < x['e'] and c['e'] > x['s']), None)
            if card: x['clear'] = 'right' if card.get('side') == 'left' else 'left'
    busy = [(x['s'], x['e']) for x in items if x['kind'] in ('title', 'word', 'number')] + ([(D, total)] if end else [])
    if brand.get('emoji') and style != 'off':
        last = 0
        for m in sorted(gfx.get('emoji', []), key=lambda m: m['s']):
            ch = str(m.get('emoji', '')).strip()
            why = ('it is not an emoji' if not EMOJI.search(ch) or len(ch) > 8 else
                   'it is on screen with the title, a key word, a number or the end card' if any(m['s'] < e and m['e'] > s for s, e in busy) else
                   'it overlaps the one before' if m['s'] < last else '')
            if why: notes.append(f'emoji {ch} at {clock(m["s"])} left out: {why}.'); continue
            lines = [' '.join(w['w'] for w in c) for c, stop_at in zip(cs, ends) if c[0]['s'] < m['e'] and stop_at > m['s']]
            x, w = cap_at(m['s']); add('emoji', {**m, 'emoji': ch, 'lines': lines, 'x': x, 'w': w}, need='emoji'); last = m['e']  # it sits at the end of the widest of them
    if end: items.append({'kind': 'end', 'text': end.get('text', ''), 'sub': end.get('sub'), 's': D, 'e': total})
    if cs:
        items.append({'kind': 'captions', 'plain': style == 'plain', 's': cs[0][0]['s'], 'e': ends[-1],
                      'groups': [{'s': c[0]['s'], 'e': stop_at, 'scrim': dark, 'x': cap_at(c[0]['s'])[0], 'w': cap_at(c[0]['s'])[1], 'words': [{'w': w['w'], 's': w['s'], 'e': w['e']} for w in c]}
                                 for c, stop_at, dark in zip(cs, ends, backing())]})
    for note in notes: print(f'NOTE {note}')
    return items


logo_dark = bool(logo) and is_dark(logo)
keep_awake()
items = graphic_list()
layout = {'cap_size': cap_size, 'cap_bottom': cap_margin, 'emoji_size': round(H * (0.07 if vertical else 0.09)),
          'emoji_bottom': cap_margin + round(cap_size * 1.6)}
caps = None
if not motion_caps and items and items[-1]['kind'] == 'captions':
    caps = stills(work, W, H, items.pop(), brand, layout)
gmov, wins = draw(work, W, H, info['fps'], items, brand, layout)


def picture(seek=0.0, at=None):
    """The video filters. seek: where the input starts (stills), because zoompan restarts the clock at 0.
    at: for a still, the moment it shows, so only the graphics around it are read."""
    inputs, vf, n, cur = ['-i', video], [], 1, '0:v'
    if end:  # hold the last frame for the end card (before zoompan, which never says the video has ended)
        vf.append(f'[{cur}]tpad=stop_mode=clone:stop_duration={E}[hold]'); cur = 'hold'
    zooms = gfx.get('zooms', [])
    if zooms:
        def ramp(z):
            e = max(z.get('ease', 0), 1e-3)
            return f"(clip((it-{z['s']})/{e},0,1)*clip(({z['e']}-it)/{e},0,1))"
        zexpr = '1+' + tree([f"{z.get('scale', 1.15) - 1:.3f}*{ramp(z)}" for z in zooms])
        # where each zoom points, around its own time; zooms are seconds apart, so their windows don't overlap
        aim = lambda k: '0.5+' + tree([f"{z.get(k, 0.5) - 0.5:.3f}*between(it,{z['s'] - 1},{z['e'] + 1})" for z in zooms])
        cx, cy = f'({aim("x")})', f'({aim("y")})'
        vf.append(f"[{cur}]zoompan=z='{zexpr}':x='clip({cx}*iw-iw/zoom/2,0,iw-iw/zoom)':y='clip({cy}*ih-ih/zoom/2,0,ih-ih/zoom)'"
                  f":d=1:s={W}x{H}:fps={info['fps']},setpts=PTS+{seek}/TB[zm]")
        cur = 'zm'
    if end:  # the end card's background: the held frame, blurred (HyperFrames lays the brand colour and the text over it)
        vf.append(f"[{cur}]boxblur=20:2:enable='gte(t,{D:.3f})'[ec]"); cur = 'ec'
    if logo:
        inputs += ['-i', logo]
        lw, m = round(W * (0.16 if vertical else 0.09)), round(W * 0.03)
        corner = 'top-left' if vertical else brand.get('logo_corner', 'top-right')  # vertical: away from the platform buttons
        li = probe(logo); lh = round(lw * li['height'] / li['width'])
        lx, ly = (m if 'left' in corner else W - lw - m), (m if 'top' in corner else H - lh - m)
        if logo_dark:  # a dark logo vanishes on dark footage: give it a small white plate
            pp = max(4, lw // 14)
            vf.append(f"[{cur}]drawbox=x={lx - pp}:y={ly - pp}:w={lw + 2 * pp}:h={lh + 2 * pp}:color=white@0.92:t=fill:enable='lt(t,{D:.3f})'[lp]"); cur = 'lp'
        vf.append(f'[{n}:v]format=rgba,scale={lw}:{lh},colorchannelmixer=aa={1 if logo_dark else 0.9}[lg];'
                  f"[{cur}][lg]overlay={lx}:{ly}:enable='lt(t,{D:.3f})'[lo]")
        cur = 'lo'; n += 1
    if caps:  # one still per caption state, each shown from its word's time
        if at is None: inputs += ['-f', 'concat', '-safe', '0', '-i', caps]
        else:  # a snapshot: only the still on screen then
            rows = caps.read_text().split('\n'); t, f = 0.0, 'blank.png'
            for name, dur in zip(rows[::2], rows[1::2]):
                if not dur.startswith('duration'): break
                if t <= at < t + float(dur.split()[1]): f = name.split("'")[1]; break
                t += float(dur.split()[1])
            inputs += ['-i', caps.parent / f]
        vf.append(f'[{n}:v]format=rgba[cp];[{cur}][cp]overlay[cap]'); cur = 'cap'; n += 1
    if gmov:
        span = lambda w: f"between(t,{w['at']:.4f},{w['at'] + w['e'] - w['s']:.4f})"
        if at is None:  # the whole video: each window of graphics.mov moved to its own time
            shift = tree([f"{w['s'] - w['at']:.4f}*{span(w).replace('(t,', '(T,')}" for w in wins])
            on = tree([f"between(t,{w['s']:.4f},{w['e']:.4f})" for w in wins])
            inputs += ['-i', gmov]
            vf.append(f"[{n}:v]select='{tree([span(w) for w in wins])}',setpts='(T+{shift})/TB'[gf];"
                      f"[{cur}][gf]overlay=eof_action=pass:enable='{on}'[gx]")
            cur = 'gx'; n += 1
        else:
            w = next((w for w in wins if w['s'] <= at <= w['e']), None)
            if w:
                start = max(seek, w['s'])
                inputs += ['-ss', f"{w['at'] + start - w['s']:.4f}", '-t', f"{w['e'] - start + 0.1:.4f}", '-i', gmov]
                vf.append(f"[{n}:v]setpts=PTS-STARTPTS+{start:.4f}/TB[gf];[{cur}][gf]overlay=eof_action=pass[gx]")
                cur = 'gx'; n += 1
    vf.append(f'[{cur}]format=yuv420p[vout]')
    return inputs, vf, n


if args.snapshots:
    want = []
    label = {'title': lambda x: 'Title card', 'word': lambda x: f'Key word: {x["text"]}', 'lower': lambda x: f'Name: {x["text"]}',
             'points': lambda x: f'List: {x.get("title") or len(x["items"])}', 'custom': lambda x: f'Custom: {Path(x["file"]).stem}',
             'number': lambda x: f'Number: {x.get("prefix", "")}{x["value"]}{x.get("suffix", "")}'}
    for x in items:
        if x['kind'] in ('title', 'word', 'lower', 'custom'): want.append((x['s'] + min(1.0, (x['e'] - x['s']) / 2), label[x['kind']](x)))
        if x['kind'] == 'points':  # once every point is on screen
            want.append((max(x['s'] + 1.0, min(x['e'] - 0.7, max([p['s'] for p in x['items']] or [0]) + 0.8)), label['points'](x)))
        if x['kind'] == 'number': want.append((x['s'] + min(1.6, (x['e'] - x['s']) * 0.6), label['number'](x)))
    want += [((z['s'] + z['e']) / 2, 'Zoom') for z in gfx.get('zooms', [])]
    room = max(0, 8 - len(want))
    if words and style != 'off':
        want += [(w['s'] + 0.12, 'Captions') for w in words[len(words) // (room + 1)::max(1, len(words) // (room + 1))][:room]]
    elif room > 0:
        want += [(D * (k + 0.5) / room, 'Picture') for k in range(room)]
    emojis = [x for x in items if x['kind'] == 'emoji']
    want += [(m['s'] + min(0.5, (m['e'] - m['s']) / 2), 'Emoji') for m in emojis[::max(1, len(emojis) // 3)][:3]]
    if end: want.append((D + min(1.6, E * 0.6), 'End card'))
    text, zs = [x for x in want if x[1] != 'Zoom'], [x for x in want if x[1] == 'Zoom']
    room = max(0, 24 - len(text))  # every graphic, and as many zooms as keep the sheet readable
    want = sorted(text[:24] + zs[::max(1, -(-len(zs) // max(room, 1)))][:room])
    if len(zs) > room: print(f'NOTE {len(zs)} zooms: the sheet shows {len(want) - len(text[:24])} of them, spread through the video.')
    snaps = work / 'snapshots'; snaps.mkdir(exist_ok=True)
    for old in snaps.glob('*'): old.unlink()
    tw = 480 if vertical else 640
    for k, (t, what) in enumerate(want, 1):
        seek = max(0.0, min(t, D) - 1.0)  # the end card's frame is the last one held: the video itself ends at D
        ins, g, _ = picture(seek, at=t)
        lab = snaps / f's{k:02d}.txt'; lab.write_text(f'{clock(t)}  {what}')
        g[-1] = g[-1].replace('[vout]', f",select='gte(t,{t:.3f})',scale={tw}:-2,pad=iw:ih+{tw // 16}:0:0:white,drawtext=fontfile='{FONT}':textfile='snapshots/{lab.name}':"
                                         f"x=10:y=h-th-{tw // 70}:fontsize={tw // 26}:fontcolor=black[vout]")
        ffmpeg(['-ss', f'{seek:.3f}', '-copyts', *ins, '-filter_complex', ';'.join(g), '-map', '[vout]',
                '-frames:v', '1', snaps / f's{k:02d}.png'], 'Making the snapshot sheet', cwd=work)
    cols = 4 if len(want) > 12 else 3 if len(want) > 4 else 2
    ffmpeg(['-i', 'snapshots/s%02d.png', '-vf', f'tile={cols}x{-(-len(want) // cols)}:padding=8:color=white',
            '-frames:v', '1', args.sheet], 'Making the snapshot sheet', cwd=work)
    print(f'OK snapshots: {len(want)} stills ({", ".join(f"{clock(t)} {w}" for t, w in want)}). Sheet: {work / args.sheet}')
    raise SystemExit

inputs, vf, n = picture()
voice = f'[0:a]apad=whole_dur={total:.3f}[voice]' if info['audio'] else f'anullsrc=r=48000:cl=stereo,atrim=0:{total:.3f}[voice]'
af, aout = [voice], 'voice'
fx = []
if brand.get('sound_effects'):  # made here, so there's nothing to license
    whoosh = 'anoisesrc=d=0.45:c=pink:r=48000:a=0.5,highpass=f=500,lowpass=f=6000,afade=t=in:d=0.3:curve=exp,afade=t=out:st=0.3:d=0.15'
    blip = "aevalsrc='0.45*sin(2*PI*(500+2200*t)*t)*exp(-28*t)':s=48000:d=0.16,afade=t=in:d=0.003"
    fx += [(whoosh, max(0, z['s'] - 0.3)) for z in gfx.get('zooms', []) if not z.get('ease')]
    for x in items:
        if x['kind'] in ('word', 'number'): fx.append((blip, x['s']))
        if x['kind'] == 'points': fx += [(blip, max(x['s'] + 0.25, min(p['s'], x['e'] - 0.6))) for p in x['items']]
        if x['kind'] in ('title', 'lower'): fx.append((whoosh, max(0, x['s'] - 0.1)))
    if end: fx.append((whoosh, max(0, D - 0.25)))
    for k, (src, t0) in enumerate(fx):
        ms = round(t0 * 1000)
        af.append(f'{src},aformat=channel_layouts=stereo,volume=-10dB,adelay={ms}|{ms}[fx{k}]')
    if fx:
        af.append(f'[{aout}]{"".join(f"[fx{k}]" for k in range(len(fx)))}amix=inputs={len(fx) + 1}:normalize=0:duration=first[withfx]')
        aout = 'withfx'
if args.music:
    if not Path(args.music).exists(): stop(f'The music file {args.music} is missing.')
    inputs += ['-stream_loop', '-1', '-i', args.music]
    vol = args.music_volume if args.music_volume is not None else brand.get('music_volume_db', -20)
    af.append(f'[{aout}]asplit[sp][key];[{n}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{total:.2f},volume={vol}dB,'
              f'afade=t=in:d=0.5,afade=t=out:st={max(total - 2.5, 0):.2f}:d=2.5[mus];'
              f'[mus][key]sidechaincompress=threshold=0.03:ratio=6:attack=30:release=500[duck];'
              f'[sp][duck]amix=inputs=2:normalize=0:duration=first[mix]')
    aout = 'mix'
clicks = [sum(float(p) * 60 ** k for k, p in enumerate(reversed(x.strip().split(':')))) for x in (args.declick or '').split(',') if x.strip()]
if clicks:  # only around the clicks qc.py found: everywhere would dull the voice
    af.append(f"[{aout}]adeclick=t=2:enable='{tree([f'between(t,{x - 0.1:.3f},{x + 0.1:.3f})' for x in clicks])}'[dc]"); aout = 'dc'
target = args.loudness if args.loudness is not None else loudness_for(args.platforms) if args.platforms else brand.get('loudness', -14)
def measure(chain):
    r = ffmpeg([*inputs, '-filter_complex', ';'.join(af + [f'[{aout}]{chain}loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json[m]']),
                '-map', '[m]', '-f', 'null', '-'], 'Measuring the loudness', cwd=work)
    return json.loads(r.stderr[r.stderr.rindex('{'):r.stderr.rindex('}') + 1])
pre = ''
m = measure(pre)
silent = m['input_i'] == '-inf'  # no voice, music or sound effects: nothing to level
if not silent and float(m['input_tp']) - float(m['input_i']) > -1.5 - target + 0.5:  # peaks would stop it reaching the target: limit them first
    pre = f"volume={target - float(m['input_i']):.2f}dB,alimiter=limit=0.79:attack=5:release=60:level=false,"
    m = measure(pre)
af.append(f'[{aout}]aresample=48000[aout]' if silent else f'[{aout}]{pre}loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={m["input_i"]}:measured_TP={m["input_tp"]}:'
          f'measured_LRA={m["input_lra"]}:measured_thresh={m["input_thresh"]}:offset={m["target_offset"]}:linear=true,aresample=48000,'
          'alimiter=limit=0.75:attack=1:release=50:level=false[aout]')  # loudnorm and the AAC encode both overshoot: -2.5 dB here keeps true peaks under -1
out = Path(args.out or stop('Say where the finished video goes with --out.')).resolve()
out.parent.mkdir(parents=True, exist_ok=True)
(work / 'finish_graph.txt').write_text(';'.join(vf + af))
ffmpeg([*inputs, '-/filter_complex', work / 'finish_graph.txt', '-map', '[vout]', '-map', '[aout]', '-t', f'{total:.3f}',
        '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out],
       'Rendering the finished video', cwd=work)
length = probe(out)['duration']
count = lambda k: sum(x['kind'] == k for x in items)
parts = [x for x, on in [('logo', logo), ('captions', cs), ('title card', count('title')), (f'{count("word")} key words', count('word')),
                         (f'{count("lower")} name cards', count('lower')), (f'{count("points")} lists', count('points')),
                         (f'{count("number")} numbers', count('number')), (f'{count("custom")} custom graphics', count('custom')),
                         (f'{len(gfx.get("zooms", []))} zooms', gfx.get('zooms')), ('end card', end), (f'{count("emoji")} emoji', count('emoji')),
                         ('music', args.music), (f'{len(fx)} sound effects', fx)] if on]
notify(f'{out.name} is ready ({clock(length)})')
print(f'OK finished: {out} ({clock(length)}; {", ".join(parts) or "no extras"}; loudness target {target} LUFS)')

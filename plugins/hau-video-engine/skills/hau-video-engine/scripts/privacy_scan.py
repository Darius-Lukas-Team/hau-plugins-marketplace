"""Reads the text on screen (Tesseract, one frame a second) and finds email addresses, phone numbers,
web addresses and the member's own private words. Writes privacy.json (what to blur, where and when) and
privacy_report.md, with a still of each find so Claude can look at it. To drop a false alarm, set its "blur"
to false; to blur something else, add an entry ("s", "e" in seconds, "box" [x, y, width, height] in pixels).
Then --apply renders clean.mp4 with every "blur": true entry blurred. The finished video and the shorts use clean.mp4.
Usage: python privacy_scan.py --work <folder> [--words "Jane Smith, 12 Mill Lane"]
       python privacy_scan.py --work <folder> --apply"""
import argparse, csv, io, os, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from common import probe, ffmpeg, load, save, clock, stop, tree, TESSERACT, keep_awake
keep_awake()

a = argparse.ArgumentParser()
a.add_argument('--work', required=True); a.add_argument('--apply', action='store_true')
a.add_argument('--words', default='', help='comma-separated private words or names to blur')
args = a.parse_args()
work = Path(args.work).resolve(); video = work / 'cut.mp4'
info = probe(video)

if args.apply:
    if (work / 'privacy.json').stat().st_mtime < video.stat().st_mtime:
        stop('The cut changed after the privacy check. Run the privacy check again (without --apply), look at it, then blur.')
    blur = [b for b in load(work / 'privacy.json')['found'] if b.get('blur')]
    if not blur:
        (work / 'clean.mp4').unlink(missing_ok=True)
        print('OK privacy: nothing to blur, the finished video uses cut.mp4'); raise SystemExit
    # one blurred copy of the picture, shown only inside a mask of all the boxes: a chain of one split and overlay per
    # box slows down exponentially past a dozen boxes
    W, H, boxes, on = info['width'], info['height'], [], []
    for b in blur:
        x, y, w, h = b['box']
        x, y = max(0, min(x, W - 2)), max(0, min(y, H - 2))  # inside the picture, or FFmpeg stops
        w, h = max(2, min(w, W - x)), max(2, min(h, H - y))
        when = f"between(t,{b['s']},{b['e']})"
        boxes.append(f"drawbox=x={x}:y={y}:w={w}:h={h}:color=white:t=fill:enable='{when}'"); on.append(when)
    any_on = tree(on)
    vf = [f"[0:v]split[v][b];[b]boxblur=luma_radius=18:luma_power=3:chroma_radius=9:chroma_power=3:enable='{any_on}'[bl]",
          f"color=c=black:s={W}x{H}:r={info['fps']}:d={info['duration'] + 1:.3f},format=gray,{','.join(boxes)}[m]",
          f"[bl][m]alphamerge[blm];[v][blm]overlay=shortest=1:enable='{any_on}'[out]"]
    cur = 'out'
    (work / 'privacy_graph.txt').write_text(';'.join(vf))
    ffmpeg(['-i', video, '-/filter_complex', work / 'privacy_graph.txt', '-map', f'[{cur}]', '-map', '0:a?', '-c:v', 'libx264', '-crf', '16',
            '-preset', 'fast', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart', work / 'clean.mp4'], 'Blurring')
    print(f'OK privacy: {len(blur)} blurred in {work / "clean.mp4"}'); raise SystemExit
frames = work / 'privacy_frames'; frames.mkdir(exist_ok=True)
for old in frames.glob('*.jpg'): old.unlink()
scale = min(1.0, 1920 / info['width'])
ffmpeg(['-i', video, '-vf', f'fps=1,scale=iw*{scale}:-2', '-q:v', '3', 'privacy_frames/f%05d.jpg'], 'Taking stills for the privacy check', cwd=frames.parent)

PATTERNS = {
    'email': r'[\w.+-]+[\\ ]?@ ?[\w-]+(\.[\w-]+)+',  # OCR sometimes adds a stray \ or space by the @
    'phone': r'(?<![\w.])\+?\d[\d ()-]{7,}\d(?![\w.])',
    'street address': r'\b\d{1,5}\s+(?:[a-z]+\s){1,3}(?:road|rd|street|st|avenue|ave|lane|ln|drive|dr|boulevard|blvd|way|court|ct|close|'
                      r'crescent|place|pl|terrace|highway|hwy)\b.*',  # to the end of the line: the town, state and ZIP
    'postcode': r'\b[a-z]{1,2}\d[a-z\d]?\s?\d[a-z]{2}\b',  # UK
    'web address': r'(https?://|www\.)\S+|(?<![@\w.-])[\w-]+\.(com|co\.uk|org|net|io|ai|app|shop|online|[a-z]{2})(/\S*)?\b',
}
private = [w.strip() for w in args.words.split(',') if w.strip()]
for w in private:
    PATTERNS[f'private: {w}'] = re.escape(w)


def scan(path):
    env = {**os.environ, 'OMP_THREAD_LIMIT': '1'}
    p = subprocess.run([TESSERACT, path, '-', 'tsv'], capture_output=True, text=True, env=env)
    if p.returncode: stop(f'The text reader (Tesseract) failed, so private details on screen could not be checked. Run setup again.\n{p.stderr[-300:]}')
    out = p.stdout
    lines = {}
    for r in csv.DictReader(io.StringIO(out), delimiter='\t', quoting=csv.QUOTE_NONE):
        if r.get('level') == '5' and (r.get('text') or '').strip() and float(r['conf']) > 40:
            lines.setdefault((r['block_num'], r['par_num'], r['line_num']), []).append(r)
    hits = []
    for words in lines.values():
        text, spans = '', []
        for w in words:
            spans.append((len(text), len(text) + len(w['text']), w)); text += w['text'] + ' '
        for kind, pat in PATTERNS.items():
            for m in re.finditer(pat, text, re.I):
                inside = [w for s, e, w in spans if s < m.end() and e > m.start()]
                x0 = min(int(w['left']) for w in inside); y0 = min(int(w['top']) for w in inside)
                x1 = max(int(w['left']) + int(w['width']) for w in inside); y1 = max(int(w['top']) + int(w['height']) for w in inside)
                pad = 6
                hits.append({'kind': kind, 'text': m.group().strip(),
                             'box': [round((x0 - pad) / scale), round((y0 - pad) / scale), round((x1 - x0 + 2 * pad) / scale), round((y1 - y0 + 2 * pad) / scale)]})
    return hits


paths = sorted(frames.glob('f*.jpg'))
with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
    per_frame = list(pool.map(scan, paths))

events = []  # the same text in about the same place on following frames is one event
for i, hits in enumerate(per_frame):
    t = i  # frame i is at i seconds
    for h in hits:
        ev = next((e for e in events if e['kind'] == h['kind'] and t - e['last'] <= 3  # OCR reads the same text slightly differently
                   and abs(e['box'][0] - h['box'][0]) < 40 and abs(e['box'][1] - h['box'][1]) < 40), None)
        if ev:
            ev['last'] = t
            if len(h['text']) > len(ev['text']): ev['text'] = h['text']
            x0, y0 = min(ev['box'][0], h['box'][0]), min(ev['box'][1], h['box'][1])
            x1 = max(ev['box'][0] + ev['box'][2], h['box'][0] + h['box'][2]); y1 = max(ev['box'][1] + ev['box'][3], h['box'][1] + h['box'][3])
            ev['box'] = [x0, y0, x1 - x0, y1 - y0]
        else:
            events.append({**h, 'first': t, 'last': t, 'still': str(paths[i])})
import av, numpy as np
gray = {}
def patch(i, box):
    """The find's area in still i, in grey. Stills are cached: each is read once."""
    if i not in gray:
        with av.open(str(paths[i])) as c: gray[i] = next(c.decode(video=0)).to_ndarray(format='gray').astype(np.int16)
    x, y, w, h = (round(v * scale) for v in box)
    return gray[i][max(0, y):y + h, max(0, x):x + w]
same = lambda i, j, box: np.abs(patch(i, box) - patch(j, box)).mean() < 10

out = []
for n, e in enumerate(events, 1):
    # OCR can miss a still, so the blur runs for as long as that patch of screen looks the same as where it was read.
    # Always against that still, not the one next to it: a white form changes a little each second and would drift on.
    a, z = e['first'], e['last']
    while e['first'] > 0 and same(e['first'] - 1, a, e['box']): e['first'] -= 1
    while e['last'] < len(paths) - 1 and same(e['last'] + 1, z, e['box']): e['last'] += 1
    x, y, w, h = e['box']
    x, y = max(0, x), max(0, y)
    out.append({'id': n, 'kind': e['kind'], 'text': e['text'], 'blur': True,
                's': max(0, e['first'] - 1), 'e': min(info['duration'], e['last'] + 1),
                'box': [x, y, min(w, info['width'] - x), min(h, info['height'] - y)], 'still': e['still']})
save(work / 'privacy.json', {'video': str(video), 'found': out})
rows = [f'| {e["id"]} | {clock(e["s"])}–{clock(e["e"])} | {e["kind"]} | {e["text"]} | {e["still"]} |' for e in out]
(work / 'privacy_report.md').write_text('\n'.join([
    '# Privacy check', '', f'{len(paths)} stills read. {len(out)} private details found on screen.', '',
    'Only text is found. Look at the stills for faces, open tabs, notifications and other private things too.', '',
    f'The video is {info["width"]}x{info["height"]}. ' + (f'The stills are smaller ({scale:.3f} of its size): divide what you measure on a still by {scale:.3f} for a box in privacy.json.' if scale < 1 else 'The stills are the same size, so a box measured on a still is right as it is.'), '',
    '| # | When | What | Text | Still |', '| --- | --- | --- | --- | --- |', *rows, '']))
print(f'OK privacy: {len(paths)} stills read, {len(out)} finds. Report: {work / "privacy_report.md"}')

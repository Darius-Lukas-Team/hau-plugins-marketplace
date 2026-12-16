"""The graphics, drawn by HyperFrames (HTML in its own Chrome) on a see-through background. finish.py calls render().

Chrome only draws the seconds that have a graphic: the graphics are grouped into windows, packed back to back into one
ProRes 4444 file (work/motion/graphics.mov), and finish.py lays each window over the video at its own time. A
30-minute video with 40 graphics costs about as much as a 2-minute one.

Claude's own scenes (graphics.json "custom") are HyperFrames sub-compositions it writes for this video; see the
contract in references/graphics.md."""
import colorsys, hashlib, json, math, os, re, shutil
from fractions import Fraction
from pathlib import Path
from common import run, stop, ROOT, BIN, FFMPEG, FFPROBE

HF = ROOT / 'hf' / 'node_modules' / '.bin' / 'hyperframes'
TEMPLATE = Path(__file__).with_name('motion.html')
BUNDLED = {'Inter', 'Montserrat', 'Outfit', 'Nunito', 'Oswald', 'League Gothic', 'Archivo Black', 'Roboto', 'Open Sans', 'Lato',
           'Poppins', 'Playfair Display', 'EB Garamond', 'Space Mono', 'IBM Plex Mono', 'JetBrains Mono', 'Source Code Pro'}
os.environ.update({'PATH': f'{BIN}:{os.environ.get("PATH", "")}', 'HYPERFRAMES_CACHE_DIR': str(ROOT / 'hf-cache'),
                   'HYPERFRAMES_CONFIG_DIR': str(ROOT / 'hf-config'), 'HYPERFRAMES_NO_TELEMETRY': '1', 'DO_NOT_TRACK': '1',
                   'HYPERFRAMES_NO_UPDATE_CHECK': '1', 'HYPERFRAMES_SKIP_SKILLS': '1',
                   'HYPERFRAMES_FFMPEG_PATH': FFMPEG, 'HYPERFRAMES_FFPROBE_PATH': FFPROBE})


def rgb(hex_):
    h = hex_.lstrip('#'); return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def lum(hex_):
    return sum(c * k for c, k in zip(rgb(hex_), (0.2126, 0.7152, 0.0722))) / 255


def readable(hex_):
    """A dark brand colour lightened until it reads as text on video (a navy word disappears on a dark shirt)."""
    if lum(hex_) >= 0.35: return hex_
    h, l, sat = colorsys.rgb_to_hls(*(c / 255 for c in rgb(hex_)))  # same hue, lighter and vivid: navy becomes sky blue, not grey
    return '#' + ''.join(f'{round(c * 255):02X}' for c in colorsys.hls_to_rgb(h, 0.7, max(sat, 0.8) if sat > 0.15 else sat))


def colours(brand):
    accent = brand.get('accent', '#FFD400')
    on = '#111111' if lum(accent) > 0.6 else '#FFFFFF'  # text on the brand colour
    r, g, b = rgb(accent)
    hi = readable(accent)
    return {'accent': accent, 'on_accent': on, 'hi': hi, 'on_hi': '#111111' if lum(hi) > 0.45 else '#FFFFFF', 'text': brand.get('text', '#FFFFFF'),
            'accent_a1': f'rgba({r},{g},{b},0.80)', 'accent_a2': f'rgba({round(r * .7)},{round(g * .7)},{round(b * .7)},0.92)',
            'on_accent_a': 'rgba(17,17,17,.55)' if on == '#111111' else 'rgba(255,255,255,.7)'}


def fps_arg(fps):
    f = Fraction(fps).limit_denominator(1001)
    return str(f.numerator) if f.denominator == 1 else f'{f.numerator}/{f.denominator}'


def pack(items, fps, join=1.0, gap=0.5):
    """Windows of time that have graphics, packed back to back. Returns the windows [{s, e, at}] (s-e in the video,
    at: where it starts in graphics.mov) and the items with their times moved into the packed file."""
    frame = 1 / fps
    gap = math.ceil(gap * fps) / fps  # windows start on the frame grid, so graphics land on the video's frames
    spans = sorted((it['s'], it['e']) for it in items)
    wins = []
    for s, e in spans:
        s, e = math.floor(max(s, 0) / frame) * frame, math.ceil(e / frame) * frame
        if wins and s - wins[-1]['e'] < join: wins[-1]['e'] = max(wins[-1]['e'], e)
        else: wins.append({'s': s, 'e': e})
    at = 0.0
    for w in wins:
        w['at'] = round(at, 6); at += w['e'] - w['s'] + gap
    def move(t):
        w = next(w for w in wins if w['s'] - 1e-6 <= t <= w['e'] + 1e-6) if t >= wins[0]['s'] else wins[0]
        return round(t - w['s'] + w['at'], 4)
    out = []
    for it in items:
        it = json.loads(json.dumps(it))
        if it['kind'] == 'captions':
            for g in it['groups']:
                for w in g['words']: w['s'], w['e'] = move(w['s']), move(w['e'])
                g['s'], g['e'] = move(g['s']), move(g['e'])
        for p in it.get('items', []): p['s'] = move(p['s'])
        it['s'], it['e'] = move(it['s']), move(it['e'])
        out.append(it)
    return wins, out, round(at, 6)


EMOJI_FONT = ROOT / 'env' / 'fonts' / 'NotoColorEmoji.ttf'  # free to use in videos (OFL), unlike the Mac's own emoji


def font_css(brand, project, emoji=False):
    """The brand font: a file the member gave, else one HyperFrames ships by that name, else Inter. Noto Color Emoji
    only on the emoji, never in the text's list: there it would give spaces and digits its glyphs."""
    fonts = project / 'assets' / 'fonts'
    css = ''
    if emoji:
        if not EMOJI_FONT.exists(): stop('The emoji font is missing. Run the Video Engine setup again (it keeps what is there), then render again.')
        fonts.mkdir(parents=True, exist_ok=True); shutil.copy(EMOJI_FONT, fonts / EMOJI_FONT.name)
        css = f"@font-face {{ font-family: 'HAU Emoji'; src: url('assets/fonts/{EMOJI_FONT.name}'); }}\n.emoji {{ font-family: 'HAU Emoji'; }}\n"
    f = brand.get('font_file') and Path(brand['font_file']).expanduser()
    if f and f.exists():
        fonts.mkdir(parents=True, exist_ok=True); shutil.copy(f, fonts / f.name)
        return css + (f"@font-face {{ font-family: 'Brand'; src: url('assets/fonts/{f.name}'); font-weight: 100 900; }}\n"
                      "#root { font-family: 'Brand', 'Inter', sans-serif; }")
    name = brand.get('font', 'Inter')  # written out in the CSS, where HyperFrames looks for the fonts it ships
    return css + f"#root {{ font-family: '{name if name in BUNDLED else 'Inter'}', 'Inter', sans-serif; }}"


def draw(work, project, W, H, fps, items, duration, brand, layout, out):
    """Writes the HyperFrames project for these items (times already in the file being drawn) and renders it to out."""
    if not HF.exists(): stop('The graphics tools are missing. Run the Video Engine setup again (it keeps what is there), then render again.')
    if project.exists(): shutil.rmtree(project)
    (project / 'assets').mkdir(parents=True)
    face = font_css(brand, project, emoji=any(x['kind'] == 'emoji' for x in items))
    b = {**colours(brand), 'logo': None}
    if brand.get('logo'):
        logo = Path(brand['logo']).expanduser()
        shutil.copy(logo, project / 'assets' / f'logo{logo.suffix.lower()}'); b['logo'] = f'assets/logo{logo.suffix.lower()}'
    hosts = []
    for n, it in enumerate(x for x in items if x['kind'] == 'custom'):
        src = Path(work) / it['file']
        if not src.exists(): stop(f'The custom graphic {it["file"]} is missing in the work folder.')
        cid = re.search(r'data-composition-id="([^"]+)"', src.read_text())
        if not cid: stop(f'{it["file"]} has no data-composition-id: see references/graphics.md.')
        (project / 'compositions').mkdir(exist_ok=True); shutil.copy(src, project / 'compositions' / src.name)
        hosts.append(f'<div id="{cid.group(1)}-host-{n}" class="clip" data-composition-id="{cid.group(1)}" data-composition-src="compositions/{src.name}" '
                     f'data-start="{it["s"]}" data-duration="{round(it["e"] - it["s"], 4)}" data-track-index="{n + 1}" '
                     f'style="position:absolute;inset:0;width:{W}px;height:{H}px"></div>')
    data = {'W': W, 'H': H, 'duration': duration, 'brand': b, 'layout': layout, 'items': [x for x in items if x['kind'] != 'custom']}
    html = TEMPLATE.read_text().replace('/*DATA*/', 'window.HAU = ' + json.dumps(data, ensure_ascii=False).replace('</', '<\\/') + ';') \
        .replace('/*FONTFACE*/', face).replace('/*HOSTS*/', '\n'.join(hosts)) \
        .replace('/*ROOT*/', f'data-width="{W}" data-height="{H}" data-duration="{duration}" data-fps="{fps_arg(fps)}" style="width:{W}px;height:{H}px"')
    (project / 'index.html').write_text(html)
    run([HF, 'render', project, '--format', 'mov', '-o', out, '--fps', fps_arg(fps), '--quiet'], 'Drawing the graphics', cwd=project)
    if not out.exists(): stop('Drawing the graphics failed: HyperFrames made no file.')


def cached(project, *key):
    """The stamp for these inputs, and whether project already holds what they draw (the snapshot sheet drew it)."""
    stamp = hashlib.sha1(json.dumps([*key, TEMPLATE.read_text()], sort_keys=True, default=str).encode()).hexdigest()
    f = project / 'stamp.txt'
    return stamp, f.exists() and f.read_text() == stamp


def render(work, W, H, fps, items, brand, layout):
    """Draws every item into work/motion/graphics.mov. Returns (path, windows), or (None, []) when there's nothing to draw."""
    if not items: return None, []
    project = Path(work) / 'motion'
    out = project / 'graphics.mov'
    own = [hashlib.sha1((Path(work) / it['file']).read_bytes()).hexdigest() for it in items  # Claude's own scenes count too
           if it['kind'] == 'custom' and (Path(work) / it['file']).exists()]
    stamp, done = cached(project, W, H, fps, items, brand, layout, own)
    if done and out.exists(): return out, pack(items, fps)[0]
    wins, packed, duration = pack(items, fps)
    draw(work, project, W, H, fps, packed, duration, brand, layout, out)
    (project / 'stamp.txt').write_text(stamp)
    return out, wins


def stills(work, W, H, captions, brand, layout):
    """Captions on a long video: one still per state (each word highlighted in turn), drawn one per second, then listed
    with their times for FFmpeg's concat reader. Returns the list's path."""
    project = Path(work) / 'caption-stills'
    lst = project / 'stills.txt'
    stamp, done = cached(project, W, H, captions, brand, layout)
    if done and lst.exists(): return lst
    states = []  # (start, end, group, active word)
    for g in captions['groups']:
        ws = g['words']
        if captions.get('plain'): states.append((g['s'], g['e'], g, None)); continue
        for k, w in enumerate(ws):
            states.append((g['s'] if k == 0 else w['s'], ws[k + 1]['s'] if k + 1 < len(ws) else g['e'], g, k))
    groups = []  # state i is captured at second i + 1, its animations done by then
    for i, (s, e, g, k) in enumerate(states):
        t = i + 0.5
        groups.append({'s': t, 'e': t + 1, 'scrim': g['scrim'], 'x': g.get('x', 0.5), 'w': g.get('w', 0.86),
                       'words': [{'w': w['w'], 's': t + 0.1 if j == k else t + 1, 'e': t + 1} for j, w in enumerate(g['words'])]})
    out = project / 'captions.mov'
    draw(work, project, W, H, 1, [{**captions, 's': 0.5, 'e': len(states) + 0.5, 'groups': groups}], len(states) + 1, brand, layout, out)
    run([FFMPEG, '-v', 'error', '-i', out, '-vf', "select='gte(n,1)'", '-fps_mode', 'passthrough', '-frames:v', str(len(states)),
         '-pix_fmt', 'rgba', project / 's%05d.png'], 'Drawing the captions')
    run([FFMPEG, '-v', 'error', '-f', 'lavfi', '-i', f'color=black@0:s={W}x{H},format=rgba', '-frames:v', '1', project / 'blank.png'], 'Drawing the captions')
    out.unlink()
    rows, t = [], 0.0
    for i, (s, e, g, k) in enumerate(states):
        if s - t > 0.001: rows += ["file 'blank.png'", f'duration {s - t:.4f}']
        rows += [f"file 's{i + 1:05d}.png'", f'duration {e - s:.4f}']; t = e
    rows += ["file 'blank.png'", 'duration 1', "file 'blank.png'"]  # the last file is listed twice, or its duration is lost
    lst.write_text('\n'.join(rows) + '\n')
    (project / 'stamp.txt').write_text(stamp)
    return lst

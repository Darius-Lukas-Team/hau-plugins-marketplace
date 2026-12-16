"""Makes Review.html in the video's folder: one page in the member's brand to watch the latest version (and earlier
ones), see what the edit did (before and after, ums, pauses and retakes cut, details blurred, the quality check),
the snapshot sheet, the shorts with their hook scores, and titles and captions ready to copy. Open it with `open`.
Claude writes work/review.json first (every part optional):
  {"title": "Winter boiler checks", "status": "Final to review", "notion": "https://…",
   "copy": [{"label": "YouTube title", "text": "…"}, {"label": "Instagram caption", "text": "…"}],
   "shorts": {"pressure": {"hook": 8, "why": "Opens on the mistake everyone makes", "copy": [{"label": "TikTok", "text": "…"}]}},
   "broll": ["1:20, a close-up of the radiator key"], "history": ["V1, 10 Dec: first cut", "V2, 11 Dec: bigger captions"]}
Usage: python review.py --folder <Output>/<slug> [--brand brand.json]"""
import argparse, base64, html, re
from pathlib import Path
from urllib.parse import quote
from common import load, probe, clock

a = argparse.ArgumentParser(); a.add_argument('--folder', required=True); a.add_argument('--brand')
args = a.parse_args()
folder = Path(args.folder).resolve(); work = folder / 'work'
brand = load(args.brand) if args.brand else {}
meta = load(work / 'review.json') if (work / 'review.json').exists() else {}
e = lambda s: html.escape(str(s))
src = lambda p: quote(str(Path(p).relative_to(folder)))
plural = lambda k, one, many: f'{k} {one if k == 1 else many}'
accent = brand.get('accent', '#1F6FEB')
on = '#111' if sum(int(accent.lstrip('#')[i:i + 2], 16) * w for i, w in ((0, .299), (2, .587), (4, .114))) > 160 else '#fff'  # text on the brand colour

versions = sorted(folder.glob('* V*.mp4'), key=lambda p: int(re.search(r' V(\d+)\.mp4$', p.name)[1]) if re.search(r' V(\d+)\.mp4$', p.name) else 0)
if not versions: raise SystemExit(f'FAIL There is no finished version in {folder} yet.')
latest = versions[-1]; final_len = probe(latest)['duration']

chips, qc_chip = [], ''
if (work / 'montage.json').exists():
    m = load(work / 'montage.json')
    chips.append(f'{len(m["shots"])} shots' + (f', cut on the beat ({m["tempo"]:g} BPM)' if m.get('tempo') else ''))
elif (work / 'transcript.json').exists():
    raw = load(work / 'transcript.json')['duration']
    chips.append(f'{clock(raw).split(".")[0]} → {clock(final_len).split(".")[0]}')
if (work / 'cuts.json').exists():
    cuts = load(work / 'cuts.json')['removed']
    n = lambda r: sum(c['reason'] == r for c in cuts)
    ums = sum(len(c['text'].split()) for c in cuts if c['reason'] == 'filler')
    chips += [x for x in [f'{plural(ums, "um or uh", "ums and uhs")} out' if ums else '', f'{plural(n("silence"), "pause", "pauses")} tightened' if n('silence') else '',
                          f'{plural(n("retake"), "retake", "retakes")} out' if n('retake') else ''] if x]
if (work / 'privacy.json').exists():
    b = sum(1 for f in load(work / 'privacy.json')['found'] if f.get('blur'))
    if b: chips.append(f'{plural(b, "private detail", "private details")} blurred')
qc = latest.with_suffix('.qc.md')
if qc.exists():
    rows = re.findall(r'^\| (PASS|FLAG) \| (.+?) \| (.+?) \|$', qc.read_text(), re.M)
    flags = [r for r in rows if r[0] == 'FLAG']
    qc_chip = f'<span class="{"bad" if flags else "good"}">' + (f'Quality check: {len(flags)} to look at' if flags else 'Quality check passed') + '</span>'

copy_cards = lambda items: ''.join(
    f'<div class="copy"><div class="lbl">{e(c["label"])}<button onclick="cp(this)">Copy</button></div><p>{e(c["text"])}</p></div>' for c in items)
shorts = sorted((folder / 'shorts').glob('*.mp4')) if (folder / 'shorts').exists() else []
shorts = [s for s in shorts if not s.stem.endswith('(for posting)')]
smeta = meta.get('shorts', {})
shorts_html = ''.join(
    f'<figure><video src="{src(s)}#t=0.1" controls preload="metadata" playsinline></video>'
    f'<figcaption><b>{e(s.stem.replace("-", " ").capitalize())}</b>'
    + (f'<span class="hook" title="Hook score">{smeta[s.stem]["hook"]}/10</span>' if smeta.get(s.stem, {}).get('hook') else '')
    + (f'<small>{e(smeta[s.stem]["why"])}</small>' if smeta.get(s.stem, {}).get('why') else '')
    + f'</figcaption>{copy_cards(smeta.get(s.stem, {}).get("copy", []))}</figure>' for s in shorts)
logo = brand.get('logo')
page = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(meta.get("title", folder.name))}, review</title><style>
:root{{--a:{accent};--on:{on}}}*{{box-sizing:border-box}}body{{margin:0;font:16px/1.5 -apple-system,BlinkMacSystemFont,"Helvetica Neue",sans-serif;color:#1d1d1f;background:#f5f5f7}}
header{{background:#111;color:#fff;padding:28px 32px 24px;border-bottom:4px solid var(--a)}}header img{{height:44px;background:#fff;padding:6px 10px;border-radius:8px;float:right}}
h1{{margin:6px 0 10px;font-size:30px;letter-spacing:-.01em}}.status{{display:inline-block;background:var(--a);color:var(--on);border-radius:99px;padding:3px 12px;font-size:13px;font-weight:600}}
.chips .good{{background:#1a7f37}}.chips .bad{{background:#b42318}}.chips span{{display:inline-block;margin:6px 6px 0 0;padding:5px 12px;border-radius:99px;background:#262626;font-size:14px}}
main{{max-width:1100px;margin:0 auto;padding:24px 32px 60px}}section{{background:#fff;border-radius:16px;padding:22px 24px;margin:18px 0;box-shadow:0 1px 3px #0001}}
h2{{font-size:19px;margin:0 0 14px}}video{{width:100%;border-radius:10px;background:#000;max-height:70vh}}
.versions button{{margin:10px 8px 0 0;border:1px solid #ccc;background:#fff;border-radius:8px;padding:6px 14px;font:inherit;cursor:pointer}}
.versions button.on{{background:var(--a);border-color:var(--a);color:var(--on)}}img.sheet{{width:100%;border-radius:10px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:18px}}figure{{margin:0}}figure video{{background:#000;max-height:520px}}
figcaption{{margin:8px 0;display:flex;flex-wrap:wrap;gap:6px;align-items:center}}figcaption small{{width:100%;color:#666}}
.hook{{background:var(--a);color:var(--on);border-radius:6px;padding:1px 8px;font-size:13px;font-weight:700}}
.copy{{border:1px solid #e5e5e5;border-radius:10px;padding:10px 14px;margin:10px 0}}.copy p{{margin:6px 0 0;white-space:pre-wrap}}
.lbl{{font-size:13px;font-weight:600;color:#666;display:flex;justify-content:space-between}}.lbl button{{border:0;background:var(--a);color:var(--on);border-radius:6px;padding:2px 10px;cursor:pointer;font:inherit;font-size:12px}}
ul{{margin:0;padding-left:20px}}footer{{color:#777;font-size:13px;text-align:center}}a{{color:var(--a)}}</style></head><body>
<header>{f'<img src="data:image/png;base64,{base64.b64encode(Path(logo).read_bytes()).decode()}" alt="">' if logo and Path(logo).exists() else ''}
<span class="status">{e(meta.get("status", "Final to review"))}</span><h1>{e(meta.get("title", folder.name))}</h1>
<div class="chips">{"".join(f"<span>{e(c)}</span>" for c in chips)}{qc_chip}</div></header><main>
<section><h2 id="vt">{e(latest.stem)} · {clock(final_len).split(".")[0]}</h2><video id="v" src="{src(latest)}#t=0.1" controls preload="metadata" playsinline></video>
<div class="versions">{"".join(f'<button class="{"on" if v == latest else ""}" data-src="{src(v)}" data-name="{e(v.stem)}">{e(v.stem.rsplit(" ", 1)[-1])}</button>' for v in versions)}</div>
<p>Watch it, then tell Claude in the Code tab what to change ("bigger captions", "cut the bit about…"), or say <b>done</b>.</p></section>
{f'<section><h2>Titles and captions</h2>{copy_cards(meta["copy"])}</section>' if meta.get("copy") else ''}
{f'<section><h2>Shorts</h2><div class="grid">{shorts_html}</div></section>' if shorts else ''}
{f'<section><h2>Snapshot sheet</h2><img class="sheet" src="{src(work / "snapshot_sheet.png")}" alt="Stills of the captions and graphics"></section>' if (work / "snapshot_sheet.png").exists() else ''}
{f'<section><h2>Shots that would make it better</h2><ul>{"".join(f"<li>{e(b)}</li>" for b in meta["broll"])}</ul></section>' if meta.get("broll") else ''}
{f'<section><h2>History</h2><ul>{"".join(f"<li>{e(h)}</li>" for h in meta["history"])}</ul></section>' if meta.get("history") else ''}
<footer>Made with the Video Engine. Nothing has been posted or published, and the original footage is unchanged.
{f' <a href="{e(meta["notion"])}">Open in Notion</a>' if meta.get("notion") else ''}</footer></main>
<script>
document.querySelectorAll('.versions button').forEach(b=>b.onclick=()=>{{const v=document.getElementById('v');v.src=b.dataset.src;
document.getElementById('vt').textContent=b.dataset.name;document.querySelectorAll('.versions button').forEach(x=>x.classList.toggle('on',x===b));v.play()}});
function cp(b){{const t=b.closest('.copy').querySelector('p').innerText;const done=()=>{{b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1500)}};
if(navigator.clipboard)navigator.clipboard.writeText(t).then(done,()=>fb(t,done));else fb(t,done)}}
function fb(t,done){{const a=document.createElement('textarea');a.value=t;document.body.appendChild(a);a.select();document.execCommand('copy');a.remove();done()}}
</script></body></html>'''
(folder / 'Review.html').write_text(page)
print(f'OK review: {folder / "Review.html"} ({latest.name}, {len(versions)} versions, {len(shorts)} shorts)')

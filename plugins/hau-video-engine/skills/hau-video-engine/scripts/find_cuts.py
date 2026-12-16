"""Finds silences and filler words (um, uh) in transcript.json and writes cuts.json and cut_report.md.
Cuts Claude added by hand (retakes, private details) are kept when this runs again.
Usage: python find_cuts.py --work <folder> [--max-pause 0.4] [--keep-pause 0.15] [--keep-fillers]"""
import argparse, re
from pathlib import Path
from common import load, save, clock, stop

FILLERS = {'um', 'uh', 'uhm', 'umm', 'erm', 'er', 'ah', 'hmm', 'mm'}
a = argparse.ArgumentParser()
a.add_argument('--work', required=True)
a.add_argument('--max-pause', type=float, default=0.4, help='silences longer than this are shortened')
a.add_argument('--keep-pause', type=float, default=0.15, help='how much of a shortened silence stays')
a.add_argument('--keep-fillers', action='store_true')
args = a.parse_args()
work = Path(args.work)
t = load(work / 'transcript.json')
words, duration = t['words'], t['duration']
is_filler = lambda w: not args.keep_fillers and re.sub(r'[^a-z]', '', w['w'].lower()) in FILLERS
spoken = [w for w in words if not is_filler(w)]
half = args.keep_pause / 2
if not spoken: stop('The transcript has no words to keep, so there is nothing to cut around.')

auto = []
if spoken[0]['s'] > args.max_pause:
    auto.append({'s': 0, 'e': round(spoken[0]['s'] - half, 3), 'reason': 'silence at the start', 'text': ''})
for prev, nxt in zip(spoken, spoken[1:]):
    gap = nxt['s'] - prev['e']
    fillers = [w['w'] for w in words if is_filler(w) and prev['e'] <= w['s'] < nxt['s']]
    if gap > args.max_pause or (fillers and gap > args.keep_pause):
        auto.append({'s': round(prev['e'] + half, 3), 'e': round(nxt['s'] - half, 3),
                     'reason': 'filler' if fillers else 'silence', 'text': ' '.join(fillers)})
if duration - spoken[-1]['e'] > args.max_pause:
    auto.append({'s': round(spoken[-1]['e'] + 0.3, 3), 'e': round(duration, 3), 'reason': 'silence at the end', 'text': ''})

old = load(work / 'cuts.json')['removed'] if (work / 'cuts.json').exists() else []
by_hand = [c for c in old if c['reason'] not in ('silence', 'filler', 'silence at the start', 'silence at the end')]
removed = sorted(auto + by_hand, key=lambda c: c['s'])
save(work / 'cuts.json', {'max_pause': args.max_pause, 'keep_pause': args.keep_pause, 'removed': removed})

gone = lambda kind: [c for c in removed if c['reason'] == kind]
total, end = 0.0, 0.0
for c in removed:  # overlapping cuts count once
    total += max(0.0, c['e'] - max(c['s'], end)); end = max(end, c['e'])
around = lambda c: ' '.join([w['w'] for w in words if w['e'] <= c['s']][-4:]) + ' [✂] ' + ' '.join([w['w'] for w in words if w['s'] >= c['e']][:4])
rows = [f'| {clock(c["s"])} | {c["e"] - c["s"]:.1f}s | {c["reason"]} | {c["text"]} | …{around(c)}… |' for c in removed
        if c['reason'] not in ('silence', 'filler') or c['e'] - c['s'] > 1.5]
report = [f'# Cut list', '', f'Before: {clock(duration)}. After: about {clock(duration - total)}.', '',
          f'- {len(gone("filler"))} filler words (um, uh) removed',
          f'- {len(gone("silence"))} pauses longer than {args.max_pause}s shortened to {args.keep_pause}s',
          f'- {len(by_hand)} other cuts (retakes, private details)', '',
          'Every retake, plan cut and private detail is listed, and pauses or ums over 1.5 seconds; the short pauses and ums are counted above.', '',
          '| At | Length | Why | Words cut | Around it |', '| --- | --- | --- | --- | --- |', *rows, '']
(work / 'cut_report.md').write_text('\n'.join(report))
print(f'OK cuts: {len(removed)} cuts, {clock(duration)} -> about {clock(duration - total)}. Report: {work / "cut_report.md"}')

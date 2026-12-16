"""Word-level transcript of a video. Writes transcript.json (every word with its start and end) and
transcript.md (one line per sentence with its time, for reading) into the work folder.
Prints WARN lines when the sound looks too poor to edit from.
With --clean-sound it listens through the same clean-up render_cut.py --clean-sound uses, to see whether it helps.
Usage: python transcribe.py <video> --work <folder> [--names "Claude, Notion, Jane Smith"] [--language en] [--model small] [--clean-sound]"""
import argparse, time
from pathlib import Path
import numpy as np
from common import probe, save, clock, stop, run, keep_awake, FFMPEG, CLEAN_SOUND
keep_awake()

a = argparse.ArgumentParser()
a.add_argument('video'); a.add_argument('--work', required=True)
a.add_argument('--names', default='', help='names and brand words to spell right')
a.add_argument('--model', default='small')
a.add_argument('--language', help='the language spoken, e.g. en (default: detected)')
a.add_argument('--clean-sound', action='store_true')
args = a.parse_args()
work = Path(args.work); work.mkdir(parents=True, exist_ok=True)
info = probe(args.video)
if not info['audio']: stop('This video has no sound, so there is nothing to transcribe.')

from faster_whisper import WhisperModel
t = time.time()
model = WhisperModel(args.model, device='cpu', compute_type='int8')
fill = 'Um, uh, so, like.' if (args.language or 'en') == 'en' else ''  # in English, the "um" keeps fillers in the text
prompt = (f'Names: {args.names}. ' if args.names else '') + fill or None
audio = np.frombuffer(run([FFMPEG, '-v', 'error', '-i', args.video, '-vn', '-af', CLEAN_SOUND, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
                          'Cleaning the sound', binary=True).stdout, np.float32) if args.clean_sound else args.video
segments, meta = model.transcribe(audio, word_timestamps=True, initial_prompt=prompt, vad_filter=False, language=args.language)
words, lines = [], []
for s in segments:
    for i, w in enumerate(s.words or []):
        if i and not w.word.startswith(' ') and w.word.strip():  # ".com", "-minute": part of the word before
            words[-1].update(w=words[-1]['w'] + w.word.strip(), e=round(w.end, 3), p=min(words[-1]['p'], round(w.probability, 2)))
            continue
        words.append({'w': w.word.strip(), 's': round(w.start, 3), 'e': round(w.end, 3), 'p': round(w.probability, 2)})
    lines.append(f'[{clock(s.start)}–{clock(s.end)}] {s.text.strip()}')
if not words: stop('No speech found in this video. Is the microphone on, and is the sound in this file?')
save(work / 'transcript.json', {'source': str(Path(args.video).resolve()), 'language': meta.language,
                                'duration': info['duration'], 'words': words})
(work / 'transcript.md').write_text(f'# Transcript of {Path(args.video).name}\n\nLength {clock(info["duration"])}, language {meta.language}. '
                                    '\n\n' + '\n'.join(lines) + '\n')
unsure = [w['w'] for w in words if w['p'] < 0.5]
print(f'OK transcript: {len(words)} words, {len(lines)} lines, in {time.time() - t:.0f}s. {len(unsure)} unsure words: {", ".join(unsure[:15])}')
minutes = info['duration'] / 60
if info['duration'] > 5 and len(words) / minutes < 60:
    print(f'WARN bad audio: only {len(words)} words in {clock(info["duration"])}. The speech may be too quiet or noisy to understand.')
if len(unsure) > len(words) / 7:
    print(f'WARN bad audio: {len(unsure)} of {len(words)} words are unsure. The sound may be noisy, echoey or too quiet.')
if args.language and meta.language != args.language or meta.language_probability < 0.5:
    print(f'WARN bad audio: the language sounded like "{meta.language}" ({meta.language_probability:.0%} sure). The speech may be hard to hear.')

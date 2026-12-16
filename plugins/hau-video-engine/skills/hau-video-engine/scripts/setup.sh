#!/bin/bash
# Installs the Video Engine's tools in one folder (default ~/.hau-video-engine) with micromamba:
# no Homebrew, no sudo, nothing outside that folder. Safe to run again: it skips what's there.
# Prints one "OK <step>" or "FAIL <step>: <reason>" line per step; the last line is "READY" or "FAILED".
# The graphics are HyperFrames (Apache 2.0) at the versions in hf/package-lock.json, with its own Chrome in $R/hf-cache.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
R="${HAU_VE_HOME:-$HOME/.hau-video-engine}"
export MAMBA_ROOT_PREFIX="$R/mamba" CONDA_PKGS_DIRS="$R/mamba/pkgs" HF_HOME="$R/models" npm_config_cache="$R/npm-cache"
ENV="$R/env"; MM="$R/bin/micromamba"; LOG="$R/setup.log"
mkdir -p "$R"; : > "$LOG"
fail() { echo "FAIL $1: $2"; echo "FAILED (details in $LOG)"; exit 1; }

[ "$(uname)" = Darwin ] || fail "computer" "the Video Engine runs on a Mac for now"
case "$(uname -m)" in arm64) PLAT=osx-arm64;; x86_64) PLAT=osx-64;; *) fail "computer" "unknown chip $(uname -m)";; esac
free=$(df -g "$HOME" | awk 'NR==2{print $4}')
[ "$free" -ge 10 ] || fail "disk" "only ${free} GB free; the tools need about 3.5 GB and videos need room too"
echo "OK disk: ${free} GB free"

if [ ! -x "$MM" ]; then
  curl -fsSL "https://micro.mamba.pm/api/micromamba/$PLAT/latest" 2>>"$LOG" | tar -xj -C "$R" bin/micromamba 2>>"$LOG" || fail "installer" "couldn't download micromamba (check the internet connection)"
fi
echo "OK installer: micromamba $("$MM" --version)"

NODE='nodejs>=22.19,<25'
if [ ! -x "$ENV/bin/ffmpeg" ] || [ ! -x "$ENV/bin/tesseract" ]; then
  "$MM" create -y -q -p "$ENV" -c conda-forge ffmpeg tesseract font-ttf-noto-emoji "python=3.11" pip "$NODE" >>"$LOG" 2>&1 || fail "tools" "couldn't install FFmpeg, Tesseract, Python and Node"
fi
if [ ! -f "$ENV/fonts/NotoColorEmoji.ttf" ]; then  # the emoji in videos: free to use, unlike the Mac's own
  "$MM" install -y -q -p "$ENV" -c conda-forge font-ttf-noto-emoji >>"$LOG" 2>&1 || fail "tools" "couldn't install the emoji font"
fi
if [ ! -x "$ENV/bin/node" ]; then  # an install from before the graphics moved to HyperFrames
  "$MM" install -y -q -p "$ENV" -c conda-forge "$NODE" >>"$LOG" 2>&1 || fail "tools" "couldn't install Node"
fi
echo "OK tools: $("$ENV/bin/ffmpeg" -hide_banner -version | head -1 | cut -d' ' -f1-3), $("$ENV/bin/tesseract" --version 2>&1 | head -1), Node $("$ENV/bin/node" --version)"

if ! "$ENV/bin/python" -c "import faster_whisper" 2>/dev/null; then
  "$ENV/bin/python" -m pip install -q faster-whisper >>"$LOG" 2>&1 || fail "transcriber" "couldn't install Faster Whisper"
fi
"$ENV/bin/python" - >>"$LOG" 2>&1 <<'PY' || fail "transcriber" "couldn't download the speech model"
from faster_whisper import WhisperModel
WhisperModel("small", device="cpu", compute_type="int8")
PY
echo "OK transcriber: Faster Whisper with the 'small' speech model"

"$ENV/bin/ffmpeg" -hide_banner -filters 2>/dev/null | grep -q ' subtitles ' || fail "captions" "this FFmpeg can't draw captions"

# Graphics: HyperFrames draws them in its own Chrome. No telemetry or update checks; nothing outside $R.
export PATH="$ENV/bin:$PATH" HYPERFRAMES_CACHE_DIR="$R/hf-cache" HYPERFRAMES_CONFIG_DIR="$R/hf-config" HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1 HYPERFRAMES_NO_UPDATE_CHECK=1 HYPERFRAMES_SKIP_SKILLS=1
HF="$R/hf/node_modules/.bin/hyperframes"
if [ ! -x "$HF" ] || ! cmp -s "$HERE/hf/package-lock.json" "$R/hf/package-lock.json"; then
  mkdir -p "$R/hf" && cp "$HERE/hf/package.json" "$HERE/hf/package-lock.json" "$R/hf/"
  (cd "$R/hf" && npm ci --no-audit --no-fund --ignore-scripts) >>"$LOG" 2>&1 || fail "graphics" "couldn't install HyperFrames (check the internet connection)"
fi
"$HF" telemetry disable >>"$LOG" 2>&1
"$HF" browser ensure >>"$LOG" 2>&1 || fail "graphics" "couldn't download the Chrome that draws the graphics (check the internet connection)"
T="$R/hf-check"; rm -rf "$T"; mkdir -p "$T"
cat > "$T/index.html" <<'HTML'
<!doctype html><html><body style="margin:0;background:transparent">
<div id="root" data-composition-id="root" data-width="320" data-height="180" data-duration="1">
<div id="e" class="clip" data-start="0" data-duration="1" style="font:700 60px Inter;color:#fff">OK &#x1F525;</div></div>
<script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
<script>window.__timelines = {root: gsap.timeline({paused: true}).fromTo('#e', {opacity: 0}, {opacity: 1, duration: 0.5}, 0)};</script>
</body></html>
HTML
{ "$HF" render "$T" --format mov -o "$T/check.mov" --quiet >>"$LOG" 2>&1 && [ -s "$T/check.mov" ]; } || fail "graphics" "HyperFrames couldn't draw a test graphic"
rm -rf "$T"
echo "OK graphics: HyperFrames $(node -p "require('$R/hf/node_modules/hyperframes/package.json').version")"
echo "OK size: $(du -sh "$R" | cut -f1)"
echo "PYTHON $ENV/bin/python"
echo READY

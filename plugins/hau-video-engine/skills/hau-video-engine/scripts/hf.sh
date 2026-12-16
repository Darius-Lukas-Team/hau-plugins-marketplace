#!/bin/bash
# Runs the Video Engine's own HyperFrames (installed by setup.sh), offline: no telemetry, update checks or skills.
# Usage: bash hf.sh <command> [options], e.g. bash hf.sh check work/style, bash hf.sh measure face clip.mp4
R="${HAU_VE_HOME:-$HOME/.hau-video-engine}"
[ -x "$R/hf/node_modules/.bin/hyperframes" ] || { echo "FAIL HyperFrames isn't installed: run setup's step 3 again"; exit 1; }
export PATH="$R/env/bin:$PATH" HYPERFRAMES_CACHE_DIR="$R/hf-cache" HYPERFRAMES_CONFIG_DIR="$R/hf-config" \
  HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1 HYPERFRAMES_NO_UPDATE_CHECK=1 HYPERFRAMES_SKIP_SKILLS=1 \
  HYPERFRAMES_FFMPEG_PATH="$R/env/bin/ffmpeg" HYPERFRAMES_FFPROBE_PATH="$R/env/bin/ffprobe"
if [ "$1" = measure ]; then  # measure keeps its working files where it runs: in its own folder, not beside the member's files
  args=(); for a in "$@"; do [ "$a" != measure ] && [ -e "$a" ] && a="$(cd "$(dirname "$a")" && pwd)/$(basename "$a")"; args+=("$a"); done
  set -- "${args[@]}"; mkdir -p "$R/measure-work" && cd "$R/measure-work" || exit 1
fi
exec "$R/hf/node_modules/.bin/hyperframes" "$@"

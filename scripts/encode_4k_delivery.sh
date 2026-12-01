#!/usr/bin/env bash
# Two-pass HEVC encode of the 4K master into a ~90 MB file that plays in QuickTime.
set -euo pipefail
cd "$(dirname "$0")/.."
src=build/jiaru_sulian_meiyou_jieti_4k.mp4
out=build/jiaru_sulian_meiyou_jieti_4k_hevc.mp4
common=(-vf hqdn3d=2:2:8:8 -c:v libx265 -preset medium -b:v 3000k -tag:v hvc1 -pix_fmt yuv420p)
ffmpeg -loglevel error -y -i "$src" "${common[@]}" -x265-params pass=1:stats=/tmp/x265-4k.log:log-level=error -an -f mp4 /dev/null
ffmpeg -loglevel error -y -i "$src" "${common[@]}" -x265-params pass=2:stats=/tmp/x265-4k.log:log-level=error \
  -c:a aac -b:a 128k -movflags +faststart "$out"
ls -la "$out"

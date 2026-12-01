#!/usr/bin/env bash
# Two-pass encode of the master render into the web player's video + poster.
set -euo pipefail
cd "$(dirname "$0")/.."
src=build/jiaru_sulian_meiyou_jieti.mp4
out=web/public/video
mkdir -p "$out"
common=(-vf scale=1920:1080:flags=lanczos,hqdn3d=1.5:1.5:6:6 -c:v libx264 -preset slow -b:v 1450k -passlogfile /tmp/x264-web)
ffmpeg -loglevel error -y -i "$src" "${common[@]}" -pass 1 -an -f mp4 /dev/null
ffmpeg -loglevel error -y -i "$src" "${common[@]}" -pass 2 -pix_fmt yuv420p -c:a aac -b:a 128k \
  -movflags +faststart "$out/jiaru-sulian-meiyou-jieti.mp4"
ffmpeg -loglevel error -y -ss 6 -i "$src" -frames:v 1 -vf scale=1280:-1 -q:v 4 "$out/poster.jpg"
ls -la "$out"

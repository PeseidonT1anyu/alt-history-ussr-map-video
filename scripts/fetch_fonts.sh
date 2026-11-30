#!/usr/bin/env bash
# Noto Serif SC / Noto Sans SC (SIL Open Font License) used by the renderer.
set -euo pipefail
cd "$(dirname "$0")/../fonts" 2>/dev/null || { mkdir -p "$(dirname "$0")/../fonts"; cd "$(dirname "$0")/../fonts"; }
base=https://github.com/notofonts/noto-cjk/raw/main
for f in Serif/SubsetOTF/SC/NotoSerifSC-Bold.otf Serif/SubsetOTF/SC/NotoSerifSC-Regular.otf \
         Sans/SubsetOTF/SC/NotoSansSC-Regular.otf Sans/SubsetOTF/SC/NotoSansSC-Medium.otf; do
  [ -f "$(basename "$f")" ] || curl -fsSL -o "$(basename "$f")" "$base/$f"
done
echo "fonts ready"

#!/bin/bash
# Version folder of the current build: versions/<v>/ with the pak, the preview, README, CHANGELOG, a zip and SHA256SUMS.
set -euo pipefail
source "$(dirname "$0")/../config.sh"
cd "$W"
v="${1:?version, e.g. 0.1.0}"; out="versions/$v"
mkdir -p "$out"
cp build/Ragnarok.pak "$out/"
# pixels only: Blender may write local paths into the PNG text chunks
python3 -c 'import sys; from PIL import Image; Image.open(sys.argv[1]).save(sys.argv[2])' build/Preview.png "$out/Preview.png"
cp README.md "$out/README.md"
sed -i -e "s|versions/$v/||g" -e "/^## Build/,\$d" "$out/README.md"
sed -i -e :a -e '/^\n*$/{$d;N;ba' -e '}' "$out/README.md"
[ -f "$out/CHANGELOG.md" ] || { echo "write $out/CHANGELOG.md first" >&2; exit 1; }
cd "$out"; rm -f "Ragnarok-$v.zip"
zip -q "Ragnarok-$v.zip" Ragnarok.pak Preview.png README.md CHANGELOG.md
sha256sum Ragnarok.pak "Ragnarok-$v.zip" > SHA256SUMS
sha256sum -c SHA256SUMS; unzip -tq "Ragnarok-$v.zip"

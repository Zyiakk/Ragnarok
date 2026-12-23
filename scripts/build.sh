#!/bin/bash
# Builds build/Ragnarok.pak and copies it into the test instance's Mods/ (--no-deploy: not). Close the game first.
set -euo pipefail
source "$(dirname "$0")/../config.sh"
cd "$W"
MOD=Ragnarok
DEPLOY=1; [[ "${1:-}" == --no-deploy ]] && DEPLOY=0
if pgrep -f '[S]hipping\.exe' >/dev/null || pgrep -x TheKillingAntid >/dev/null; then
    echo "Close the game before running the editor." >&2; exit 1
fi
start=$(date +%s)
mkdir -p "$BUILD"
blender -b --factory-startup --threads 5 --python-exit-code 1 --python tools/blender/ragnarok.py >build/mesh.log 2>&1 || { tail -20 build/mesh.log; exit 1; }
blender -b --factory-startup --threads 2 --python-exit-code 1 --python tools/blender/check_winding.py >build/winding.log 2>&1 || { tail -20 build/winding.log; exit 1; }
python3 tools/scorch.py >build/scorch.log
python3 tools/hud_icon.py >build/hud.log
python3 -m unittest discover -s tests >build/unit.log 2>&1 || { tail -30 build/unit.log; exit 1; }
python3 assets/gen/gen_ragnarok.py
printf '92_ragnarok.json\n' >assets/ragnarok_manifest.txt
# only this mod's generated kit and cook outputs; the stand-ins outside Mod/Ragnarok stay
for dir in "${KIT:?}/Content/Mod/$MOD" "${COOKED_WIN:?}/Mod/$MOD"; do
    if [[ -d "$dir" ]]; then mv "$dir" "$(mktemp -d "$BUILD/prior.XXXXXXXX")/$MOD"; fi
done
rm -rf "$BUILD"/prior.*/ 2>/dev/null || true
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/import_mesh.py" >build/import.log 2>&1 || { tail -20 build/import.log; exit 1; }
grep -q 'EDTEST PASS Ragnarok' build/import.log || { grep -iE 'error|Traceback' build/import.log | head -20; exit 1; }
"$ALTUI_DEV/scripts/ue.sh" "$UPROJECT" -run=TKA_BPGen.BPGen -manifest="$W/assets/ragnarok_manifest.txt" \
  -fastexit -unattended -nullrhi -nosplash -stdout >build/bpgen.log 2>&1 || true
grep -q 'BPGEN manifest ok .*92_ragnarok.json' build/bpgen.log || { grep -iE 'error|BPGEN.*fail' build/bpgen.log | head -30; exit 1; }
# a node without exec wire compiles "fine" and reads as default (Pale Dragon 2026-12-23): never let one through
if grep -q 'was pruned' build/bpgen.log; then grep 'was pruned' build/bpgen.log | head -5; exit 1; fi
"$ALTUI_DEV/scripts/wincook.sh" -cookdir=Mod/$MOD | tee build/cook.log
(cd "$COOKED_WIN" && find "Mod/$MOD" -type f | sort) | while read -r f; do
    echo "\"$COOKED_WIN/$f\" \"../../../TheKillingAntidote/Content/$f\""
done >build/pak.rsp
rm -f "$BUILD/$MOD.pak"
"$UNREALPAK" "$BUILD/$MOD.pak" -create="$BUILD/pak.rsp" >build/pak.log 2>&1
# the loader row's struct comes from the Blueprint Loader's pak, AltUI's interface and row structs from AltUI.pak (never from
# ours): their files join the game's list for the import check (as DeadSk8)
FL="$BUILD/game_filelist_with_loader.txt"; cp "$GAME_PAK_FILELIST" "$FL"
for P in "$GAME/Content/Paks/~mods/TKA_BlueprintLoader.pak" "$GAME/Mods/AltUI.pak"; do
python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from pak11_extract import Pak; p = Pak(sys.argv[2])
print("\n".join((p.mount + f).replace("../../../", "").replace("//", "/") for f in p.files))' "$ALTUI_DEV/scripts" "$P" >> "$FL"; done
GAME_PAK_FILELIST="$FL" python3 "$TOOLS_DEV/scripts/verify_modpak.py" "$BUILD/$MOD.pak" >build/verify.log 2>&1 || { tail -20 build/verify.log; exit 1; }
grep 'VERIFY OK' build/verify.log
python3 scripts/verify_cooked.py "$BUILD/$MOD.pak"
python3 "$ALTUI_DEV/scripts/mod_ui_check.py" "$BUILD/$MOD.pak" | tail -3
if [[ $DEPLOY == 1 ]]; then
    rm -f "$GAME/Mods/$MOD.pak"; cp "$BUILD/$MOD.pak" "$GAME/Mods/$MOD.pak"
    echo "deployed $GAME/Mods/$MOD.pak"
fi
echo "RAGNAROK OK $(( $(date +%s) - start )) s"

#!/bin/sh
# Regenerate schematic and board, autoroute, check, and write the JLCPCB fab package to fab/.
# Usage: tools/build.sh [export]; "export" skips regeneration and routing, keeping edits made in KiCad.
# PASS_COUNTS="40 70" overrides the router pass counts tried in parallel.
set -eu
REPO=$(cd "$(dirname "$0")/.." && pwd)
CACHE=${XDG_CACHE_HOME:-$HOME/.cache}/gamo2_k28_clone
FREEROUTING_VERSION=2.4.1
JAR=$CACHE/freerouting-$FREEROUTING_VERSION.jar
mkdir -p "$CACHE/home"
cd "$REPO"

kicad() {
  docker run --rm -u "$(id -u):$(id -g)" -e HOME=/home/k -v "$CACHE/home":/home/k -v "$REPO":/w -w /w \
    kicad/kicad:10.0 sh -c 'mkdir -p ~/.config/kicad/10.0 && for t in sym fp; do
      [ -f ~/.config/kicad/10.0/$t-lib-table ] || cp /usr/share/kicad/template/$t-lib-table ~/.config/kicad/10.0/; done
      cd tools && PYTHONPATH=/w/tools "$@"' sh "$@"
}

if [ "${1:-}" != export ]; then
[ -f "$JAR" ] || curl -sSfL -o "$JAR" \
  "https://github.com/freerouting/freerouting/releases/download/v$FREEROUTING_VERSION/freerouting-$FREEROUTING_VERSION.jar"

kicad python3 gen_sch.py ../gamo2_k28_clone.kicad_sch
kicad python3 gen_pcb.py ../gamo2_k28_clone.kicad_pcb
kicad python3 route.py ../gamo2_k28_clone.kicad_pcb export /w/fab/board.dsn

# Freerouting is deterministic per input and uses one core: route several pass counts side by side,
# import each into its own copy, and keep the copy with the fewest DRC errors.
for passes in ${PASS_COUNTS:-40 70 100 150}; do
  (
    mkdir -p "fab/try-$passes"
    cp gamo2_k28_clone.kicad_pcb gamo2_k28_clone.kicad_pro fp-lib-table "fab/try-$passes/"
    mise exec -- java -Djava.awt.headless=true -jar "$JAR" -de fab/board.dsn -do "fab/try-$passes/board.ses" \
      -mp "$passes" -mt 1 --router.automatic_neckdown=false --gui.enabled=false > "fab/try-$passes/route.log" 2>&1
    kicad python3 route.py "/w/fab/try-$passes/gamo2_k28_clone.kicad_pcb" import "/w/fab/try-$passes/board.ses"
    kicad kicad-cli pcb drc -o "/w/fab/try-$passes/drc.txt" "/w/fab/try-$passes/gamo2_k28_clone.kicad_pcb" >/dev/null
  ) &
done
wait
best=$(for drc in fab/try-*/drc.txt; do echo "$(grep -c '; error' "$drc") ${drc%/drc.txt}"; done | sort -n | head -1)
echo "routing: kept ${best#* } with ${best%% *} DRC errors"
cp "${best#* }/gamo2_k28_clone.kicad_pcb" gamo2_k28_clone.kicad_pcb
rm -rf fab/board.dsn fab/try-*
fi

# A board saved from KiCad keeps the pour as last filled, which can overlap tracks routed since.
kicad python3 -c 'import pcbnew; b = pcbnew.LoadBoard("../gamo2_k28_clone.kicad_pcb")
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard("../gamo2_k28_clone.kicad_pcb", b)'
kicad kicad-cli sch erc -o /w/fab/erc.txt ../gamo2_k28_clone.kicad_sch
kicad kicad-cli pcb drc --schematic-parity -o /w/fab/drc.txt ../gamo2_k28_clone.kicad_pcb

rm -rf fab/gerbers && mkdir -p fab/gerbers
kicad kicad-cli pcb export gerbers --no-protel-ext -o /w/fab/gerbers/ \
  -l F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts ../gamo2_k28_clone.kicad_pcb
kicad kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format gerberx2 \
  -o /w/fab/gerbers/ ../gamo2_k28_clone.kicad_pcb
kicad python3 jlc_files.py ../gamo2_k28_clone.kicad_pcb /w/fab
rm -f fab/gerbers.zip
(cd fab/gerbers && zip -q ../gerbers.zip ./*)
grep -E '^\[' fab/drc.txt | cut -d: -f1 | sort | uniq -c || echo "DRC clean"

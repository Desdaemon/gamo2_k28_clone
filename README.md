# Gamo2 K28 Clone

A 28-key rhythm-game pad: RP2040 on board, hot-swap MX switches, USB-C, and a low-profile 4° printed case.
The PCB arrives fully assembled from JLCPCB — no soldering.

Not affiliated with Gamo2 in any way.

## What to buy

| Part | Qty | Notes |
|---|---|---|
| Assembled PCB | 2 minimum | Order from `fab/`, below |
| MX switches | 28 | Any 3-pin or 5-pin MX |
| Keycaps | 24 × 1u, 4 × 3u | |
| Plate-mount 3u stabilizers | 4 | Clip into the plate. Standard Cherry stabilizers have no 3u size; check the listing says 3u |
| M2 self-tapping screws, 5 mm | 6 | PCB to case standoffs |
| Rubber feet | 4 | |

## Order the PCB

Upload to JLCPCB:

1. `fab/gerbers.zip` — 2 layers, 1.6 mm, any colour.
2. Turn on **PCB Assembly**: Economic, **bottom side**, quantity 2 or more.
3. BOM: `fab/bom.csv`. Pick and place: `fab/cpl.csv`.
4. In the placement preview, check pin 1 of U1 (RP2040), J1 (USB-C), the diodes, and the hot-swap sockets.
   Rotate any part that sits wrong before you pay.

The hot-swap socket is LCSC C41430893, a Kailh CPG151101S11 clone — the Kailh part is out of stock.

## Print the case

| File | Notes |
|---|---|
| `case/k28_tray.stl` | 236 × 83 mm: needs a 256 mm bed |
| `case/k28_plate.stl` | 1.5 mm plate, print flat |

PETG or PLA, 3 walls, 20 % infill. Any print service takes these files as-is.

Assembly, in order: clip the stabilizers into the plate, push the switches through the plate, seat the switches into
the PCB sockets, then screw the PCB into the tray through the six round holes in the plate.

`case/k28_case.scad` is the source. To change the tilt or heights, edit the values at its top and re-export:

```sh
openscad -D 'part="tray"' -o case/k28_tray.stl case/k28_case.scad
openscad -D 'part="plate"' -o case/k28_plate.stl case/k28_case.scad
```

The `case/*_0_2mm.dxf` files are the earlier laser-cut sandwich case; they do not fit the assembled PCB's bottom-side parts.

## Firmware

QMK keyboard definition: `firmware/gamo2_k28_clone`. Copy it into a QMK checkout and build:

```sh
cp -r firmware/gamo2_k28_clone ~/qmk_firmware/keyboards/
qmk compile -kb gamo2_k28_clone -km default
```

To flash, push a paperclip into the **BOOT** pinhole under the case while you plug in the USB cable.
A drive named `RPI-RP2` appears; copy the `.uf2` onto it. On a flashed board, holding the top-left key while
plugging in does the same.

The **RESET** pinhole restarts the board; pressing it twice within half a second also opens `RPI-RP2`.

TODO:
- Compile and flash once: the definition has not been built yet.
- Replace the placeholder USB IDs (`0xFEED` / `0x2828`) in `keyboard.json`.
- Replace the placeholder QWERTY keymap in `keymaps/default/keymap.json` with your game bindings.
- If the board sometimes fails to enumerate from cold, lengthen the crystal start-up delay: its 20 pF / 80 Ω crystal starts slower than the RP2040 reference part.
- Keep `matrix_pins` in `keyboard.json` in step with `COLUMN_GPIOS` / `ROW_GPIOS` in `tools/circuit.py`.

## Regenerate the design

`tools/circuit.py` is the netlist. `tools/build.sh` rebuilds the schematic and PCB from it, autoroutes with
Freerouting, runs ERC and DRC, and rewrites everything in `fab/`. Needs Docker and [mise](https://mise.jdx.dev).

```sh
tools/build.sh                     # routes four variants in parallel, keeps the cleanest
PASS_COUNTS="70 150" tools/build.sh  # try other router pass counts
```

A full run overwrites `gamo2_k28_clone.kicad_sch` and `gamo2_k28_clone.kicad_pcb`, discarding edits made in KiCad.
After you route or move anything by hand, rebuild only the fab package:

```sh
tools/build.sh export
``` Check `fab/drc.txt` and `fab/erc.txt` after every run.

Footprints in `footprints/marbastlib-mx.pretty` are from [ebastler/marbastlib](https://github.com/ebastler/marbastlib), CERN-OHL-P-2.0.

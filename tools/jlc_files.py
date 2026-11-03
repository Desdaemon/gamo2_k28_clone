"""Write JLCPCB's BOM and pick-and-place CSVs from the circuit and the routed board."""
import csv
import sys
from collections import defaultdict
from pathlib import Path

import pcbnew

from circuit import MX, build_parts

# Degrees added after the bottom-side mirror where JLCPCB's model zero differs (JLCKicadTools' cpl_rotations_db.csv).
JLC_ROTATION_FIX = {
    "SOT-223-3_TabPin2": 180,
    "SOT-23-6": -90,
    "SOIC-8_5.3x5.3mm_P1.27mm": 270,
}
SOCKET_FOOTPRINT = MX.split(":")[1]


def write_bom(path):
    groups = defaultdict(list)
    for part in build_parts():
        if part.lcsc:
            groups[(part.value, part.footprint.split(":")[1], part.lcsc, part.mpn)].append(part.ref)
    with open(path, "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (value, footprint, lcsc, mpn), refs in sorted(groups.items(), key=lambda g: g[1][0]):
            writer.writerow([f"{value} {mpn}" if value != mpn else value, ",".join(refs), footprint, lcsc])


def placement_centre(footprint):
    """The hot-swap footprint's origin is the switch; JLCPCB places the socket by its own pads."""
    if str(footprint.GetFPID().GetLibItemName()) != SOCKET_FOOTPRINT:
        return footprint.GetPosition()
    pads = pcbnew.BOX2I()
    for pad in footprint.Pads():
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
            pads.Merge(pad.GetBoundingBox())
    return pads.Centre()


def jlc_rotation(footprint):
    rotation = footprint.GetOrientationDegrees()
    if footprint.IsFlipped():
        rotation = 180 - rotation
    return (rotation + JLC_ROTATION_FIX.get(str(footprint.GetFPID().GetLibItemName()), 0)) % 360


def write_placements(board_path, path):
    assembled = {part.ref for part in build_parts() if part.lcsc}
    footprints = [f for f in pcbnew.LoadBoard(board_path).GetFootprints() if f.GetReference() in assembled]
    with open(path, "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for footprint in sorted(footprints, key=lambda f: f.GetReference()):
            centre = placement_centre(footprint)
            writer.writerow([footprint.GetReference(), f"{pcbnew.ToMM(centre.x):.4f}mm", f"{-pcbnew.ToMM(centre.y):.4f}mm",
                             "Bottom" if footprint.IsFlipped() else "Top", f"{jlc_rotation(footprint):.0f}"])


if __name__ == "__main__":
    board, out_dir = sys.argv[1], Path(sys.argv[2])
    write_bom(out_dir / "bom.csv")
    write_placements(board, out_dir / "cpl.csv")

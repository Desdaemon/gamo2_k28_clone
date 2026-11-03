"""Place every footprint of the circuit on a fresh board (pcbnew, inside the KiCad container)."""
import sys
from collections import defaultdict
from pathlib import Path

import pcbnew

from circuit import SWITCH_MATRIX, THREE_U_SWITCHES, build_parts
from gen_sch import pin_names, stable_uuid

STOCK = "/usr/share/kicad/footprints"
LOCAL = Path(__file__).resolve().parent.parent / "footprints"
BOARD_LEFT, BOARD_TOP, BOARD_RIGHT, BOARD_BOTTOM = 33.3375, 59.53125, 261.9375, 135.73125

# Switch centres from the original layout, matching the plate cut-outs.
LEFT_COLUMNS = (42.8625, 61.9125, 80.9625, 100.0125)
RIGHT_COLUMNS = (195.2625, 214.3125, 233.3625, 252.4125)
ROWS = (69.05625, 88.10625, 107.15625, 126.20625)
SWITCH_CENTERS = {
    1: (LEFT_COLUMNS[0], ROWS[0]), 2: (80.9625, ROWS[0]), 3: (214.3125, ROWS[0]), 4: (RIGHT_COLUMNS[3], ROWS[0]),
    **{5 + i: ((LEFT_COLUMNS + RIGHT_COLUMNS)[i], ROWS[1]) for i in range(8)},
    **{13 + i: ((LEFT_COLUMNS + RIGHT_COLUMNS)[i], ROWS[2]) for i in range(8)},
    21: (LEFT_COLUMNS[0], ROWS[3]), 22: (LEFT_COLUMNS[1], ROWS[3]), 23: (LEFT_COLUMNS[2], ROWS[3]),
    24: (119.0625, ROWS[3]), 25: (176.2125, ROWS[3]),
    26: (RIGHT_COLUMNS[1], ROWS[3]), 27: (RIGHT_COLUMNS[2], ROWS[3]), 28: (RIGHT_COLUMNS[3], ROWS[3]),
}

MCU_X, MCU_Y = 147.6375, 84.0

# Bottom-side placements around the MCU: ref -> (x, y, degrees).
CLUSTER = {
    "U1": (MCU_X, MCU_Y, 0),
    "J1": (MCU_X, BOARD_TOP + 3.7, 180),
    "U4": (MCU_X, 71.6, 90),
    "R3": (MCU_X, 75.4, 270), "R4": (MCU_X - 2.0, 75.4, 270),
    "R1": (MCU_X - 6.5, 67.0, 90), "R2": (MCU_X + 6.5, 67.0, 90),
    "U3": (130.0, 70.0, 0), "C1": (124.5, 75.5, 90), "C2": (135.5, 75.5, 90),
    "U2": (MCU_X + 12.0, 78.0, 90),
    "Y1": (MCU_X + 3.0, MCU_Y + 10.5, 0), "C5": (MCU_X - 0.4, MCU_Y + 10.5, 90), "C6": (MCU_X + 6.4, MCU_Y + 10.5, 90),
    "R5": (MCU_X + 3.0, MCU_Y + 7.5, 0),
    "R6": (MCU_X + 12.0, 86.0, 0), "SW29": (MCU_X + 16.0, 94.0, 0),
    "R7": (MCU_X - 8.0, 94.0, 90), "SW30": (MCU_X - 14.0, 94.0, 0),
}

# Decoupling capacitor -> RP2040 pin it serves; the flash cap sits by the flash.
DECOUPLING = {"C3": "44", "C4": "45", "C7": "23", "C8": "50", "C9": "1", "C10": "10", "C11": "22",
              "C12": "33", "C13": "42", "C14": "49", "C15": "48", "C16": "43"}
CLUSTER["C17"] = (MCU_X + 12.0, 71.5, 0)
# South-edge cap positions (x relative to MCU_X): DVDD's cap west of its pin, IOVDD's under its pin, so neither
# escape crosses the crystal pins 20 and 21.
SOUTH_CAPS = {"C7": -2.0, "C11": -0.4}
# North-edge x span (relative to MCU_X) kept free of caps for the USB pair from R3/R4 to pins 46/47.
USB_CHANNEL = (-2.6, 0.5)

MOUNTING_HOLES = [(52.3875, 78.58125), (90.4875, 116.68125), (204.7875, 116.68125), (242.8875, 78.58125),
                  (128.5875, 108.0), (166.6875, 108.0)]


def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def load_footprint(lib_id):
    lib, name = lib_id.split(":")
    root = LOCAL if (LOCAL / f"{lib}.pretty").is_dir() else STOCK
    footprint = pcbnew.FootprintLoad(f"{root}/{lib}.pretty", name)
    footprint.SetFPID(pcbnew.LIB_ID(lib, name))
    return footprint


def place(footprint, x, y, degrees=0, bottom=True):
    footprint.SetPosition(mm(x, y))
    footprint.SetOrientationDegrees(degrees)
    if bottom:
        footprint.SetLayerAndFlip(pcbnew.B_Cu)


def spread_decoupling(board, footprints):
    """Put each cap outside the QFN edge facing its pin, power pad inward, nudged apart along that edge."""
    mcu = footprints["U1"]
    pads = {pad.GetNumber(): pad for pad in mcu.Pads()}
    by_side = defaultdict(list)
    for ref, pin in DECOUPLING.items():
        pos = pads[pin].GetPosition()
        dx, dy = pcbnew.ToMM(pos.x) - MCU_X, pcbnew.ToMM(pos.y) - MCU_Y
        side = ("E" if dx > 0 else "W") if abs(dx) > abs(dy) else ("S" if dy > 0 else "N")
        along = dy if side in "EW" else dx
        by_side[side].append([along, ref])
    for side, entries in by_side.items():
        entries.sort()
        channel_left, channel_right = USB_CHANNEL if side == "N" else (-float("inf"), -float("inf"))
        split = (channel_left + channel_right) / 2 if side == "N" else -float("inf")
        left = [entry for entry in entries if entry[0] < split]
        right = [entry for entry in entries if entry[0] >= split]
        for index in reversed(range(len(left))):
            limit = left[index + 1][0] - 1.6 if index + 1 < len(left) else channel_left - 0.8
            left[index][0] = min(left[index][0], limit)
        for index, entry in enumerate(right):
            floor = right[index - 1][0] + 1.6 if index else channel_right + 0.8
            entry[0] = max(entry[0], floor)
        for entry in entries:
            entry[0] = SOUTH_CAPS.get(entry[1], entry[0])
        for along, ref in entries:
            offset = 7.5 if side == "N" else 7.0
            x, y = {"E": (MCU_X + offset, MCU_Y + along), "W": (MCU_X - offset, MCU_Y + along),
                    "S": (MCU_X + along, MCU_Y + offset), "N": (MCU_X + along, MCU_Y - offset)}[side]
            place(footprints[ref], x, y, {"E": 180, "W": 0, "N": 90, "S": 270}[side])


def add_outline(board):
    corners = [(BOARD_LEFT, BOARD_TOP), (BOARD_RIGHT, BOARD_TOP), (BOARD_RIGHT, BOARD_BOTTOM), (BOARD_LEFT, BOARD_BOTTOM)]
    for start, end in zip(corners, corners[1:] + corners[:1]):
        edge = pcbnew.PCB_SHAPE(board)
        edge.SetShape(pcbnew.SHAPE_T_SEGMENT)
        edge.SetStart(mm(*start))
        edge.SetEnd(mm(*end))
        edge.SetLayer(pcbnew.Edge_Cuts)
        edge.SetWidth(pcbnew.FromMM(0.1))
        board.Add(edge)


def add_stabilizer_holes(board):
    for index, number in enumerate(sorted(THREE_U_SWITCHES)):
        x, y = SWITCH_CENTERS[number]
        wire_hole_fits = y + 8.255 + 2 < BOARD_BOTTOM
        stab = load_footprint("marbastlib-mx:STAB_MX_3u" if wire_hole_fits else "gamo2_k28_clone:STAB_MX_3u_TopHolesOnly")
        stab.SetReference(f"ST{index + 1}")
        stab.Reference().SetVisible(False)
        stab.SetBoardOnly(True)
        stab.SetAttributes(stab.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        place(stab, x, y, bottom=False)
        board.Add(stab)


# Links the autorouter keeps losing in the QFN and USB-C pad fields: from, to (None: end at the last waypoint),
# then waypoints as offsets from the start pad, where "via" switches between bottom and front at the previous point.
DIRECT_LINKS = [
    (("U1", "23"), ("C7", "1"), [(0, 1.0)]),
    (("U1", "22"), ("C11", "1"), [(0, 1.0)]),
    (("U1", "19"), ("U1", "57"), []),
    # VREG_VOUT sits beside USB D-: leave the pad row straight up before turning to the cap.
    (("U1", "45"), ("C4", "1"), [(0, -1.0)]),
    (("U1", "50"), ("C8", "1"), [(0, -1.0)]),
    # DVDD on the north edge to DVDD on the south edge: inside the pad ring, then under the package on the front.
    (("U1", "50"), ("C7", "1"), [(0, 1.09), "via", (-0.2, 5.64), (-1.84, 8.74), "via"]),
    # VREG_VOUT to that bridge: off pin 45's escape, across on the front to the bridge's first via.
    (("U1", "45"), None, [(0, -1.0), (-0.8, -2.29), "via", (2.0, 1.09)]),
    (("J1", "A1"), ("J1", "SH"), []),
    (("J1", "A12"), ("J1", "SH"), []),
]


def add_locked_track(board, start, end, layer, net):
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(start)
    track.SetEnd(end)
    track.SetWidth(pcbnew.FromMM(0.2))  # QFN pad width, so neighbouring escapes at 0.4 mm pitch keep 0.2 mm apart
    track.SetLayer(layer)
    track.SetNet(net)
    track.SetLocked(True)
    board.Add(track)


def add_direct_links(board, footprints):
    for (ref_a, pin_a), target, waypoints in DIRECT_LINKS:
        start = footprints[ref_a].FindPadByNumber(pin_a)
        layer, point, net = pcbnew.B_Cu, start.GetPosition(), start.GetNet()
        for waypoint in waypoints:
            if waypoint == "via":
                via = pcbnew.PCB_VIA(board)
                via.SetPosition(point)
                via.SetWidth(pcbnew.FromMM(0.6))
                via.SetDrill(pcbnew.FromMM(0.3))
                via.SetNet(net)
                via.SetLocked(True)
                board.Add(via)
                layer = pcbnew.F_Cu if layer == pcbnew.B_Cu else pcbnew.B_Cu
                continue
            following = start.GetPosition() + mm(*waypoint)
            add_locked_track(board, point, following, layer, net)
            point = following
        if target is None:
            continue
        ref_b, pin_b = target
        candidates = [pad for pad in footprints[ref_b].Pads() if pad.GetNumber() == pin_b]
        end = min(candidates, key=lambda pad: (pad.GetPosition() - point).EuclideanNorm())
        end_position = end.GetPosition()
        if ref_a == ref_b == "U1":
            end_position = pcbnew.VECTOR2I(point.x, end_position.y + end.GetSize().y // 2)
        add_locked_track(board, point, end_position, layer, net)


def add_ground_vias(board, ground):
    """Tie each bottom-side SMD ground pad to the front pour, beyond the pad's outer end."""
    for footprint in board.GetFootprints():
        if not footprint.IsFlipped() or footprint.GetReference() in ("U1", "J1"):
            continue
        centre = footprint.GetPosition()
        for pad in footprint.Pads():
            if pad.GetNetname() != "/GND" or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            position = pad.GetPosition()
            dx, dy = pcbnew.ToMM(position.x - centre.x), pcbnew.ToMM(position.y - centre.y)
            length = (dx * dx + dy * dy) ** 0.5 or 1.0
            reach = pcbnew.ToMM(max(pad.GetSize().x, pad.GetSize().y)) / 2 + 0.55
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(mm(pcbnew.ToMM(position.x) + dx / length * reach, pcbnew.ToMM(position.y) + dy / length * reach))
            via.SetWidth(pcbnew.FromMM(0.6))
            via.SetDrill(pcbnew.FromMM(0.3))
            via.SetNet(ground)
            board.Add(via)
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(position)
            track.SetEnd(via.GetPosition())
            track.SetWidth(pcbnew.FromMM(0.25))
            track.SetLayer(pcbnew.B_Cu)
            track.SetNet(ground)
            board.Add(track)


def add_ground_pours(board, ground):
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone = pcbnew.ZONE(board)
        zone.SetLayer(layer)
        zone.SetNet(ground)
        zone.SetLocalClearance(pcbnew.FromMM(0.3))
        zone.SetMinThickness(pcbnew.FromMM(0.25))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        outline = zone.Outline()
        outline.NewOutline()
        for x, y in ((BOARD_LEFT, BOARD_TOP), (BOARD_RIGHT, BOARD_TOP), (BOARD_RIGHT, BOARD_BOTTOM), (BOARD_LEFT, BOARD_BOTTOM)):
            outline.Append(mm(x, y))
        board.Add(zone)


def main(out_path):
    board = pcbnew.NewBoard(out_path)
    parts = build_parts()
    nets = {}
    for part in parts:
        for net in part.pin_nets.values():
            if net not in nets:
                nets[net] = pcbnew.NETINFO_ITEM(board, f"/{net}")
                board.Add(nets[net])
    footprints = {}
    for part in parts:
        footprint = load_footprint(part.footprint)
        footprint.SetReference(part.ref)
        footprint.SetValue(part.value)
        footprint.SetPath(pcbnew.KIID_PATH(f"/{stable_uuid('symbol', part.ref)}"))
        if part.lcsc:
            footprint.SetField("LCSC", part.lcsc)
            footprint.SetField("MPN", part.mpn)
            for name in ("LCSC", "MPN"):
                footprint.GetField(name).SetVisible(False)
        names = pin_names(part.lib_id)
        for pad in footprint.Pads():
            number = pad.GetNumber()
            if number in part.pin_nets:
                pad.SetNet(nets[part.pin_nets[number]])
            elif number in names:
                unused = pcbnew.NETINFO_ITEM(board, f"unconnected-({part.ref}-{names[number]}-Pad{number})")
                board.Add(unused)
                pad.SetNet(unused)
        if part.ref == "U1":
            for pad in footprint.Pads():
                if pad.GetNumber() != "57":
                    continue
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        if part.ref[0] in "CRY":
            # Too dense around the MCU for readable labels; the fab layer keeps the reference.
            footprint.Reference().SetVisible(False)
        footprints[part.ref] = footprint
        board.Add(footprint)

    for number in SWITCH_MATRIX:
        x, y = SWITCH_CENTERS[number]
        place(footprints[f"SW{number}"], x, y)
        place(footprints[f"D{number}"], x, y + 5.6, 180)
    for ref, (x, y, degrees) in CLUSTER.items():
        place(footprints[ref], x, y, degrees)
    spread_decoupling(board, footprints)
    for index, (x, y) in enumerate(MOUNTING_HOLES):
        hole = footprints[f"H{index + 1}"]
        hole.SetAttributes(hole.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        place(hole, x, y, bottom=False)

    add_outline(board)
    add_stabilizer_holes(board)
    add_direct_links(board, footprints)
    add_ground_vias(board, nets["GND"])
    pcbnew.SaveBoard(out_path, board)


if __name__ == "__main__":
    main(sys.argv[1])

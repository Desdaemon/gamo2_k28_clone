"""Export the placed board to Specctra DSN, or import a routed SES and add, stitch and fill the ground pours."""
import sys

import pcbnew

from gen_pcb import add_ground_pours

VIA_DIAMETER = 0.6
VIA_DRILL = 0.3
VIA_INSET = 0.6  # via radius plus pour clearance, so the via lands wholly inside both fills


def filled_fragments(board, layer):
    zone = next(z for z in board.Zones() if z.IsOnLayer(layer) and not z.GetIsRuleArea())
    fills = zone.GetFilledPolysList(layer)
    return zone.GetNet(), [fills.UnitSet(index) for index in range(fills.OutlineCount())]


def room_points(room):
    for outline_index in range(room.OutlineCount()):
        outline = room.Outline(outline_index)
        yield from (outline.CPoint(index) for index in range(outline.PointCount()))


def clear_of_holes(board, point):
    """Keep the new drill a hole-to-hole gap away from every existing via and drilled pad."""
    gap = pcbnew.FromMM(VIA_DRILL + 0.25 + 0.3)
    holes = [via.GetPosition() for via in board.GetTracks() if isinstance(via, pcbnew.PCB_VIA)]
    holes += [pad.GetPosition() for pad in board.GetPads() if pad.HasHole()]
    return all((hole - point).EuclideanNorm() > gap for hole in holes)


def inset(polygon):
    shrunk = pcbnew.SHAPE_POLY_SET(polygon)
    shrunk.Deflate(pcbnew.FromMM(VIA_INSET), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, pcbnew.FromMM(0.01))
    return shrunk


def stitch_ground(board):
    """Drop a via into every pour fragment, on either layer, that has room for one over the other layer's main pour."""
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    ground, back_fragments = filled_fragments(board, pcbnew.B_Cu)
    _, front_fragments = filled_fragments(board, pcbnew.F_Cu)
    for fragments, other_layer in ((back_fragments, front_fragments), (front_fragments, back_fragments)):
        main_pour = inset(max(other_layer, key=lambda fragment: fragment.Area()))
        for fragment in fragments:
            room = inset(fragment)
            room.BooleanIntersection(main_pour)
            spot = next((point for point in room_points(room) if clear_of_holes(board, point)), None)
            if spot is None:
                continue
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(spot)
            via.SetWidth(pcbnew.FromMM(VIA_DIAMETER))
            via.SetDrill(pcbnew.FromMM(VIA_DRILL))
            via.SetNet(ground)
            board.Add(via)


def touches_copper(board, item, point, layer):
    if any(pad.IsOnLayer(layer) and pad.HitTest(point) for pad in board.GetPads()):
        return True
    # SWIG wraps each access in a new object, so identity is the UUID, not `is`.
    return any(other.m_Uuid != item.m_Uuid and other.IsOnLayer(layer) and other.GetNetCode() == item.GetNetCode()
               and other.HitTest(point, 0) for other in board.GetTracks())


def remove_duplicates(board):
    """Freerouting's session repeats some tracks and vias; keep one of each."""
    seen = set()
    for item in list(board.GetTracks()):
        ends = sorted([(item.GetStart().x, item.GetStart().y), (item.GetEnd().x, item.GetEnd().y)])
        if isinstance(item, pcbnew.PCB_VIA):
            key = ("via", item.GetNetCode(), *ends[0])
        else:
            key = ("track", item.GetNetCode(), item.GetLayer(), item.GetWidth(), *ends)
        if key in seen:
            board.Delete(item)
        seen.add(key)


def remove_dead_ends(board):
    """Repeat KiCad's track cleanup: drop vias reaching copper on one layer only, and unlocked tracks with a free end."""
    while True:
        dead = []
        for item in board.GetTracks():
            if item.GetNetname() == "/GND" or item.IsLocked():
                continue
            if isinstance(item, pcbnew.PCB_VIA):
                if sum(touches_copper(board, item, item.GetPosition(), layer) for layer in (pcbnew.F_Cu, pcbnew.B_Cu)) < 2:
                    dead.append(item)
            elif not all(touches_copper(board, item, end, item.GetLayer()) for end in (item.GetStart(), item.GetEnd())):
                dead.append(item)
        if not dead:
            return
        for item in dead:
            board.Delete(item)


def main(board_path, action, specctra_path):
    board = pcbnew.LoadBoard(board_path)
    if action == "export":
        pcbnew.ExportSpecctraDSN(board, specctra_path)
        return
    pcbnew.ImportSpecctraSES(board, specctra_path)
    remove_duplicates(board)
    remove_dead_ends(board)
    # After routing: exported as a plane, the pour lets Freerouting skip ground pins that routing later strands.
    add_ground_pours(board, board.FindNet("/GND"))
    stitch_ground(board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(board_path, board)


if __name__ == "__main__":
    main(*sys.argv[1:4])

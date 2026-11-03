"""Write the flat schematic: every symbol from the stock libraries, wired by net labels at its pins."""
import sys
import uuid
from pathlib import Path

from circuit import build_parts
from sexpr import Q, dump, find, one, parse

SYMBOL_DIR = Path("/usr/share/kicad/symbols")
PROJECT = "gamo2_k28_clone"
ROOT_UUID = str(uuid.uuid5(uuid.NAMESPACE_URL, "gamo2_k28_clone/root"))
GRID = 2.54
LABEL_ROOM = 20.32


def stable_uuid(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "/".join(map(str, parts))))


def library_symbols(lib_name):
    tree = parse((SYMBOL_DIR / f"{lib_name}.kicad_sym").read_text())
    return {s[1]: s for s in find(tree, "symbol")}


def flattened_symbol(lib_id):
    lib_name, name = lib_id.split(":")
    symbols = library_symbols(lib_name)
    symbol = symbols[name]
    parent_ref = one(symbol, "extends")
    if parent_ref is None:
        flat = [x for x in symbol]
    else:
        parent = symbols[parent_ref[1]]
        overrides = {p[1]: p for p in find(symbol, "property")}
        flat = [x for x in parent if not (isinstance(x, list) and x[0] == "property" and x[1] in overrides)]
        flat = [x if not (isinstance(x, list) and x[0] == "symbol")
                else [x[0], Q(x[1].replace(parent_ref[1], name, 1))] + x[2:] for x in flat]
        flat[2:2] = list(overrides.values())
    flat[1] = Q(lib_id)
    return flat


def pin_names(lib_id):
    """Pin number to pin name, as KiCad uses them in the net names of unconnected pins."""
    return {one(pin, "number")[1]: one(pin, "name")[1]
            for unit in find(flattened_symbol(lib_id), "symbol") for pin in find(unit, "pin")}


def symbol_pins(flat):
    pins = {}
    for unit in find(flat, "symbol"):
        for pin in find(unit, "pin"):
            x, y, angle = (float(v) for v in one(pin, "at")[1:4])
            pins.setdefault(one(pin, "number")[1], []).append((x, y, angle))
    return pins


def pin_extent(pins):
    xs = [p[0] for locs in pins.values() for p in locs] or [0]
    ys = [p[1] for locs in pins.values() for p in locs] or [0]
    return min(xs), max(xs), min(ys), max(ys)


def snap(value):
    return round(value / GRID) * GRID


def shelf_layout(parts, pins_by_lib, width=500):
    x, y, shelf_height = 25.4, 25.4, 0
    for part in parts:
        x0, x1, y0, y1 = pin_extent(pins_by_lib[part.lib_id])
        span_x = x1 - x0 + 2 * LABEL_ROOM
        span_y = y1 - y0 + 15.24
        if x + span_x > width:
            x, y, shelf_height = 25.4, y + shelf_height, 0
        part.sch_at = (snap(x + LABEL_ROOM - x0), snap(y + 7.62 + y1))
        x += span_x
        shelf_height = max(shelf_height, span_y)
    return y + shelf_height


def text_effects(hidden=False, justify=None):
    effects = ["effects", ["font", ["size", "1.27", "1.27"]]]
    if justify:
        effects.append(["justify", *justify])
    if hidden:
        effects.append(["hide", "yes"])
    return effects


def property_node(name, value, at, hidden=False):
    return ["property", Q(name), Q(value), ["at", f"{at[0]:.2f}", f"{at[1]:.2f}", "0"], text_effects(hidden)]


LABEL_ANGLE = {0: 180, 180: 0, 90: 270, 270: 90}


def symbol_instance(part, pins):
    sx, sy = part.sch_at
    x0, x1, y0, y1 = pin_extent(pins)
    node = ["symbol", ["lib_id", Q(part.lib_id)], ["at", f"{sx:.2f}", f"{sy:.2f}", "0"], ["unit", "1"],
            ["exclude_from_sim", "no"], ["in_bom", "no" if part.ref.startswith("H") else "yes"], ["on_board", "yes"],
            ["dnp", "no"], ["uuid", Q(stable_uuid("symbol", part.ref))],
            property_node("Reference", part.ref, (sx + x1 + 1.27, sy - y1 - 2.54)),
            property_node("Value", part.value, (sx + x1 + 1.27, sy - y0 + 2.54)),
            property_node("Footprint", part.footprint, (sx, sy), hidden=True),
            property_node("Datasheet", "", (sx, sy), hidden=True)]
    if part.lcsc:
        node.append(property_node("LCSC", part.lcsc, (sx, sy), hidden=True))
        node.append(property_node("MPN", part.mpn, (sx, sy), hidden=True))
    for number in pins:
        node.append(["pin", Q(number), ["uuid", Q(stable_uuid("pin", part.ref, number))]])
    node.append(["instances", ["project", Q(PROJECT),
                               ["path", Q(f"/{ROOT_UUID}"), ["reference", Q(part.ref)], ["unit", "1"]]]])
    return node


def pin_annotations(part, pins):
    sx, sy = part.sch_at
    nodes = []
    for number, locations in pins.items():
        net = part.pin_nets.get(number)
        for px, py, angle in locations:
            at = (sx + px, sy - py)
            if net is None:
                if part.lib_id != "Mechanical:MountingHole":
                    nodes.append(["no_connect", ["at", f"{at[0]:.2f}", f"{at[1]:.2f}"],
                                  ["uuid", Q(stable_uuid("nc", part.ref, number, px, py))]])
                continue
            label_angle = LABEL_ANGLE[int(angle)]
            justify = ["right"] if label_angle in (180, 270) else ["left"]
            nodes.append(["label", Q(net), ["at", f"{at[0]:.2f}", f"{at[1]:.2f}", str(label_angle)],
                          text_effects(justify=justify),
                          ["uuid", Q(stable_uuid("label", part.ref, number, px, py))]])
    return nodes


def power_flags(start_y):
    flat = flattened_symbol("power:PWR_FLAG")
    nodes = []
    for index, net in enumerate(("VBUS", "GND")):
        at = (25.4 + index * 30.48, snap(start_y + 12.7))
        ref = f"#FLG0{index + 1}"
        nodes.append(["symbol", ["lib_id", Q("power:PWR_FLAG")], ["at", f"{at[0]:.2f}", f"{at[1]:.2f}", "0"],
                      ["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"],
                      ["uuid", Q(stable_uuid("flag", net))],
                      property_node("Reference", ref, (at[0], at[1] - 5.08), hidden=True),
                      property_node("Value", "PWR_FLAG", (at[0], at[1] - 3.81)),
                      property_node("Footprint", "", at, hidden=True),
                      property_node("Datasheet", "", at, hidden=True),
                      ["pin", Q("1"), ["uuid", Q(stable_uuid("flagpin", net))]],
                      ["instances", ["project", Q(PROJECT),
                                     ["path", Q(f"/{ROOT_UUID}"), ["reference", Q(ref)], ["unit", "1"]]]]])
        nodes.append(["label", Q(net), ["at", f"{at[0]:.2f}", f"{at[1]:.2f}", "270"], text_effects(justify=["right"]),
                      ["uuid", Q(stable_uuid("flaglabel", net))]])
    return flat, nodes


def main(out_path):
    parts = build_parts()
    lib_ids = sorted({p.lib_id for p in parts})
    flats = {lib_id: flattened_symbol(lib_id) for lib_id in lib_ids}
    pins_by_lib = {lib_id: symbol_pins(flat) for lib_id, flat in flats.items()}
    bottom = shelf_layout(parts, pins_by_lib)
    flag_symbol, flag_nodes = power_flags(bottom)
    sheet = ["kicad_sch", ["version", "20231120"], ["generator", Q("eeschema")], ["generator_version", Q("8.0")],
             ["uuid", Q(ROOT_UUID)], ["paper", Q("A1")],
             ["lib_symbols", *flats.values(), flag_symbol]]
    for part in parts:
        pins = pins_by_lib[part.lib_id]
        sheet.append(symbol_instance(part, pins))
        sheet.extend(pin_annotations(part, pins))
    sheet.extend(flag_nodes)
    sheet.append(["sheet_instances", ["path", Q("/"), ["page", Q("1")]]])
    Path(out_path).write_text(dump(sheet) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])

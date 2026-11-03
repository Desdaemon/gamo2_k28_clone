// Low-profile tilted tray for the K28 clone PCB. Render with -D 'part="tray"' or -D 'part="plate"'.
include <plate_cutouts.scad>

part = "tray";

board_left = 33.3375;
board_top = 59.53125;
board_right = 261.9375;
board_bottom = 135.73125;
board_width = board_right - board_left;
board_depth = board_bottom - board_top;

tilt = 4;
wall = 3;
board_gap = 0.5;
floor_thickness = 2;
standoff_height = 4;      // clears the hot-swap sockets and the bottom-mounted USB-C receptacle
pcb_thickness = 1.6;
plate_thickness = 1.5;
pcb_to_plate = 3.5;       // MX spec: plate top sits 5 mm above the PCB top
plate_fit = 0.2;
switch_fit = 0.1;         // the DXF openings are kerf-compensated for a laser; widen back to 14 mm

outer_width = board_width + 2 * (board_gap + wall);
outer_depth = board_depth + 2 * (board_gap + wall);
pcb_bottom_z = floor_thickness + standoff_height;
plate_top_z = pcb_bottom_z + pcb_thickness + pcb_to_plate + plate_thickness;

mounting_holes = [[52.3875, 78.58125], [90.4875, 116.68125], [204.7875, 116.68125],
                  [242.8875, 78.58125], [128.5875, 108.0], [166.6875, 108.0]];
reset_buttons = [[163.6375, 94.0], [133.6375, 94.0]];
usb_x = 147.6375;
usb_receptacle_height = 3.26;
usb_opening = [13, 7.5];

// PCB coordinates (y down, origin top-left of the KiCad sheet) to case coordinates (front-left outer corner).
function to_case(p) = [p[0] - board_left + board_gap + wall, board_bottom - p[1] + board_gap + wall];

module rounded_rect(size, radius) {
    offset(r = radius) offset(delta = -radius) square(size, center = true);
}

module tray_body() {
    difference() {
        cube([outer_width, outer_depth, plate_top_z]);
        translate([wall, wall, floor_thickness]) cube([outer_width - 2 * wall, outer_depth - 2 * wall, plate_top_z]);
        usb_x_case = to_case([usb_x, 0])[0];
        translate([usb_x_case, outer_depth - wall / 2, pcb_bottom_z - usb_receptacle_height / 2])
            rotate([90, 0, 0]) linear_extrude(wall * 3, center = true) rounded_rect(usb_opening, 2);
    }
    for (hole = mounting_holes)
        translate([each to_case(hole), floor_thickness - 0.01])
            difference() {
                cylinder(d = 5.5, h = standoff_height + 0.01, $fn = 40);
                cylinder(d = 1.8, h = standoff_height + 1, $fn = 24);
            }
}

module tray() {
    difference() {
        hull() {
            rotate([tilt, 0, 0]) cube([outer_width, outer_depth, 0.01]);
            cube([outer_width, outer_depth * cos(tilt), 0.01]);
        }
        for (button = reset_buttons)
            rotate([tilt, 0, 0]) translate([each to_case(button), -20]) cylinder(d = 3, h = 30, $fn = 24);
    }
    difference() {
        rotate([tilt, 0, 0]) tray_body();
        for (button = reset_buttons)
            rotate([tilt, 0, 0]) translate([each to_case(button), -1]) cylinder(d = 3, h = floor_thickness + 2, $fn = 24);
    }
}

module plate() {
    linear_extrude(plate_thickness) difference() {
        translate(to_case([board_left - board_gap + plate_fit, board_bottom + board_gap - plate_fit]))
            square([board_width + 2 * (board_gap - plate_fit), board_depth + 2 * (board_gap - plate_fit)]);
        for (opening = plate_openings)
            offset(delta = switch_fit) polygon([for (p = opening) to_case(p)]);
        for (hole = mounting_holes)
            translate(to_case(hole)) circle(d = 5, $fn = 32);
    }
}

if (part == "tray") tray();
if (part == "plate") plate();

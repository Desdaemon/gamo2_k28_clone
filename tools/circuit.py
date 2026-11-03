"""Netlist of the K28 clone: every part, its symbol, footprint, sourcing, and pin-to-net map."""
from dataclasses import dataclass, field

MX = "marbastlib-mx:SW_MX_HS_CPG151101S11_1u"


@dataclass
class Part:
    ref: str
    lib_id: str
    value: str
    footprint: str
    pin_nets: dict          # pin number -> net name; unlisted pins get a no-connect flag
    lcsc: str = ""
    mpn: str = ""
    sch_at: tuple = (0, 0)  # filled by the schematic layout


def passive(ref, kind, value, net_a, net_b, lcsc, mpn, size="0402"):
    lib = {"R": "Device:R", "C": "Device:C"}[kind]
    fp = {"R": f"Resistor_SMD:R_{size}_{'1005' if size == '0402' else '1608'}Metric",
          "C": f"Capacitor_SMD:C_{size}_{'1005' if size == '0402' else '1608'}Metric"}[kind]
    return Part(ref, lib, value, fp, {"1": net_a, "2": net_b}, lcsc, mpn)


# Matrix wiring carried over from the original board: switch -> (row, column).
SWITCH_MATRIX = {
    1: (0, 0), 2: (0, 2), 3: (0, 5), 4: (0, 7),
    5: (1, 0), 6: (1, 1), 7: (1, 2), 8: (1, 3), 9: (1, 4), 10: (1, 5), 11: (1, 6), 12: (1, 7),
    13: (2, 0), 14: (2, 1), 15: (2, 2), 16: (2, 3), 17: (2, 4), 18: (2, 5), 19: (2, 6), 20: (2, 7),
    21: (3, 0), 22: (3, 1), 23: (3, 2), 24: (3, 3), 25: (3, 4), 26: (3, 5), 27: (3, 6), 28: (3, 7),
}
THREE_U_SWITCHES = {2, 3, 24, 25}

COLUMN_GPIOS = [26, 27, 28, 29, 0, 1, 2, 3]
ROW_GPIOS = [4, 5, 6, 7]


def rp2040_pin_nets():
    nets = {}
    for pin in ("1", "10", "22", "33", "42", "49", "43", "48", "44"):
        nets[pin] = "+3V3"
    nets.update({"23": "+1V1", "50": "+1V1", "45": "+1V1", "57": "GND", "19": "GND",
                 "20": "XIN", "21": "XOUT", "26": "RUN", "46": "USB_DM", "47": "USB_DP",
                 "51": "QSPI_SD3", "52": "QSPI_SCLK", "53": "QSPI_SD0", "54": "QSPI_SD2",
                 "55": "QSPI_SD1", "56": "QSPI_SS"})
    gpio_pin = {g: str(p) for g, p in zip(range(30), [2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18,
                                                      27, 28, 29, 30, 31, 32, 34, 35, 36, 37, 38, 39, 40, 41])}
    for column, gpio in enumerate(COLUMN_GPIOS):
        nets[gpio_pin[gpio]] = f"COL{column}"
    for row, gpio in enumerate(ROW_GPIOS):
        nets[gpio_pin[gpio]] = f"ROW{row}"
    return nets


def build_parts():
    parts = [
        Part("U1", "MCU_RaspberryPi:RP2040", "RP2040",
             "gamo2_k28_clone:QFN-56-1EP_7x7mm_P0.4mm_EP3.2x3.2mm_ThermalVias_0.3mmDrill", rp2040_pin_nets(), "C2040", "RP2040"),
        Part("U2", "Memory_Flash:W25Q128JVS", "W25Q128JVSIQ", "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm",
             {"1": "QSPI_SS", "2": "QSPI_SD1", "3": "QSPI_SD2", "4": "GND", "5": "QSPI_SD0",
              "6": "QSPI_SCLK", "7": "QSPI_SD3", "8": "+3V3"}, "C97521", "W25Q128JVSIQ"),
        Part("U3", "Regulator_Linear:AMS1117-3.3", "AMS1117-3.3", "Package_TO_SOT_SMD:SOT-223-3_TabPin2",
             {"1": "GND", "2": "+3V3", "3": "VBUS"}, "C6186", "AMS1117-3.3"),
        Part("U4", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
             {"1": "USB_CONN_DP", "6": "USB_CONN_DP", "3": "USB_CONN_DM", "4": "USB_CONN_DM",
              "2": "GND", "5": "VBUS"}, "C7519", "USBLC6-2SC6"),
        Part("J1", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C",
             "gamo2_k28_clone:USB_C_Receptacle_HRO_TYPE-C-31-M-12_EdgeMount",
             {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "SH": "GND",
              "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
              "A5": "CC1", "B5": "CC2", "A6": "USB_CONN_DP", "B6": "USB_CONN_DP",
              "A7": "USB_CONN_DM", "B7": "USB_CONN_DM"}, "C165948", "TYPE-C-31-M-12"),
        Part("Y1", "Device:Crystal_GND24", "12MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
             {"1": "XIN", "3": "XTAL_OUT", "2": "GND", "4": "GND"}, "C9002", "X322512MSB4SI"),
        Part("SW29", "Switch:SW_Push", "BOOT", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A",
             {"1": "BOOT_SEL", "2": "GND"}, "C318884", "TS-1187A-B-A-B"),
        Part("SW30", "Switch:SW_Push", "RESET", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A",
             {"1": "RUN", "2": "GND"}, "C318884", "TS-1187A-B-A-B"),
        passive("R1", "R", "5.1k", "CC1", "GND", "C25905", "0402WGF5101TCE"),
        passive("R2", "R", "5.1k", "CC2", "GND", "C25905", "0402WGF5101TCE"),
        passive("R3", "R", "27", "USB_CONN_DP", "USB_DP", "C25100", "0402WGF270JTCE"),
        passive("R4", "R", "27", "USB_CONN_DM", "USB_DM", "C25100", "0402WGF270JTCE"),
        passive("R5", "R", "1k", "XOUT", "XTAL_OUT", "C11702", "0402WGF1001TCE"),
        passive("R6", "R", "1k", "QSPI_SS", "BOOT_SEL", "C11702", "0402WGF1001TCE"),
        passive("R7", "R", "10k", "+3V3", "RUN", "C25744", "0402WGF1002TCE"),
        passive("C1", "C", "10u", "VBUS", "GND", "C19702", "CL10A106KP8NNNC", "0603"),
        passive("C2", "C", "22u", "+3V3", "GND", "C59461", "CL10A226MQ8NRNC", "0603"),
        passive("C3", "C", "1u", "+3V3", "GND", "C52923", "CL05A105KA5NQNC"),
        passive("C4", "C", "1u", "+1V1", "GND", "C52923", "CL05A105KA5NQNC"),
        passive("C5", "C", "33p", "XIN", "GND", "C1562", "0402CG330J500NT"),
        passive("C6", "C", "33p", "XTAL_OUT", "GND", "C1562", "0402CG330J500NT"),
    ]
    for index in range(11):
        parts.append(passive(f"C{7 + index}", "C", "100n", "+1V1" if index < 2 else "+3V3", "GND",
                             "C1525", "CL05B104KO5NNNC"))
    for number, (row, column) in SWITCH_MATRIX.items():
        parts.append(Part(f"SW{number}", "Switch:SW_Push", "MX", MX,
                          {"1": f"COL{column}", "2": f"SWD{number}"}, "C41430893", "CPG151101S11-16"))
        parts.append(Part(f"D{number}", "Device:D", "1N4148W", "Diode_SMD:D_SOD-123",
                          {"1": f"ROW{row}", "2": f"SWD{number}"}, "C81598", "1N4148W"))
    for index in range(6):
        parts.append(Part(f"H{index + 1}", "Mechanical:MountingHole", "M2", "MountingHole:MountingHole_2.2mm_M2", {}))
    return parts

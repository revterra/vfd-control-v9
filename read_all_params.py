"""
Read all parameters from a Toshiba VF-AS3 VFD via Modbus TCP
and save them to a PDF report.

Address scheme: Parameter Fxyz maps to Modbus register 0x0xyz (BCD encoding).
The VFD has no registers where any hex nibble is A-F in the standard range.
"""

import time
import sys
from datetime import datetime
from pyModbusTCP.client import ModbusClient
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


# --- Known parameter names (from VF-AS3 manual / codebase) ---
PARAM_NAMES = {
    # Group 0: Fundamental
    0x0000: ("F000", "Frequency setting 1"),
    0x0001: ("F001", "Maximum frequency"),
    0x0002: ("F002", "Base frequency"),
    0x0003: ("F003", "CMOd — Command mode"),
    0x0004: ("F004", "FMOd — Frequency setting mode"),
    0x0005: ("F005", "Preset speed 1"),
    0x0006: ("F006", "Preset speed 2"),
    0x0007: ("F007", "Preset speed 3"),
    0x0008: ("F008", "Jog frequency"),
    0x0009: ("F009", "ACC — Acceleration time 1"),
    0x0010: ("F010", "dEC — Deceleration time 1"),
    0x0011: ("F011", "Torque boost mode selection"),
    0x0012: ("F012", "Electronic thermal (motor OL)"),
    0x0013: ("F013", "Starting frequency"),
    0x0014: ("F014", "Multi-function input 1 (S1)"),
    0x0015: ("F015", "Multi-function input 2 (S2)"),
    0x0016: ("F016", "Multi-function input 3 (S3)"),
    0x0017: ("F017", "Multi-function input 4 (S4)"),
    0x0018: ("F018", "Multi-function input 5 (S5)"),
    0x0019: ("F019", "Multi-function input 6 (S6)"),
    0x0020: ("F020", "Multi-function output 1 (P1)"),
    0x0021: ("F021", "Multi-function output 2 (P2)"),
    0x0022: ("F022", "Relay output function"),
    0x0023: ("F023", "Frequency meter output"),
    0x0024: ("F024", "Analog input 1 (AI1) gain"),
    0x0025: ("F025", "Analog input 1 (AI1) bias"),
    0x0026: ("F026", "Frequency jump 1"),
    0x0027: ("F027", "Frequency jump 2"),
    0x0028: ("F028", "Frequency jump 3"),
    0x0029: ("F029", "Frequency jump hysteresis"),
    0x0030: ("F030", "Up/down frequency step"),
    0x0031: ("F031", "Frequency upper limit"),
    0x0032: ("F032", "Frequency lower limit"),
    0x0033: ("F033", "Auto restart mode"),
    0x0034: ("F034", "Auto restart retries"),
    0x0035: ("F035", "Auto restart reset time"),
    0x0036: ("F036", "Instantaneous restart"),
    0x0037: ("F037", "Reverse prevention"),
    0x0038: ("F038", "Current limit operation level"),
    0x0039: ("F039", "Over-torque detection level"),
    0x0040: ("F040", "Trip history 1"),
    0x0041: ("F041", "Trip history 2"),
    0x0042: ("F042", "Trip history 3"),
    0x0043: ("F043", "Trip history 4"),
    0x0044: ("F044", "Trip history 5"),
    0x0045: ("F045", "Trip history 6"),
    0x0046: ("F046", "Cumulative run time"),
    0x0047: ("F047", "Parameter initialization"),
    0x0048: ("F048", "Software version"),

    # Group 1: Fine tuning
    0x0100: ("F100", "Motor pole count"),
    0x0101: ("F101", "Motor rated capacity (kW)"),
    0x0102: ("F102", "Motor rated current"),
    0x0103: ("F103", "Motor auto-tuning"),
    0x0104: ("F104", "Motor no-load current"),
    0x0105: ("F105", "Motor rated slip"),
    0x0106: ("F106", "Motor line-to-line resistance"),
    0x0107: ("F107", "Motor leakage inductance"),
    0x0108: ("F108", "Motor iron loss factor"),
    0x0109: ("F109", "Motor saturated mutual inductance"),
    0x0110: ("F110", "Speed control gain P"),
    0x0111: ("F111", "Speed control integral time"),
    0x0112: ("F112", "Slip compensation gain"),
    0x0113: ("F113", "Slip compensation response"),
    0x0140: ("F140", "AVR mode"),
    0x0141: ("F141", "AVR voltage"),
    0x0170: ("F170", "V/f pattern selection"),
    0x0171: ("F171", "V/f pattern 2 — base voltage"),
    0x0172: ("F172", "V/f pattern 2 — mid frequency"),
    0x0173: ("F173", "V/f pattern 2 — mid voltage"),

    # Group 2: Protection
    0x0200: ("F200", "Stall prevention (current limiting)"),
    0x0201: ("F201", "Over-torque detection mode"),
    0x0202: ("F202", "Over-torque detection time"),
    0x0210: ("F210", "Output phase loss protection"),
    0x0211: ("F211", "Input phase loss protection"),
    0x0220: ("F220", "Braking resistor protection"),
    0x0230: ("F230", "Speed deviation detection"),
    0x0240: ("F240", "Retry count on trip"),
    0x0250: ("F250", "DC braking starting frequency"),
    0x0251: ("F251", "DC braking voltage/current level"),
    0x0252: ("F252", "DC braking time at stop"),
    0x0253: ("F253", "DC braking time at start"),

    # Group 3: Output function
    0x0300: ("F300", "Carrier frequency"),
    0x0301: ("F301", "Carrier frequency lower limit"),
    0x0302: ("F302", "Carrier frequency upper limit"),
    0x0310: ("F310", "Soft PWM mode"),
    0x0320: ("F320", "Output voltage limit"),

    # Group 4: V/f characteristics
    0x0400: ("F400", "Auto-tuning"),
    0x0401: ("F401", "Auto torque boost"),
    0x0402: ("F402", "Manual torque boost (vb)"),
    0x0403: ("F403", "Torque boost frequency"),

    # Group 5: Input terminal
    0x0500: ("F500", "Multi-function input 7 (S7)"),
    0x0501: ("F501", "Terminal response time"),
    0x0502: ("F502", "Terminal selection"),
    0x0510: ("F510", "Acceleration time 2"),
    0x0511: ("F511", "Deceleration time 2"),
    0x0512: ("F512", "Acceleration time 3"),
    0x0513: ("F513", "Deceleration time 3"),
    0x0514: ("F514", "Acceleration time 4"),
    0x0515: ("F515", "Deceleration time 4"),
    0x0519: ("F519", "Accel/decel time units"),
    0x0520: ("F520", "S-curve accel start"),
    0x0521: ("F521", "S-curve accel end"),
    0x0522: ("F522", "S-curve decel start"),
    0x0523: ("F523", "S-curve decel end"),

    # Group 6: Output terminal
    0x0600: ("F600", "Multi-function output terminal 1 function"),
    0x0601: ("F601", "Multi-function output terminal 2 function"),
    0x0602: ("F602", "Relay output function selection"),
    0x0610: ("F610", "Output terminal delay time"),

    # Group 7: Analog I/O
    0x0700: ("F700", "Analog input 1 function"),
    0x0701: ("F701", "Analog input 1 mode"),
    0x0702: ("F702", "Analog input 1 gain adjustment"),
    0x0703: ("F703", "Analog input 1 bias adjustment"),
    0x0710: ("F710", "Analog input 2 function"),
    0x0711: ("F711", "Analog input 2 mode"),
    0x0720: ("F720", "Analog output 1 function"),
    0x0721: ("F721", "Analog output 1 mode"),
    0x0730: ("F730", "Analog output 2 function"),

    # Group 8: Communication
    0x0800: ("F800", "RS485 baud rate"),
    0x0801: ("F801", "RS485 parity"),
    0x0802: ("F802", "RS485 station address"),
    0x0803: ("F803", "Communication timeout"),
    0x0804: ("F804", "Communication timeout action"),
    0x0810: ("F810", "Ethernet IP address 1"),
    0x0811: ("F811", "Ethernet IP address 2"),
    0x0812: ("F812", "Ethernet IP address 3"),
    0x0813: ("F813", "Ethernet IP address 4"),
    0x0814: ("F814", "Ethernet subnet mask 1"),
    0x0815: ("F815", "Ethernet subnet mask 2"),
    0x0816: ("F816", "Ethernet subnet mask 3"),
    0x0817: ("F817", "Ethernet subnet mask 4"),
    0x0818: ("F818", "Ethernet gateway 1"),
    0x0819: ("F819", "Ethernet gateway 2"),
    0x0820: ("F820", "Ethernet gateway 3"),
    0x0821: ("F821", "Ethernet gateway 4"),
    0x0830: ("F830", "Modbus continuous address mode"),
    0x0840: ("F840", "Communication data format"),
    0x0897: ("F897", "Parameter write mode (0=EEPROM, 1=RAM)"),

    # Group 9: PID / Application
    0x0900: ("F900", "PID mode"),
    0x0901: ("F901", "PID proportional gain"),
    0x0902: ("F902", "PID integral time"),
    0x0903: ("F903", "PID derivative time"),
    0x0904: ("F904", "PID feedback source"),
    0x0910: ("F910", "PID setpoint"),
}

# FA-series command registers
FA_REGISTERS = {
    0xFA01: "FA01 — Communication command source",
    0xFA02: "FA02 — Communication frequency source",
    0xFA36: "FA36 — Ethernet command word 1",
    0xFA37: "FA37 — Ethernet frequency command (0.01 Hz)",
    0xFA38: "FA38 — Ethernet command word 2",
}

# FD-series monitor registers
FD_REGISTERS = {
    0xFD00: ("FD00", "Output frequency", "0.01 Hz"),
    0xFD01: ("FD01", "Inverter status 1", "bit field"),
    0xFD02: ("FD02", "Inverter status 2", "bit field"),
    0xFD03: ("FD03", "Output current", "0.01% rated"),
    0xFD04: ("FD04", "Input voltage DC", "0.01% V"),
    0xFD05: ("FD05", "Output voltage", "0.01% V"),
    0xFD06: ("FD06", "Frequency command", "0.01 Hz"),
    0xFD07: ("FD07", "Torque command", "0.01%"),
    0xFD08: ("FD08", "Running speed", "0.01 Hz"),
    0xFD09: ("FD09", "Analog input AI1", "0.01%"),
    0xFD10: ("FD10", "Analog input AI2", "0.01%"),
    0xFD11: ("FD11", "Run time hours (hi)", "hours"),
    0xFD12: ("FD12", "Run time hours (lo)", "hours"),
    0xFD13: ("FD13", "Power-on time (hi)", "hours"),
    0xFD14: ("FD14", "Power-on time (lo)", "hours"),
    0xFD15: ("FD15", "Input terminal status", "bit field"),
    0xFD16: ("FD16", "Output terminal status", "bit field"),
    0xFD17: ("FD17", "Motor torque", "0.01%"),
    0xFD18: ("FD18", "Torque", "0.01% rated"),
    0xFD19: ("FD19", "PID feedback", "0.01%"),
    0xFD20: ("FD20", "PID setpoint", "0.01%"),
    0xFD21: ("FD21", "DC bus voltage", "0.1 V"),
    0xFD22: ("FD22", "Heat sink temperature", "°C"),
    0xFD23: ("FD23", "Estimated motor speed", "RPM"),
    0xFD24: ("FD24", "Input power factor", "0.01"),
    0xFD25: ("FD25", "Motor overload (%)", "%"),
    0xFD26: ("FD26", "Inverter overload (%)", "%"),
    0xFD27: ("FD27", "Cumulative power (hi)", "kWh"),
    0xFD28: ("FD28", "Cumulative power (lo)", "kWh"),
    0xFD29: ("FD29", "Input power", "0.01 kW"),
    0xFD30: ("FD30", "Output power", "0.01 kW"),
}

FC_REGISTERS = {
    0xFC91: ("FC91", "Alarm code", "bit field"),
}


def generate_bcd_addresses(start_group=0, end_group=9):
    """Generate all valid BCD-encoded addresses for F000-F999."""
    addrs = []
    for h in range(start_group, end_group + 1):
        for t in range(10):
            for u in range(10):
                addr = h * 0x0100 + t * 0x0010 + u
                addrs.append(addr)
    return addrs


def addr_to_param_name(addr):
    """Convert a register address to its Fxyz parameter name."""
    h = (addr >> 8) & 0x0F
    t = (addr >> 4) & 0x0F
    u = addr & 0x0F
    return f"F{h}{t}{u}"


def read_single_register(client, addr):
    """Read a single holding register, return value or None."""
    try:
        result = client.read_holding_registers(addr, 1)
        if result is not None and len(result) == 1:
            return result[0]
    except Exception:
        pass
    return None


def read_all_parameters(client):
    """Read all standard F-parameters (F000-F999) from the VFD."""
    params = {}
    addresses = generate_bcd_addresses(0, 9)
    total = len(addresses)

    print(f"Reading {total} standard parameter addresses (F000-F999)...")
    for i, addr in enumerate(addresses):
        if i % 100 == 0:
            print(f"  Progress: {i}/{total} ({i*100//total}%)")

        val = read_single_register(client, addr)
        if val is not None and val != 32768:
            # 32768 (0x8000) is the VF-AS3 sentinel for non-existent params
            name = addr_to_param_name(addr)
            if addr in PARAM_NAMES:
                name, desc = PARAM_NAMES[addr]
            else:
                desc = ""
            params[addr] = (name, desc, val)

        # Small delay to avoid overwhelming the VFD
        time.sleep(0.02)

    print(f"  Done. Found {len(params)} readable parameters.")
    return params


def read_monitor_registers(client):
    """Read FD-series monitor registers."""
    results = {}
    print("Reading FD-series monitor registers...")
    for addr, info in FD_REGISTERS.items():
        val = read_single_register(client, addr)
        if val is not None:
            results[addr] = (info[0], info[1], info[2], val)
        time.sleep(0.02)
    print(f"  Found {len(results)} monitor registers.")
    return results


def read_fa_registers(client):
    """Read FA-series command registers."""
    results = {}
    print("Reading FA-series command registers...")
    for addr, name in FA_REGISTERS.items():
        val = read_single_register(client, addr)
        if val is not None:
            results[addr] = (name, val)
        time.sleep(0.02)
    print(f"  Found {len(results)} FA registers.")
    return results


def read_fc_registers(client):
    """Read FC-series registers."""
    results = {}
    print("Reading FC-series registers...")
    for addr, info in FC_REGISTERS.items():
        val = read_single_register(client, addr)
        if val is not None:
            results[addr] = (info[0], info[1], info[2], val)
        time.sleep(0.02)
    return results


def format_value_with_units(addr, raw_value):
    """Format raw register value with units where known."""
    # Known scaling factors (from constants.py)
    scaling = {
        0x0009: (0.1, "s"),       # ACC
        0x0010: (0.1, "s"),       # dEC
        0x0171: (0.1, "V"),       # Base voltage
        0x0250: (0.1, "Hz"),      # DC brake freq
        0x0251: (0.1, "%"),       # DC brake voltage
        0x0252: (0.1, "s"),       # DC brake time stop
        0x0253: (0.1, "s"),       # DC brake time start
        0x0300: (0.1, "kHz"),     # Carrier freq
        0x0402: (0.1, "V"),       # Torque boost
        0x0510: (0.1, "s"),       # Accel time 2
        0x0511: (0.1, "s"),       # Decel time 2
        0x0512: (0.1, "s"),       # Accel time 3
        0x0513: (0.1, "s"),       # Decel time 3
        0x0514: (0.1, "s"),       # Accel time 4
        0x0515: (0.1, "s"),       # Decel time 4
    }
    if addr in scaling:
        factor, unit = scaling[addr]
        return f"{raw_value * factor:.1f} {unit}"
    return str(raw_value)


def generate_pdf(filename, std_params, monitor_regs, fa_regs, fc_regs):
    """Generate a PDF report of all VFD parameters."""
    doc = SimpleDocTemplate(
        filename, pagesize=letter,
        topMargin=0.6 * inch, bottomMargin=0.6 * inch,
        leftMargin=0.6 * inch, rightMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'CustomTitle', parent=styles['Title'],
        fontSize=18, spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        'Subtitle', parent=styles['Normal'],
        fontSize=10, textColor=colors.grey, spaceAfter=16,
        alignment=1,
    )
    heading_style = ParagraphStyle(
        'SectionHeading', parent=styles['Heading2'],
        fontSize=13, spaceBefore=16, spaceAfter=8,
        textColor=colors.HexColor("#1a237e"),
    )
    cell_style = ParagraphStyle(
        'Cell', parent=styles['Normal'],
        fontSize=8, leading=10,
    )

    elements = []

    # Title
    elements.append(Paragraph("Toshiba VF-AS3 — Complete Parameter Dump", title_style))
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    elements.append(Paragraph(
        f"Generated: {now} &nbsp;|&nbsp; IP: 192.168.2.100:502 &nbsp;|&nbsp; "
        f"Standard params: {len(std_params)} &nbsp;|&nbsp; "
        f"Monitor regs: {len(monitor_regs)}",
        subtitle_style,
    ))

    # --- Standard Parameters Table ---
    elements.append(Paragraph("Standard Parameters (F000–F999)", heading_style))

    # Group by hundreds
    groups = {}
    for addr in sorted(std_params.keys()):
        group_num = (addr >> 8) & 0x0F
        groups.setdefault(group_num, []).append(addr)

    GROUP_NAMES = {
        0: "Group 0 — Fundamental",
        1: "Group 1 — Fine Tuning / Motor",
        2: "Group 2 — Protection",
        3: "Group 3 — Output Function",
        4: "Group 4 — V/f Characteristics",
        5: "Group 5 — Input Terminal",
        6: "Group 6 — Output Terminal",
        7: "Group 7 — Analog I/O",
        8: "Group 8 — Communication",
        9: "Group 9 — PID / Application",
    }

    for group_num in sorted(groups.keys()):
        addrs = groups[group_num]
        group_title = GROUP_NAMES.get(group_num, f"Group {group_num}")
        elements.append(Paragraph(group_title, ParagraphStyle(
            'GroupHeading', parent=styles['Heading3'],
            fontSize=11, spaceBefore=10, spaceAfter=4,
            textColor=colors.HexColor("#333333"),
        )))

        table_data = [["Param", "Address", "Raw", "Value", "Description"]]
        for addr in addrs:
            name, desc, raw = std_params[addr]
            formatted = format_value_with_units(addr, raw)
            table_data.append([
                name,
                f"0x{addr:04X}",
                str(raw),
                formatted,
                Paragraph(desc, cell_style) if desc else "",
            ])

        col_widths = [0.55 * inch, 0.65 * inch, 0.55 * inch, 0.75 * inch, 4.0 * inch]
        t = Table(table_data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a237e")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('FONTNAME', (0, 1), (3, -1), 'Courier'),
            ('ALIGN', (0, 0), (3, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#f5f5f5")]),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        elements.append(t)

    # --- Monitor Registers ---
    elements.append(PageBreak())
    elements.append(Paragraph("Monitor Registers (FD-series)", heading_style))

    table_data = [["Register", "Address", "Raw", "Units", "Description"]]
    for addr in sorted(monitor_regs.keys()):
        name, desc, units, val = monitor_regs[addr]
        table_data.append([
            name,
            f"0x{addr:04X}",
            str(val),
            units,
            desc,
        ])

    col_widths = [0.6 * inch, 0.7 * inch, 0.6 * inch, 0.9 * inch, 3.7 * inch]
    t = Table(table_data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#00695c")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('FONTNAME', (0, 1), (2, -1), 'Courier'),
        ('ALIGN', (0, 0), (3, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#f0f7f5")]),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    elements.append(t)

    # --- FA Command Registers ---
    if fa_regs:
        elements.append(Spacer(1, 16))
        elements.append(Paragraph("Command Registers (FA-series)", heading_style))

        table_data = [["Register", "Address", "Raw (dec)", "Raw (hex)", "Description"]]
        for addr in sorted(fa_regs.keys()):
            name, val = fa_regs[addr]
            table_data.append([
                name.split(" —")[0] if " —" in name else name[:4],
                f"0x{addr:04X}",
                str(val),
                f"0x{val:04X}",
                name,
            ])

        col_widths = [0.6 * inch, 0.7 * inch, 0.7 * inch, 0.7 * inch, 3.8 * inch]
        t = Table(table_data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#bf360c")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('FONTNAME', (0, 1), (3, -1), 'Courier'),
            ('ALIGN', (0, 0), (3, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        elements.append(t)

    # --- FC Alarm Registers ---
    if fc_regs:
        elements.append(Spacer(1, 16))
        elements.append(Paragraph("Alarm Registers (FC-series)", heading_style))

        table_data = [["Register", "Address", "Raw", "Hex", "Description"]]
        for addr in sorted(fc_regs.keys()):
            name, desc, units, val = fc_regs[addr]
            table_data.append([
                name, f"0x{addr:04X}", str(val), f"0x{val:04X}", desc,
            ])

        col_widths = [0.6 * inch, 0.7 * inch, 0.6 * inch, 0.7 * inch, 3.9 * inch]
        t = Table(table_data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4a148c")),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('FONTNAME', (0, 1), (3, -1), 'Courier'),
            ('ALIGN', (0, 0), (3, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        elements.append(t)

    doc.build(elements)
    print(f"\nPDF saved: {filename}")


def main():
    ip = "192.168.2.100"
    port = 502

    print(f"Connecting to VFD at {ip}:{port}...")
    client = ModbusClient(host=ip, port=port, auto_open=False,
                          timeout=2.0, unit_id=1)
    if not client.open():
        print("ERROR: Could not connect to VFD!")
        sys.exit(1)
    print("Connected.\n")

    try:
        std_params = read_all_parameters(client)
        monitor_regs = read_monitor_registers(client)
        fa_regs = read_fa_registers(client)
        fc_regs = read_fc_registers(client)
    finally:
        client.close()
        print("Connection closed.")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"/home/revterra/Documents/vfd_control_v5/VFD_Parameters_{timestamp}.pdf"
    generate_pdf(filename, std_params, monitor_regs, fa_regs, fc_regs)


if __name__ == "__main__":
    main()

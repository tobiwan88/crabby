"""Generate the Crabby Faceboard KiCad project sources.

Writes CRABBYFACE.kicad_sym, CRABBYFACE.pretty (stock footprints copied plus the
custom VL53L8CX LGA and HC ZIF land patterns), the library tables and
crabby-face.kicad_sch.  bom.csv and pinout.csv are produced afterwards from the
KiCad netlist by export_tables.py so they always match the schematic.

Run:  python3 build_face.py
"""
from pathlib import Path
import shutil
import uuid

HERE = Path(__file__).resolve().parent
STOCK = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')
NS = uuid.UUID('6f1c0a7e-2d3b-4f5a-9c11-0a1b2c3d4e5f')
LIB = 'CRABBYFACE'
FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) (hide yes))'


def uid(*parts):
    return str(uuid.uuid5(NS, '/'.join(map(str, parts))))


def n(v):
    return f'{v:.4f}'.rstrip('0').rstrip('.') if v != int(v) else str(int(v))


# ---------------------------------------------------------------- symbols
class Sym:
    """A library symbol: pins = (number, name, etype, side, index)."""

    def __init__(self, name, ref, pins, hw=7.62, desc='', two_term=False, flag=False, single=False):
        self.name, self.ref, self.pins, self.hw = name, ref, pins, hw
        self.desc, self.two_term, self.flag, self.single = desc, two_term, flag, single
        self.point = flag or single
        left = [p for p in pins if p[3] == 'L']
        right = [p for p in pins if p[3] == 'R']
        self.count = max(len(left), len(right), 1)
        self.half_h = (self.count + 1) * 1.27

    # pin position inside the symbol (y up)
    def pin_pos(self, pin):
        num, _, _, side, idx = pin
        if self.two_term:
            return (0, 3.81) if idx == 0 else (0, -3.81)
        if self.point:
            return (0, 0)
        y = self.half_h - 2.54 * (idx + 1)
        x = -(self.hw + 2.54) if side == 'L' else (self.hw + 2.54)
        return x, y

    def lib_text(self):
        o = [f'(symbol "{self.name}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom {"no" if self.point else "yes"}) (on_board {"no" if self.flag else "yes"})']
        top = 5.08 if self.two_term else self.half_h + 1.27
        o.append(f'(property "Reference" "{self.ref}" (at 2.54 0 90) {FONT})' if self.two_term else
                 f'(property "Reference" "{self.ref}" (at 0 {n(top)} 0) {FONT})')
        o.append(f'(property "Value" "{self.name}" (at -2.54 0 90) {FONT})' if self.two_term else
                 f'(property "Value" "{self.name}" (at 0 {n(-top)} 0) {FONT})')
        o.append(f'(property "Footprint" "" (at 0 0 0) {HIDE})')
        o.append(f'(property "Datasheet" "~" (at 0 0 0) {HIDE})')
        o.append(f'(property "Description" "{self.desc}" (at 0 0 0) {HIDE})')
        if self.two_term:
            body = '(rectangle (start -1.016 -2.54) (end 1.016 2.54) (stroke (width 0.254) (type default)) (fill (type none)))'
            if self.name.startswith('C'):
                body = ('(polyline (pts (xy -2.032 0.762) (xy 2.032 0.762)) (stroke (width 0.508) (type default)) (fill (type none)))'
                        '(polyline (pts (xy -2.032 -0.762) (xy 2.032 -0.762)) (stroke (width 0.508) (type default)) (fill (type none)))')
            length = 1.27
        elif self.point:
            body = '(circle (center 0 0) (radius 0.8) (stroke (width 0.254) (type default)) (fill (type none)))'
            length = 0
        else:
            h = self.half_h
            body = f'(rectangle (start {n(-self.hw)} {n(h)}) (end {n(self.hw)} {n(-h)}) (stroke (width 0.254) (type default)) (fill (type background)))'
            length = 2.54
        o.append(f'(symbol "{self.name}_0_1" {body})')
        pins = []
        for p in self.pins:
            num, pname, etype, side, idx = p
            x, y = self.pin_pos(p)
            if self.two_term:
                ang = 270 if idx == 0 else 90
            elif self.point:
                ang = 90
            else:
                ang = 0 if side == 'L' else 180
            hidden = ' (hide yes)' if self.point else ''
            pins.append(f'(pin {etype} line (at {n(x)} {n(y)} {ang}) (length {n(length)}){hidden} '
                        f'(name "{pname}" (effects (font (size 1 1)))) (number "{num}" (effects (font (size 1 1)))))')
        o.append(f'(symbol "{self.name}_1_1" ' + ''.join(pins) + ')')
        o.append(')')
        return ''.join(o)


def two(name, ref, desc):
    return Sym(name, ref, [('1', '~', 'passive', 'T', 0), ('2', '~', 'passive', 'B', 1)], two_term=True, desc=desc)


def side_pins(rows):
    """rows: list of (side, number, name, type) in top-to-bottom order per side."""
    out, ix = [], {'L': 0, 'R': 0}
    for side, num, name, et in rows:
        out.append((num, name, et, side, ix[side]))
        ix[side] += 1
    return out


SYMS = {}
SYMS['R'] = two('R', 'R', 'Resistor')
SYMS['C'] = two('C', 'C', 'Capacitor')
SYMS['FerriteBead'] = two('FerriteBead', 'FB', 'Ferrite bead')
SYMS['TestPoint'] = Sym('TestPoint', 'TP', [('1', '1', 'passive', 'T', 0)], single=True, desc='Test point')
SYMS['PWR_FLAG'] = Sym('PWR_FLAG', '#FLG', [('1', 'pwr', 'power_out', 'T', 0)], flag=True, desc='Power flag for ERC')

SYMS['JST_SH_6P'] = Sym('JST_SH_6P', 'J', side_pins([
    ('R', '1', 'GND', 'passive'), ('R', '2', '3V3', 'passive'), ('R', '3', 'SCL', 'passive'),
    ('R', '4', 'SDA', 'passive'), ('R', '5', 'TOF_INT', 'passive'), ('R', '6', 'TOF_LPN', 'passive'),
    ('R', 'MP', 'MP', 'passive')]), hw=6.35, desc='JST SH 1.0 mm 6-pin to Crabby mainboard')

SYMS['VL53L8CX'] = Sym('VL53L8CX', 'U', side_pins([
    ('L', 'C4', 'AVDD', 'power_in'), ('L', 'A3', 'IOVDD', 'power_in'), ('L', 'B7', 'CORE_1V8', 'power_in'),
    ('L', 'C1', 'SPI_I2C_N', 'input'), ('L', 'C2', 'NCS', 'input'), ('L', 'C5', 'MISO', 'no_connect'),
    ('L', 'A6', 'RSVD1', 'passive'), ('L', 'A7', 'RSVD2', 'passive'), ('L', 'C6', 'RSVD3', 'passive'),
    ('L', 'C3', 'GND', 'power_in'), ('L', 'C7', 'GND', 'power_in'), ('L', 'B4', 'THERMALPAD', 'power_in'),
    ('R', 'A2', 'LPn', 'input'), ('R', 'A4', 'SDA/MOSI', 'bidirectional'), ('R', 'A5', 'SCL/MCLK', 'input'),
    ('R', 'A1', 'GPIO1 (INT)', 'open_collector'), ('R', 'B1', 'GPIO2 (SYNC)', 'bidirectional')]),
    hw=11.43, desc='ST VL53L8CX 8x8 multizone ToF, LGA-16')

SYMS['AP2112K-1.8'] = Sym('AP2112K-1.8', 'U', side_pins([
    ('L', '1', 'VIN', 'power_in'), ('L', '3', 'EN', 'input'), ('L', '2', 'GND', 'power_in'),
    ('R', '5', 'VOUT', 'power_out'), ('R', '4', 'NC', 'no_connect')]),
    hw=6.35, desc='600 mA 1.8 V LDO, SOT-25')

SYMS['LSF0204'] = Sym('LSF0204', 'U', side_pins([
    ('L', '1', 'Vref_A', 'power_in'), ('L', '2', 'A1', 'bidirectional'), ('L', '3', 'A2', 'bidirectional'),
    ('L', '4', 'A3', 'bidirectional'), ('L', '5', 'A4', 'bidirectional'), ('L', '8', 'EN', 'input'),
    ('L', '7', 'GND', 'power_in'), ('L', '6', 'NC', 'no_connect'),
    ('R', '14', 'Vref_B', 'power_in'), ('R', '13', 'B1', 'bidirectional'), ('R', '12', 'B2', 'bidirectional'),
    ('R', '11', 'B3', 'bidirectional'), ('R', '10', 'B4', 'bidirectional'), ('R', '9', 'NC', 'no_connect')]),
    hw=6.35, desc='TI LSF0204 4-ch auto-direction level translator, TSSOP-14')

SYMS['TLV75530'] = Sym('TLV75530', 'U', SYMS['AP2112K-1.8'].pins,
                       hw=6.35, desc='TI TLV75530PDBVR 3.0 V OLED logic supply')
SYMS['TPS610995'] = Sym('TPS610995', 'U', side_pins([
    ('L', '6', 'VIN', 'power_in'), ('L', '4', 'EN', 'input'), ('L', '1', 'GND', 'power_in'),
    ('L', '7', 'EP', 'power_in'), ('R', '5', 'SW', 'passive'), ('R', '2', 'VOUT', 'power_out'),
    ('R', '3', 'FB', 'input')]), desc='TI TPS610995DRVR fixed 3.6 V synchronous boost')
SYMS['L'] = two('L', 'L', 'Shielded power inductor')
SYMS['BSS138DW'] = Sym('BSS138DW', 'Q', side_pins([
    ('L', '6', 'D2', 'passive'), ('L', '2', 'G2', 'input'), ('L', '3', 'D1', 'passive'),
    ('R', '1', 'S2', 'passive'), ('R', '5', 'G1', 'input'), ('R', '4', 'S1', 'passive')]),
    desc='Diodes BSS138DW dual NMOS, DS30203 top view')

OLED_PINS = [
    ('1', 'NC(GND)', 'passive'), ('2', 'C2N', 'passive'), ('3', 'C2P', 'passive'), ('4', 'C1P', 'passive'),
    ('5', 'C1N', 'passive'), ('6', 'VBAT', 'power_in'), ('7', 'NC', 'no_connect'), ('8', 'VSS', 'power_in'),
    ('9', 'VDD', 'power_in'), ('10', 'BS0', 'input'), ('11', 'BS1', 'input'), ('12', 'BS2', 'input'),
    ('13', 'CS#', 'input'), ('14', 'RES#', 'input'), ('15', 'D/C# (SA0)', 'input'),
    ('16', 'R/W#', 'input'), ('17', 'E/RD#', 'input'), ('18', 'D0 (SCL)', 'input'),
    ('19', 'D1 (SDA in)', 'bidirectional'), ('20', 'D2 (SDA out)', 'bidirectional'),
    ('21', 'D3', 'input'), ('22', 'D4', 'input'), ('23', 'D5', 'input'), ('24', 'D6', 'input'),
    ('25', 'D7', 'input'), ('26', 'IREF', 'no_connect'), ('27', 'VCOMH', 'passive'),
    ('28', 'VCC', 'passive'), ('29', 'VLSS', 'power_in'), ('30', 'NC(GND)', 'passive')]
SYMS['OLED_ZIF_30'] = Sym('OLED_ZIF_30', 'J', side_pins(
    [('L', *p) for p in OLED_PINS[:15]] + [('R', *p) for p in OLED_PINS[15:]] +
    [('L', '31', 'TAB1', 'passive'), ('R', '32', 'TAB2', 'passive')]),
    hw=12.7, desc='HC-FPC-0.5-30P-CSH20 upper contact ZIF for WEO012864DWPP3N00F00')


def write_symlib():
    out = ['(kicad_symbol_lib (version 20241209) (generator "build_face.py") (generator_version "1")']
    out += [s.lib_text() for s in SYMS.values()]
    out.append(')')
    (HERE / f'{LIB}.kicad_sym').write_text('\n'.join(out) + '\n')


# -------------------------------------------------------------- footprints
def pad(num, x, y, w, h, layers, shape='rect', ptype='smd', extra=''):
    return (f'\t(pad "{num}" {ptype} {shape} (at {n(x)} {n(y)}) (size {n(w)} {n(h)}) '
            f'(layers {layers}){extra})\n')


def fp_header(name, descr, tags, kind='smd'):
    return (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "build_face.py")\n\t(layer "F.Cu")\n'
            f'\t(descr "{descr}")\n\t(tags "{tags}")\n'
            f'\t(property "Reference" "REF**" (at 0 -3.2 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
            f'\t(property "Value" "{name}" (at 0 3.2 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n'
            f'\t(attr {kind})\n')


def line(layer, x1, y1, x2, y2, w=0.1):
    return f'\t(fp_line (start {n(x1)} {n(y1)}) (end {n(x2)} {n(y2)}) (stroke (width {w}) (type solid)) (layer "{layer}"))\n'


def rect(layer, x1, y1, x2, y2, w=0.1):
    return (f'\t(fp_rect (start {n(x1)} {n(y1)}) (end {n(x2)} {n(y2)}) (stroke (width {w}) (type solid)) '
            f'(fill no) (layer "{layer}"))\n')


def vl53_footprint():
    """ST DS14161 fig. 33, viewed through the top of the module.

    A row at +y, C row at -y, pin 1 side at +x (the sensor bottom view is mirrored).
    """
    s = fp_header('VL53L8CX_LGA16', 'ST VL53L8CX optical LGA16 6.4x3.0x1.75, land pattern per DS14161 Rev 12 fig. 33',
                  'VL53L8CX LGA16 ToF')
    s += rect('F.Fab', -3.2, -1.5, 3.2, 1.5)
    s += rect('F.CrtYd', -3.6, -1.9, 3.6, 1.9, 0.05)
    s += '\t(fp_circle (center 3.6 1.3) (end 3.75 1.3) (stroke (width 0.15) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    s += line('F.SilkS', -3.4, -1.7, 3.4, -1.7, 0.12) + line('F.SilkS', -3.4, 1.7, 3.4, 1.7, 0.12)
    layers = '"F.Cu" "F.Mask" "F.Paste"'
    for i in range(7):
        x = 2.25 - 0.75 * i
        s += pad(f'A{i + 1}', x, 1.0575, 0.5, 0.515, layers, 'roundrect', extra=' (roundrect_rratio 0.15)')
        s += pad(f'C{i + 1}', x, -1.0575, 0.5, 0.515, layers, 'roundrect', extra=' (roundrect_rratio 0.15)')
    s += pad('B1', 2.67, 0, 0.535, 0.515, layers, 'roundrect', extra=' (roundrect_rratio 0.15)')
    s += pad('B7', -2.67, 0, 0.535, 0.515, layers, 'roundrect', extra=' (roundrect_rratio 0.15)')
    s += pad('B4', 0, 0, 2.316, 1.2, '"F.Cu" "F.Mask"', 'rect')
    # Thermal pad: two paste windows, about 55 % coverage, so the LGA does not float on a solder pillow.
    for x in (-0.55, 0.55):
        s += pad('', x, 0, 0.9, 0.85, '"F.Paste"', 'rect')
    s += ')\n'
    return s


def zif_footprint():
    """HC-FPC-0.5-30P-CSH20 land drawing, entry towards +Y, pin 1 left.
    Signal numbers follow the glass (left to right). EasyEDA numbers them
    right to left, so its anchors use 31 - i for contacts only. HC specifies
    0.35 +/- 0.05 lands. Use the catalog 0.30 width and HC tab dimensions.
    """
    s = fp_header('HC-FPC-0.5-30P-CSH20', '30-way 0.5 mm upper contact slide ZIF, H=2 mm', 'OLED ZIF FPC')
    layers = '"F.Cu" "F.Paste" "F.Mask"'
    for i in range(30):
        s += pad(i + 1, -7.25 + 0.5*i, -0.95, 0.30, 1.80, layers)
    for num, x in [(31, -9.20), (32, 9.20)]:
        s += pad(num, x, 1.09, 2.50, 2.80, layers)
    s += rect('F.Fab', -10.30, -1.41, 10.30, 3.79)
    s += rect('F.CrtYd', -10.70, -2.10, 10.70, 4.04, 0.05)
    s += line('F.SilkS', -7.95, -1.75, -7.95, -1.15, 0.16)
    s += line('F.SilkS', -8.55, -1.45, -7.95, -1.45, 0.16)
    s += '\t(model "${KIPRJMOD}/CRABBYFACE.3dshapes/J2_envelope.step" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n'
    return s + ')\n'


def hole_footprint():
    """M1.6 clearance hole for the canopy posts: NPTH 1.7, post 4.4 on the front, screw head on the back."""
    s = fp_header('MountingHole_1.7mm_Post4.4', 'NPTH 1.7 mm for M1.6 self-tapping screw into a 4.4 mm canopy post; post on the front face, head on the back face',
                  'mounting hole NPTH M1.6 poka-yoke', 'through_hole board_only exclude_from_pos_files exclude_from_bom')
    s = s.replace('(at 0 -3.2 0) (layer "F.SilkS")', '(at 0 -3.2 0) (layer "F.Fab")')
    s += '\t(pad "" np_thru_hole circle (at 0 0) (size 1.7 1.7) (drill 1.7) (layers "*.Cu" "*.Mask"))\n'
    for layer, r in (('F.Fab', 2.2), ('B.Fab', 1.5), ('F.CrtYd', 2.5), ('B.CrtYd', 2.0)):
        w = 0.05 if 'CrtYd' in layer else 0.1
        s += f'\t(fp_circle (center 0 0) (end {r} 0) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}"))\n'
    s += ')\n'
    return s


def drv0006a():
    # TI DRV0006A, 4222173/D. Route EP to adjacent ground without open via barrels.
    s = fp_header('DRV0006A', 'TI WSON-6 2x2 mm, 0.65 pitch, EP 1x1.6', 'TPS610995')
    s += rect('F.Fab', -1, -1, 1, 1) + rect('F.CrtYd', -1.45, -1.25, 1.45, 1.25, 0.05)
    s += line('F.SilkS', -1.16, -1.13, -0.75, -1.13, 0.15)
    for i, y in enumerate((-0.65, 0, 0.65)):
        for pin, x in ((i + 1, -0.975), (6 - i, 0.975)):
            s += pad(str(pin), x, y, 0.45, 0.30, '"F.Cu" "F.Mask" "F.Paste"',
                     'roundrect', extra=' (roundrect_rratio 0.166667)')
    s += pad('7', 0, 0, 1, 1.6, '"F.Cu" "F.Mask"')
    for y in (-0.45, 0.45):
        s += pad('', 0, y, 1, 0.7, '"F.Paste"', 'roundrect', extra=' (roundrect_rratio 0.071429)')
    s += ('\t(model "${KICAD10_3DMODEL_DIR}/Package_SON.3dshapes/'
          'WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm.step" (offset (xyz 0 0 0)) '
          '(scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))\n')
    return s + ')\n'


STOCK_FP = {
    'SOT-363_SC-70-6': 'Package_TO_SOT_SMD',
    'L_Sunlord_SWPA3015S': 'Inductor_SMD',
    'R_0603_1608Metric': 'Resistor_SMD',
    'C_0603_1608Metric': 'Capacitor_SMD',
    'L_0603_1608Metric': 'Inductor_SMD',
    'SOT-23-5': 'Package_TO_SOT_SMD',
    'TSSOP-14_4.4x5mm_P0.65mm': 'Package_SO',
    'JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal': 'Connector_JST',
    'TestPoint_Pad_D1.0mm': 'TestPoint',
}


def write_footprints():
    d = HERE / f'{LIB}.pretty'
    d.mkdir(exist_ok=True)
    (d / 'DRV0006A.kicad_mod').write_text(drv0006a())
    for name, lib in STOCK_FP.items():
        shutil.copy(STOCK / f'{lib}.pretty' / f'{name}.kicad_mod', d / f'{name}.kicad_mod')
    (d / 'VL53L8CX_LGA16.kicad_mod').write_text(vl53_footprint())
    (d / 'HC-FPC-0.5-30P-CSH20.kicad_mod').write_text(zif_footprint())
    (d / 'MountingHole_1.7mm_Post4.4.kicad_mod').write_text(hole_footprint())
    (HERE / 'sym-lib-table').write_text(
        f'(sym_lib_table (version 7) (lib (name "{LIB}")(type "KiCad")(uri "${{KIPRJMOD}}/{LIB}.kicad_sym")(options "")(descr "Crabby Faceboard")))\n')
    (HERE / 'fp-lib-table').write_text(
        f'(fp_lib_table (version 7) (lib (name "{LIB}")(type "KiCad")(uri "${{KIPRJMOD}}/{LIB}.pretty")(options "")(descr "Crabby Faceboard")))\n')


# --------------------------------------------------------------- schematic
parts = []      # placed symbols
wires = []
labels = []
texts = []


def place(sym, ref, value, fp, x, y, nets, props=None, dnp=False):
    """nets: {pin number: net name}.  Pins without an entry get no stub (NC types)."""
    x, y = round(round(x / 1.27) * 1.27, 4), round(round(y / 1.27) * 1.27, 4)
    parts.append(dict(sym=SYMS[sym], ref=ref, value=value, fp=fp, x=x, y=y, nets=nets, props=props or {}, dnp=dnp))


def stub(px, py, outward, net, ref, num):
    dx, dy = outward
    ex, ey = px + 2.54 * dx, py + 2.54 * dy
    wires.append(f'(wire (pts (xy {n(px)} {n(py)}) (xy {n(ex)} {n(ey)})) (stroke (width 0) (type default)) (uuid "{uid("w", ref, num)}"))')
    ang = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[(dx, dy)]
    just = 'right bottom' if ang in (180, 270) else 'left bottom'
    labels.append(f'(label "{net}" (at {n(ex)} {n(ey)} {ang}) (effects (font (size 1.27 1.27)) (justify {just})) (uuid "{uid("l", ref, num)}"))')


def text(x, y, s, size=1.8, bold=False):
    s = s.replace('"', "'")
    texts.append(f'(text "{s}" (exclude_from_sim no) (at {n(x)} {n(y)} 0) (effects (font (size {size} {size}){" bold" if bold else ""}) '
                 f'(justify left top)) (uuid "{uid("t", x, y, s[:20])}"))')


def sch_text():
    o = []
    for p in parts:
        s, ref = p['sym'], p['ref']
        x, y = p['x'], p['y']
        lib_id = f'{LIB}:{s.name}'
        props = {'LCSC': '', 'MPN': '', 'Process': ''}
        props.update(p['props'])
        top = 5.08 if s.two_term else s.half_h + 1.27
        if s.two_term:
            ref_at, val_at, rot = (x + 3.4, y), (x - 3.4, y), ' 90'
        else:
            ref_at, val_at, rot = (x, y - top), (x, y + top), ' 0'
        hid = ' (hide yes)' if s.flag else ''
        prop = [f'(property "Reference" "{ref}" (at {n(ref_at[0])} {n(ref_at[1])}{rot}) (effects (font (size 1.27 1.27)){hid}))',
                f'(property "Value" "{p["value"]}" (at {n(val_at[0])} {n(val_at[1])}{rot}) (effects (font (size 1.27 1.27)){hid}))',
                f'(property "Footprint" "{p["fp"]}" (at {n(x)} {n(y)} 0) {HIDE})',
                f'(property "Datasheet" "~" (at {n(x)} {n(y)} 0) {HIDE})']
        for k, v in props.items():
            prop.append(f'(property "{k}" "{v}" (at {n(x)} {n(y)} 0) {HIDE})')
        pins = ''.join(f'(pin "{pin[0]}" (uuid "{uid("pin", ref, pin[0])}"))' for pin in s.pins)
        o.append(f'(symbol (lib_id "{lib_id}") (at {n(x)} {n(y)} 0) (unit 1) (exclude_from_sim no) '
                 f'(in_bom {"no" if s.point else "yes"}) (on_board {"no" if s.flag else "yes"}) (dnp {"yes" if p["dnp"] else "no"}) '
                 f'(uuid "{uid("sym", ref)}") ' + ''.join(prop) + ' ' + pins +
                 f' (instances (project "crabby-face" (path "/{ROOT}" (reference "{ref}") (unit 1)))))')
        for pin in s.pins:
            num = pin[0]
            if num not in p['nets']:
                continue
            px, py = s.pin_pos(pin)
            sx, sy = x + px, y - py
            if s.two_term or s.point:
                outward = (0, -1) if pin[4] == 0 else (0, 1)
            else:
                outward = (-1, 0) if pin[3] == 'L' else (1, 0)
            stub(sx, sy, outward, p['nets'][num], ref, num)
    return o


ROOT = uid('root')


def build_schematic():
    FP_R, FP_C = f'{LIB}:R_0603_1608Metric', f'{LIB}:C_0603_1608Metric'
    FP_L = f'{LIB}:L_0603_1608Metric'
    FP_TP = f'{LIB}:TestPoint_Pad_D1.0mm'
    c10u = dict(LCSC='C19702', MPN='CL10A106KP8NNNC', Process='Back SMT')
    c1u = dict(LCSC='C15849', MPN='CL10A105KB8NNNC', Process='Back SMT')
    c2u2 = dict(LCSC='C23630', MPN='CL10A225KO8NNNC', Process='Back SMT')
    c100n = dict(LCSC='C14663', MPN='CC0603KRX7R9BB104', Process='Back SMT')
    r = lambda v, l, m, proc='Back SMT': dict(LCSC=l, MPN=m, Process=proc)
    r2k2 = r('2.2k', 'C4190', '0603WAF2201T5E')
    r47k = r('47k', 'C25819', '0603WAF4702T5E')
    r10k = r('10k', 'C25804', '0603WAF1002T5E')

    text(10, 8, 'Crabby Faceboard - Winstar WEO012864D bare OLED + ST VL53L8CX 8x8 ToF', 3.2, True)
    text(10, 14, 'J1 to A3 J7, JST-SH 6-pin, 1:1: GND, 3V3, SCL (IO18), SDA (IO17), INT (IO15), LPn (IO16). 3.3 V logic.', 1.6)
    text(10, 18, 'The VL53L8CX needs AVDD 3.3 V, CORE_1V8 1.8 V and IOVDD 1.8 V (abs max 1.98 V). U2 makes 1.8 V, U3 translates SDA, SCL, INT and LPn between the 1.8 V sensor bus and the 3.3 V host.', 1.6)

    # ---- connector and input power (left)
    text(10, 30, '1. Mainboard connector and power', 2.2, True)
    place('JST_SH_6P', 'J1', 'SM06B-SRSS-TB', f'{LIB}:JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal', 50.8, 55.88,
          {'1': 'GND', '2': '3V3', '3': 'SCL', '4': 'SDA', '5': 'TOF_INT', '6': 'TOF_LPN', 'MP': 'GND'},
          dict(LCSC='C160405', MPN='SM06B-SRSS-TB(LF)(SN)', Process='Back SMT'))
    place('C', 'C1', '10uF', FP_C, 15.24, 73.66, {'1': '3V3', '2': 'GND'}, c10u)
    place('FerriteBead', 'FB1', 'GZ1608D601TF', FP_L, 33.02, 73.66, {'1': '3V3', '2': 'AVDD'},
          dict(LCSC='C1002', MPN='GZ1608D601TF', Process='Front SMT'))
    place('C', 'C4', '10uF', FP_C, 50.8, 73.66, {'1': 'AVDD', '2': 'GND'}, dict(c10u, Process='Front SMT'))
    place('C', 'C5', '100nF', FP_C, 66.04, 73.66, {'1': 'AVDD', '2': 'GND'}, dict(c100n, Process='Front SMT'))
    place('PWR_FLAG', '#FLG1', 'PWR_FLAG', '', 20.32, 91.44, {'1': '3V3'})
    place('PWR_FLAG', '#FLG2', 'PWR_FLAG', '', 30.48, 91.44, {'1': 'GND'})
    place('PWR_FLAG', '#FLG3', 'PWR_FLAG', '', 40.64, 91.44, {'1': 'AVDD'})
    text(10, 100, 'FB1 + C4/C5 keep OLED charge-pump ripple out of AVDD and VCSEL pulses out of 3V3.', 1.4)

    # ---- 1.8 V LDO
    text(10, 112, '2. 1.8 V rail (CORE_1V8 + IOVDD + level-shifter low side)', 2.2, True)
    place('AP2112K-1.8', 'U2', 'AP2112K-1.8TRG1', f'{LIB}:SOT-23-5', 50.8, 135.0 - 0.0, {'1': '3V3', '3': '3V3', '2': 'GND', '5': '1V8'},
          dict(LCSC='C176944', MPN='AP2112K-1.8TRG1', Process='Back SMT'))
    place('C', 'C2', '1uF', FP_C, 22.86, 135.0, {'1': '3V3', '2': 'GND'}, c1u)
    place('C', 'C3', '1uF', FP_C, 78.74, 135.0, {'1': '1V8', '2': 'GND'}, c1u)
    place('TestPoint', 'TP1', '3V3', FP_TP, 22.86, 152.4, {'1': '3V3'}, dict(Process='Bare pad'))
    place('TestPoint', 'TP2', '1V8', FP_TP, 38.1, 152.4, {'1': '1V8'}, dict(Process='Bare pad'))
    place('TestPoint', 'TP3', 'GND', FP_TP, 53.34, 152.4, {'1': 'GND'}, dict(Process='Bare pad'))

    # ---- level shifter (middle)
    text(135, 30, '3. Level translation 3.3 V host <-> 1.8 V sensor', 2.2, True)
    place('LSF0204', 'U3', 'LSF0204PWR', f'{LIB}:TSSOP-14_4.4x5mm_P0.65mm', 165.1, 71.12,
          {'1': '1V8', '2': 'SDA_1V8', '3': 'SCL_1V8', '4': 'INT_1V8', '5': 'LPN_1V8', '8': '1V8', '7': 'GND',
           '14': '3V3', '13': 'SDA', '12': 'SCL', '11': 'TOF_INT', '10': 'TOF_LPN'},
          dict(LCSC='C202288', MPN='LSF0204PWR', Process='Back SMT'))
    place('C', 'C8', '100nF', FP_C, 134.62, 99.06, {'1': '1V8', '2': 'GND'}, c100n)
    place('C', 'C9', '100nF', FP_C, 144.78, 99.06, {'1': '3V3', '2': 'GND'}, c100n)
    place('R', 'R8', '10k', FP_R, 195.58, 99.06, {'1': '3V3', '2': 'TOF_INT'}, r10k)
    place('R', 'R9', '10k', FP_R, 205.74, 99.06, {'1': '3V3', '2': 'TOF_LPN'}, r10k)
    text(135, 128, 'LSF0204 is a pass-gate translator: EN is tied to Vref_A (always on), Vref_A = 1.8 V <= Vref_B - 0.8 V.', 1.4)
    text(135, 132, 'SDA/SCL host pull-ups (4k7) live on the mainboard (R51/R52); only INT and LPn get 10k here.', 1.4)

    # ---- ToF (right top)
    text(240, 30, '4. ST VL53L8CX (I2C mode, address 0x29)', 2.2, True)
    place('VL53L8CX', 'U1', 'VL53L8CXV0GC/1', f'{LIB}:VL53L8CX_LGA16', 276.86, 78.74,
          {'C4': 'AVDD', 'A3': '1V8', 'B7': '1V8', 'C1': 'SPI_I2C_N', 'C2': 'NCS', 'A6': 'GND', 'A7': 'GND',
           'C6': 'GND', 'C3': 'GND', 'C7': 'GND', 'B4': 'GND',
           'A2': 'LPN_1V8', 'A4': 'SDA_1V8', 'A5': 'SCL_1V8', 'A1': 'INT_1V8', 'B1': 'SYNC_1V8'},
          dict(LCSC='C7386355', MPN='VL53L8CXV0GC/1', Process='Front SMT (Standard PCBA)'))
    place('C', 'C6', '100nF', FP_C, 241.3, 106.68, {'1': '1V8', '2': 'GND'}, dict(c100n, Process='Front SMT'))
    place('C', 'C7', '100nF', FP_C, 251.46, 106.68, {'1': '1V8', '2': 'GND'}, dict(c100n, Process='Front SMT'))
    place('R', 'R1', '2.2k', FP_R, 322.58, 60.96, {'1': '1V8', '2': 'SDA_1V8'}, r2k2)
    place('R', 'R2', '2.2k', FP_R, 332.74, 60.96, {'1': '1V8', '2': 'SCL_1V8'}, r2k2)
    place('R', 'R3', '47k', FP_R, 342.9, 60.96, {'1': '1V8', '2': 'INT_1V8'}, r47k)
    place('R', 'R4', '47k', FP_R, 353.06, 60.96, {'1': '1V8', '2': 'LPN_1V8'}, r47k)
    place('R', 'R5', '47k', FP_R, 363.22, 60.96, {'1': '1V8', '2': 'SYNC_1V8'}, r47k)
    place('R', 'R6', '47k', FP_R, 241.3, 142.0, {'1': 'SPI_I2C_N', '2': 'GND'}, r47k)
    place('R', 'R7', '47k', FP_R, 251.46, 142.0, {'1': 'NCS', '2': 'GND'}, r47k)
    place('TestPoint', 'TP4', 'SDA_1V8', FP_TP, 322.58, 106.68, {'1': 'SDA_1V8'}, dict(Process='Bare pad'))
    place('TestPoint', 'TP5', 'SCL_1V8', FP_TP, 332.74, 106.68, {'1': 'SCL_1V8'}, dict(Process='Bare pad'))
    text(240, 160, 'MISO (C5) is left open in I2C mode. SPI_I2C_N and NCS are pulled low (I2C). LPn defaults high (enabled).', 1.4)
    text(240, 164, 'Pull-ups per ST DS14161 fig. 5: 2.2k on SDA/SCL, 47k on GPIO1 (INT), GPIO2 (SYNC) and LPn. AVDD bulk 10uF >= ST 4.7uF.', 1.4)

    # ---- OLED (bottom)
    text(10, 170, '5. Winstar WEO012864DWPP3N00F00 via J2 (SSD1306, internal charge pump, I2C 0x3C): VDD 2.8-3.3 V, VBAT 3.3-4.2 V, VCC 7.5 V generated on-glass', 2.2, True)
    place('OLED_ZIF_30', 'J2', 'HC-FPC-0.5-30P-CSH20', f'{LIB}:HC-FPC-0.5-30P-CSH20', 100.0, 225.0,
          {'1': 'GND', '2': 'C2N', '3': 'C2P', '4': 'C1P', '5': 'C1N', '6': '3V6', '8': 'GND', '9': '3V0',
           '10': 'GND', '11': '3V0', '12': 'GND', '13': 'GND', '14': 'OLED_RES', '15': 'GND', '16': 'GND', '17': 'GND',
           '18': 'SCL_O', '19': 'SDA_O', '20': 'SDA_O', '21': 'GND', '22': 'GND', '23': 'GND', '24': 'GND', '25': 'GND',
           '27': 'VCOMH', '28': 'VCC_OLED', '29': 'GND', '30': 'GND', '31': 'GND', '32': 'GND'},
          dict(LCSC='C19273955', MPN='HC-FPC-0.5-30P-CSH20', Process='Front SMT'))
    place('C', 'C10', '2.2uF', FP_C, 180.0, 190.0, {'1': 'C1P', '2': 'C1N'}, c2u2)
    place('C', 'C11', '2.2uF', FP_C, 190.0, 190.0, {'1': 'C2P', '2': 'C2N'}, c2u2)
    place('C', 'C12', '1uF', FP_C, 200.0, 190.0, {'1': '3V6', '2': 'GND'}, c1u)
    place('C', 'C13', '1uF', FP_C, 210.0, 190.0, {'1': '3V0', '2': 'GND'}, c1u)
    place('C', 'C14', '1uF', FP_C, 220.0, 190.0, {'1': 'VCOMH', '2': 'GND'}, c1u)
    place('C', 'C15', '1uF', FP_C, 230.0, 190.0, {'1': 'VCC_OLED', '2': 'GND'}, c1u)
    place('R', 'R11', '10k', FP_R, 195.58, 226.0, {'1': '3V0', '2': 'OLED_RES'}, r10k)
    place('C', 'C16', '1uF', FP_C, 205.74, 226.0, {'1': 'OLED_RES', '2': 'GND'}, c1u)
    text(175, 245, 'C10/C11 flying caps 2.2uF, C12 VBAT, C13 VDD, C14 VCOMH, C15 VCC (1uF, 50 V rated), pin 26 open for internal IREF (AD 30).', 1.4)
    text(175, 249, 'I2C mode: BS0=0, BS1=1, BS2=0; D1 and D2 tied to SDA, D0 = SCL, D/C#=SA0=0 -> 0x3C, CS#, R/W#, E/RD# low. RES# = 10k/1uF power-on reset.', 1.4)
    text(175, 253, 'Pins 1 and 30 are mechanical support pins and must go to GND. Pin 7 is NC.', 1.4)

    text(254, 178, '6. OLED rails and open-drain bus isolation', 2.2, True)
    place('TLV75530', 'U5', 'TLV75530PDBVR', f'{LIB}:SOT-23-5', 286, 197,
          {'1': '3V3', '2': 'GND', '3': '3V3', '5': '3V0'},
          dict(LCSC='C507268', MPN='TLV75530PDBVR', Process='Back SMT'))
    for i, net in enumerate(('3V3', '3V0')):
        place('C', f'C{17+i}', '2.2uF', FP_C, 311 + 13*i, 197, {'1': net, '2': 'GND'}, c2u2)
    place('TPS610995', 'U6', 'TPS610995DRVR', f'{LIB}:DRV0006A', 286, 226,
          {'1': 'GND', '2': '3V6', '3': 'GND', '4': '3V0', '5': 'SW_O', '6': '3V3', '7': 'GND'},
          dict(LCSC='C2071098', MPN='TPS610995DRVR', Process='Back SMT'))
    place('L', 'L1', '2.2uH', f'{LIB}:L_Sunlord_SWPA3015S', 311, 226, {'1': 'SW_O', '2': '3V3'},
          dict(LCSC='C43389', MPN='SWPA3015S2R2MT', Process='Back SMT'))
    for i, net in enumerate(('3V3', '3V6', '3V6')):
        place('C', f'C{19+i}', '10uF', FP_C, 324 + 12*i, 226, {'1': net, '2': 'GND'}, c10u)
    place('BSS138DW', 'Q1', 'BSS138DW-7-F', f'{LIB}:SOT-363_SC-70-6', 359, 197,
          {'1': 'SDA_O', '2': '3V0', '3': 'SCL', '4': 'SCL_O', '5': '3V0', '6': 'SDA'},
          dict(LCSC='C154900', MPN='BSS138DW-7-F', Process='Back SMT'))
    for i, net in enumerate(('SDA_O', 'SCL_O')):
        place('R', f'R{12+i}', '4.7k', FP_R, 385 + 13*i, 197, {'1': '3V0', '2': net},
              r('4.7k', 'C23162', '0603WAF4701T5E'))
    text(175, 257, 'U5 supplies VDD, BS1, reset and Q1 gates. U6 supplies only VBAT. Check start-up and ripple at C12/C13.', 1.4)
    body = parts and sch_text()
    lib_syms = ''.join(s.lib_text().replace(f'(symbol "{s.name}"', f'(symbol "{LIB}:{s.name}"', 1) for s in SYMS.values())
    head = (f'(kicad_sch (version 20250114) (generator "build_face.py") (generator_version "1") (uuid "{ROOT}") (paper "A3") '
            '(title_block (title "Crabby Faceboard") (date "2026-12-16") (rev "C") (company "Crabby") '
            '(comment 1 "WEO012864D OLED + VL53L8CX ToF, single JST-SH 6-pin to mainboard"))')
    out = [head, f'(lib_symbols {lib_syms})']
    out += body + wires + labels + texts
    out.append('(sheet_instances (path "/" (page "1"))) (embedded_fonts no))')
    (HERE / 'crabby-face.kicad_sch').write_text('\n'.join(out) + '\n')


def write_project():
    """Project file: JLCPCB 4-layer Standard rules (0.20 mm minimum track/space,
    0.30/0.60 mm vias, 0.5 mm hole to hole) and a Power net class."""
    import json
    cls = dict(bus_width=12, diff_pair_gap=0.25, diff_pair_via_gap=0.25, diff_pair_width=0.2, line_style=0,
               microvia_diameter=0.3, microvia_drill=0.1, pcb_color='rgba(0, 0, 0, 0.000)',
               schematic_color='rgba(0, 0, 0, 0.000)', tuning_profile='', via_diameter=0.6, via_drill=0.3,
               wire_width=6, clearance=0.2)
    pro = {
        'board': {'design_settings': {
            'defaults': {'board_outline_line_width': 0.05, 'copper_line_width': 0.2, 'silk_line_width': 0.15,
                         'silk_text_size_h': 1.0, 'silk_text_size_v': 1.0, 'silk_text_thickness': 0.15},
            'rules': {'max_error': 0.005, 'min_clearance': 0.20, 'min_connection': 0.0,
                      'min_copper_edge_clearance': 0.3, 'min_groove_width': 0.0, 'min_hole_clearance': 0.25,
                      'min_hole_to_hole': 0.5, 'min_microvia_diameter': 0.2, 'min_microvia_drill': 0.1,
                      'min_resolved_spokes': 2, 'min_silk_clearance': 0.15, 'min_text_height': 1.0,
                      'min_text_thickness': 0.15, 'min_through_hole_diameter': 0.3, 'min_track_width': 0.20,
                      'min_via_annular_width': 0.13, 'min_via_diameter': 0.6,
                      'solder_mask_to_copper_clearance': 0.0, 'use_height_for_length_calcs': True},
            'track_widths': [0.0, 0.2, 0.25, 0.3, 0.5], 'via_dimensions': [{'diameter': 0.0, 'drill': 0.0},
                                                                           {'diameter': 0.6, 'drill': 0.3}],
            'meta': {'version': 2}}},
        'meta': {'filename': 'crabby-face.kicad_pro', 'version': 3},
        'net_settings': {'classes': [dict(cls, name='Default', priority=2147483647, track_width=0.2),
                                     dict(cls, name='Power', priority=1, track_width=0.3),
                                     dict(cls, name='Supply', priority=0, track_width=0.3)],
                         'meta': {'version': 5}, 'net_colors': {}, 'netclass_assignments': {},
                         # Supply = the plane nets (GND on In1, 3V3/1V8 split on In2).  build_pcb.py fans
                         # them out itself; Freerouting 2.5 only routes the signal nets.
                         'netclass_patterns': [{'netclass': 'Power', 'pattern': n}
                                               for n in ('/AVDD', '/VCC_OLED', '/VCOMH', '/3V6', '/SW_O')]
                         + [{'netclass': 'Supply', 'pattern': n} for n in ('/GND', '/3V3', '/1V8')]},
        'schematic': {'drawing': {'default_text_size': 1.27}, 'legacy_lib_dir': '', 'legacy_lib_list': []},
        'sheets': [[ROOT, 'Root']],
        'text_variables': {},
    }
    (HERE / 'crabby-face.kicad_pro').write_text(json.dumps(pro, indent=2) + '\n')


if __name__ == '__main__':
    write_symlib()
    write_footprints()
    build_schematic()
    write_project()
    print('written')

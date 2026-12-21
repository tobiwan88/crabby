"""Generate crabby-face.kicad_pcb (Crabby Faceboard Rev D) from the schematic netlist.

Board frame used everywhere in this file and in the README hand-off table:
origin at the lower-left corner of the board seen from the FRONT (ToF side),
+X right, +Y up, millimetres.  CAD frame: world x = X - 18, world Z = Y + 56,
front face at world y = -33.5 (see config/crabby.json "face").

Run with KiCad's Python:
    PY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
    $PY build_pcb.py            # place, import the committed route (crabby-face.ses), pour, save
    $PY build_pcb.py --route    # write a separate routing candidate for manual review

--route needs Java and the Freerouting 2.5.0 JAR (FREEROUTING_JAR, JAVA env vars).
"""
import math
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pcbnew as P

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_face  # noqa: E402  (footprint + project generators)

KICAD_CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
SCH = HERE / 'crabby-face.kicad_sch'
PCB = HERE / 'crabby-face.kicad_pcb'
SES = HERE / 'crabby-face.ses'
LIB = HERE / 'CRABBYFACE.pretty'
JAR = os.environ.get('FREEROUTING_JAR', str(Path.home() / 'Documents/worskpace/desk_notifier/hardware/.tools/freerouting-2.5.0/freerouting-2.5.0.jar'))
JAVA = os.environ.get('JAVA', '/opt/homebrew/opt/openjdk/bin/java')  # Freerouting 2.5 needs Java >= 25

# ------------------------------------------------------------------ geometry
W, H = 36.0, 24.0          # outline
R_CORNER = 1.0
OX, OY = 100.0, 100.0      # KiCad position of the board-frame origin (lower-left corner)
NOTCH = dict(x0=34.4, y0=15.0, y1=17.0, r=0.5)   # poka-yoke key notch in the right edge
HOLES = [(2.0, 2.0), (34.0, 2.0), (2.0, 21.5), (30.0, 21.5)]  # = config face.posts, 4th hole moved in 4 mm
HOLE_D = 1.7
POST_KEEPOUT_D = 5.0       # front: 4.4 mm post + margin
HEAD_KEEPOUT_D = 4.0       # back: M1.6 pan head 3.0 mm + margin
U1_XY = (18.0, 21.5)       # ToF optical centre (package centre)
J1_XY = (6.6, 14.0)        # JST-SH footprint origin; mouth faces -Y (down, toward mainboard)
# In2 split: 1V8 island (sensor, translator A side + EN, LDO output, pull-ups) and 3V3 around it, 0.3 mm gap
ISLAND_1V8 = [(14.0, 24.0), (29.0, 24.0), (29.0, 12.8), (21.6, 12.8), (21.6, 8.6), (17.6, 8.6), (17.6, 16.5),
              (14.0, 16.5)]
V3_PLANE = [(0, 0), (W, 0), (W, H), (29.3, H), (29.3, 12.5), (21.9, 12.5), (21.9, 8.3), (17.3, 8.3), (17.3, 16.2),
            (13.7, 16.2), (13.7, H), (0, H)]


def K(x, y):
    return P.VECTOR2I(P.FromMM(OX + x), P.FromMM(OY - y))


def L(v):
    return (round(P.ToMM(v.x) - OX, 4), round(OY - P.ToMM(v.y), 4))


# ------------------------------------------------------------------ placement
# ref: (X, Y, rotation deg as seen from the front, side)
PLACE = {
    # front (ToF side)
    'U1': (*U1_XY, 0, 'F'),
    'C5': (12.9, 21.5, 270, 'F'),     # AVDD 100 nF
    'C4': (11.3, 21.5, 270, 'F'),     # AVDD 10 uF
    'FB1': (9.7, 21.5, 90, 'F'),     # 3V3 -> AVDD
    'C6': (14.6, 17.4, 270, 'F'),     # CORE_1V8 100 nF
    'C7': (18.75, 16.8, 270, 'F'),    # IOVDD 100 nF
    'J2': (18.0, 1.95, 0, 'F'),
    'R14': (25.35, 5.1, 0, 'F'),
    # back
    'J1': (*J1_XY, 180, 'B'),
    'U3': (17.5, 11.5, 180, 'B'),
    'U2': (26.5, 11.5, 180, 'B'),
    'C2': (26.5, 8.9, 0, 'B'),
    'C3': (26.5, 14.4, 0, 'B'),
    'C8': (22.6, 13.5, 90, 'B'),
    'C9': (15.6, 15.6, 0, 'B'),
    'C1': (5.6, 18.4, 0, 'B'),
    'R8': (12.9, 9.4, 90, 'B'),
    'R9': (12.9, 12.6, 90, 'B'),
    'R1': (22.6, 17.4, 90, 'B'),
    'R2': (24.1, 17.4, 90, 'B'),
    'R3': (25.6, 17.4, 90, 'B'),
    'R4': (27.1, 17.4, 90, 'B'),
    'R7': (24.6, 20.0, 0, 'B'),
    'R5': (24.6, 21.5, 180, 'B'),
    'R6': (24.6, 23.0, 0, 'B'),
    'C11': (8.9, 5.6, 180, 'B'),
    'C10': (12.0, 5.6, 0, 'B'),
    'C12': (14.3, 5.85, 270, 'B'),
    'C13': (15.8, 5.85, 270, 'B'),
    'R11': (17.3, 5.85, 270, 'B'),
    'C16': (18.8, 5.85, 90, 'B'),
    'C14': (26.05, 5.85, 90, 'B'),
    'C15': (27.8, 5.85, 90, 'B'),
    'U5': (31.7, 8.6, 180, 'B'),
    'C17': (33.0, 11.25, 180, 'B'),
    'C18': (30.225, 6.05, 0, 'B'),
    'U6': (12.2, 20.75, 180, 'B'),
    'L1': (8.75, 21.73, 180, 'B'),
    'C19': (12.2, 23.2, 0, 'B'),
    'C20': (14.7, 21.975, 90, 'B'),
    'C21': (17.55, 21.975, 90, 'B'),
    'Q1': (21.5, 5.95, 180, 'B'),
    'R12': (32.0, 13.05, 0, 'B'),
    'R13': (32.0, 14.65, 0, 'B'),
    # test points: bare 1.0 mm pads in one labelled row on the open front face
    'TP1': (10.0, 9.8, 0, 'F'),     # 3V3
    'TP2': (19.6, 9.8, 0, 'F'),     # 1V8 (over the In2 1V8 island)
    'TP3': (15.2, 9.8, 0, 'F'),     # GND
    'TP4': (22.2, 9.8, 0, 'F'),     # SDA_1V8
    'TP5': (24.8, 9.8, 0, 'F'),     # SCL_1V8
}


def netlist():
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / 'net.xml'
        subprocess.run([KICAD_CLI, 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', str(xml), str(SCH)],
                       check=True, capture_output=True)
        root = ET.parse(xml).getroot()
    comps = {}
    for c in root.find('components'):
        fp = c.findtext('footprint')
        if not fp:
            continue
        fields = {f.get('name'): (f.text or '') for f in c.find('fields')}
        comps[c.get('ref')] = dict(value=c.findtext('value'), fp=fp.split(':')[1], fields=fields,
                                   tstamp=c.findtext('tstamps'))
    pins = {}
    for net in root.find('nets'):
        name = net.get('name')
        for node in net:
            pins[(node.get('ref'), node.get('pin'))] = name
    return comps, pins


# ------------------------------------------------------------------ helpers
class Builder:
    def __init__(self):
        self.b = P.NewBoard(str(PCB))
        self.nets = {}

    def net(self, name):
        if not name.startswith(('/', 'unconnected')):
            name = '/' + name
        if name not in self.nets:
            ni = P.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.nets[name] = ni
        return self.nets[name]

    def seg(self, layer, pts, w=0.05):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            s = P.PCB_SHAPE(self.b, P.SHAPE_T_SEGMENT)
            s.SetStart(K(x1, y1)); s.SetEnd(K(x2, y2))
            s.SetLayer(layer); s.SetWidth(P.FromMM(w))
            self.b.Add(s)

    def arc(self, layer, start, mid, end, w=0.05):
        s = P.PCB_SHAPE(self.b, P.SHAPE_T_ARC)
        s.SetArcGeometry(K(*start), K(*mid), K(*end))
        s.SetLayer(layer); s.SetWidth(P.FromMM(w))
        self.b.Add(s)

    def circle(self, layer, c, r, w=0.15, fill=False):
        s = P.PCB_SHAPE(self.b, P.SHAPE_T_CIRCLE)
        s.SetCenter(K(*c)); s.SetEnd(K(c[0] + r, c[1]))
        s.SetLayer(layer); s.SetWidth(P.FromMM(w)); s.SetFilled(fill)
        self.b.Add(s)

    def poly(self, layer, pts, fill=True):
        s = P.PCB_SHAPE(self.b, P.SHAPE_T_POLY)
        s.SetPolyPoints([K(x, y) for x, y in pts])
        s.SetLayer(layer); s.SetWidth(0); s.SetFilled(fill)
        self.b.Add(s)

    def text(self, layer, s, x, y, size=1.0, th=0.15, rot=0, just=None):
        t = P.PCB_TEXT(self.b)
        t.SetText(s); t.SetLayer(layer)
        t.SetTextSize(P.VECTOR2I(P.FromMM(size), P.FromMM(size)))
        t.SetTextThickness(P.FromMM(th))
        t.SetPosition(K(x, y))
        t.SetTextAngleDegrees(rot)
        if just == 'left':
            t.SetHorizJustify(P.GR_TEXT_H_ALIGN_LEFT)
        elif just == 'right':
            t.SetHorizJustify(P.GR_TEXT_H_ALIGN_RIGHT)
        if layer == P.B_SilkS:
            t.SetMirrored(True)
        self.b.Add(t)
        return t

    def text_above(self, layer, s, x, ybottom, size=1.0, rot=90):
        """Text whose bounding box starts at ybottom and grows upward, whatever the mirroring."""
        t = self.text(layer, s, x, ybottom + 5, size, rot=rot)
        bb = t.GetBoundingBox()
        t.Move(P.VECTOR2I(0, P.FromMM(OY - ybottom) - bb.GetBottom()))
        return t

    def track(self, net, layer, pts, w=0.2):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            t = P.PCB_TRACK(self.b)
            t.SetStart(K(x1, y1)); t.SetEnd(K(x2, y2))
            t.SetWidth(P.FromMM(w)); t.SetLayer(layer)
            t.SetNet(self.net(net)); t.SetLocked(True)
            self.b.Add(t)

    def via(self, net, x, y, d=0.6, drill=0.3):
        v = P.PCB_VIA(self.b)
        v.SetPosition(K(x, y)); v.SetWidth(P.FromMM(d)); v.SetDrill(P.FromMM(drill))
        v.SetViaType(P.VIATYPE_THROUGH)
        v.SetLayerPair(P.F_Cu, P.B_Cu)
        v.SetNet(self.net(net)); v.SetLocked(True)
        self.b.Add(v)
        return v

    def zone(self, layer, net, pts, prio=0, rule=None, holes=(), name=''):
        z = P.ZONE(self.b)
        z.SetLayer(layer)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(P.FromMM(OX + x), P.FromMM(OY - y))
        for hole in holes:
            ol.NewHole()
            for x, y in hole:
                ol.Append(P.FromMM(OX + x), P.FromMM(OY - y), 0, 0)
        if rule:
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks('tracks' in rule)
            z.SetDoNotAllowVias('vias' in rule)
            z.SetDoNotAllowPads('pads' in rule)
            z.SetDoNotAllowZoneFills('fill' in rule)
            z.SetDoNotAllowFootprints('footprints' in rule)
        else:
            z.SetNet(self.net(net))
            z.SetAssignedPriority(prio)
            z.SetLocalClearance(P.FromMM(0.25))
            z.SetMinThickness(P.FromMM(0.2))
            z.SetThermalReliefGap(P.FromMM(0.25))
            z.SetThermalReliefSpokeWidth(P.FromMM(0.3))
            z.SetPadConnection(P.ZONE_CONNECTION_THERMAL)
            z.SetIslandRemovalMode(P.ISLAND_REMOVAL_MODE_ALWAYS)
        if name:
            z.SetZoneName(name)
        self.b.Add(z)
        return z


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def circ(cx, cy, r, n=24):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


# ------------------------------------------------------------------ board
def setup_board(bd):
    b = bd.b
    b.SetCopperLayerCount(4)
    ls = b.GetEnabledLayers()
    for layer in (P.F_Cu, P.In1_Cu, P.In2_Cu, P.B_Cu, P.F_SilkS, P.B_SilkS, P.F_Mask, P.B_Mask, P.F_Paste,
                  P.B_Paste, P.Edge_Cuts, P.F_Fab, P.B_Fab, P.F_CrtYd, P.B_CrtYd, P.Dwgs_User, P.Cmts_User):
        ls.AddLayer(layer)
    b.SetEnabledLayers(ls)
    b.SetVisibleLayers(ls)
    b.SetLayerType(P.In1_Cu, P.LT_POWER)
    b.SetLayerType(P.In2_Cu, P.LT_POWER)
    ds = b.GetDesignSettings()
    ds.SetBoardThickness(P.FromMM(1.6))
    ds.SetAuxOrigin(K(0, 0))
    ds.SetGridOrigin(K(0, 0))
    tb = b.GetTitleBlock()
    tb.SetTitle('Crabby Faceboard')
    tb.SetRevision('D')
    tb.SetDate('2026-12-19')
    tb.SetCompany('Crabby')
    tb.SetComment(0, '4-layer 1.6 mm FR-4 ENIG, JLCPCB Standard; board frame = lower-left origin, front view')


def outline(bd):
    e, r = P.Edge_Cuts, R_CORNER
    n = NOTCH
    s45 = r * (1 - math.sqrt(0.5))
    bd.seg(e, [(r, 0), (W - r, 0)])
    bd.arc(e, (W - r, 0), (W - s45, s45), (W, r))
    bd.seg(e, [(W, r), (W, n['y0']), (n['x0'] + n['r'], n['y0'])])
    c = n['r'] * math.sqrt(0.5)
    bd.arc(e, (n['x0'] + n['r'], n['y0']), (n['x0'] + n['r'] - c, n['y0'] + n['r'] - c), (n['x0'], n['y0'] + n['r']))
    bd.seg(e, [(n['x0'], n['y0'] + n['r']), (n['x0'], n['y1'] - n['r'])])
    bd.arc(e, (n['x0'], n['y1'] - n['r']), (n['x0'] + n['r'] - c, n['y1'] - n['r'] + c), (n['x0'] + n['r'], n['y1']))
    bd.seg(e, [(n['x0'] + n['r'], n['y1']), (W, n['y1']), (W, H - r)])
    bd.arc(e, (W, H - r), (W - s45, H - s45), (W - r, H))
    bd.seg(e, [(W - r, H), (r, H)])
    bd.arc(e, (r, H), (s45, H - s45), (0, H - r))
    bd.seg(e, [(0, H - r), (0, r)])
    bd.arc(e, (0, r), (s45, s45), (r, 0))


def load_fp(name):
    fp = P.FootprintLoad(str(LIB), name)
    if fp is None:
        raise SystemExit(f'footprint {name} missing')
    fp.SetFPID(P.LIB_ID('CRABBYFACE', name))
    return fp


def place_parts(bd, comps, pins):
    b = bd.b
    for ref, (x, y, rot, side) in PLACE.items():
        c = comps[ref]
        fp = load_fp(c['fp'])
        fp.SetReference(ref)
        fp.SetValue(c['value'])
        for k in ('LCSC', 'MPN', 'Process'):
            if k in c['fields']:
                fp.SetField(k, c['fields'][k])
                f = fp.GetField(k)
                f.SetVisible(False)
                f.SetLayer(P.B_Fab if side == 'B' else P.F_Fab)
        fp.SetPath(P.KIID_PATH('/' + c['tstamp']))
        fp.SetSheetname('/')
        fp.SetSheetfile('crabby-face.kicad_sch')
        b.Add(fp)
        fp.SetPosition(K(x, y))
        if side == 'B':
            fp.Flip(fp.GetPosition(), P.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot)
        # dense two-sided board: reference designators live on the fab layers, not on silk
        fp.Reference().SetLayer(P.B_Fab if side == 'B' else P.F_Fab)
        for pad in fp.Pads():
            name = pins.get((ref, pad.GetNumber()))
            if name:
                pad.SetNet(bd.net(name))
        if ref == 'R14':
            fp.SetDNP(True)
        if ref in ('U1', 'J2'):
            fp.SetLocalZoneConnection(P.ZONE_CONNECTION_FULL)   # LGA GND pads + thermal pad solid to the pour
        fp.SetLocked(True)
    for i, (x, y) in enumerate(HOLES):
        fp = load_fp('MountingHole_1.7mm_Post4.4')
        fp.SetReference(f'H{i + 1}')
        fp.SetValue('M1.6 post')
        fp.Reference().SetVisible(False)
        b.Add(fp)
        fp.SetPosition(K(x, y))
        fp.SetLocked(True)


def pad_xy(bd, ref, num, layer=None):
    fp = bd.b.FindFootprintByReference(ref)
    for pad in fp.Pads():
        if pad.GetNumber() == num and (layer is None or pad.IsOnLayer(layer)):
            return L(pad.GetPosition())
    raise KeyError((ref, num))


# ------------------------------------------------------------------ fixed routing
def prerouted(bd):
    """Hand-placed copper that the autorouter must not touch: the VL53L8CX fan-out and
    decoupling, and the AVDD filter."""
    F = P.F_Cu
    p = lambda num: pad_xy(bd, 'U1', num)   # noqa: E731
    ux, uy = U1_XY
    # GND cluster under the sensor: C6-C7, A6-A7 bridged, tied to the thermal pad B4
    bd.track('GND', F, [p('C7'), p('C6')], 0.25)
    bd.track('GND', F, [p('A7'), p('A6')], 0.25)
    bd.track('GND', F, [p('C6'), (ux - 1.5, uy), p('A6')], 0.25)
    bd.track('GND', F, [(ux - 1.5, uy), (ux - 1.0, uy)], 0.25)
    bd.track('GND', F, [p('C3'), (ux + 0.75, uy + 0.4)], 0.3)
    # two thermal vias beside the exposed pad (not in the pad: no solder wicking, no via fill needed)
    bd.track('GND', F, [(ux + 1.0, uy), (ux + 1.78, uy)], 0.5)
    bd.via('GND', ux + 1.78, uy)
    bd.via('GND', ux - 1.78, uy)
    # AVDD: C4 pin along the top strip to C5 / C4 / FB1 (all on the front)
    ytop = uy + 1.85
    c5 = pad_xy(bd, 'C5', '1'); c4 = pad_xy(bd, 'C4', '1'); fb = pad_xy(bd, 'FB1', '2')
    bd.track('AVDD', F, [p('C4'), (ux, ytop), (c5[0], ytop), c5], 0.3)
    bd.track('AVDD', F, [c5, c4, fb], 0.3)
    fb1 = pad_xy(bd, 'FB1', '1')
    bd.track('3V3', F, [fb1, (fb1[0], fb1[1] - 1.0)], 0.3)
    bd.via('3V3', fb1[0], fb1[1] - 1.0)
    for ref in ('C4', 'C5'):
        g = pad_xy(bd, ref, '2')
        bd.track('GND', F, [g, (g[0], g[1] - 1.4)], 0.3)
        bd.via('GND', g[0], g[1] - 1.4)
    # CORE_1V8: B7 -> C6 (left), via to the In2 1V8 island on the way
    c6 = pad_xy(bd, 'C6', '1')
    bd.track('1V8', F, [p('B7'), (c6[0], uy), (c6[0], uy - 1.9), c6], 0.3)
    bd.via('1V8', c6[0], uy - 1.9)
    g = pad_xy(bd, 'C6', '2')
    bd.track('GND', F, [g, (g[0] - 1.0, g[1])], 0.3)
    bd.via('GND', g[0] - 1.0, g[1])
    # IOVDD: A3 straight down into C7, via to the island
    c7 = pad_xy(bd, 'C7', '1')
    bd.track('1V8', F, [p('A3'), c7], 0.3)
    bd.track('1V8', F, [c7, (c7[0] - 1.05, c7[1])], 0.3)
    bd.via('1V8', c7[0] - 1.05, c7[1])
    g = pad_xy(bd, 'C7', '2')
    bd.track('GND', F, [g, (g[0], g[1] - 0.95)], 0.3)
    bd.via('GND', g[0], g[1] - 0.95)
    # A-row signal escapes: staggered vias, then the router takes them on B.Cu
    for num, dy in (('A1', 1.0), ('A2', 1.8), ('A4', 1.8), ('A5', 1.0)):
        x, y = p(num)
        bd.track(pins_of(bd, 'U1', num), F, [(x, y), (x, y - dy)], 0.2)
        bd.via(pins_of(bd, 'U1', num), x, y - dy)
    # C-row and B1 escapes
    x, y = p('C1')
    bd.track('SPI_I2C_N', F, [(x, y), (x + 1.15, y)], 0.2)
    bd.via('SPI_I2C_N', x + 1.15, y)
    x, y = p('B1')
    bd.track('SYNC_1V8', F, [(x, y), (x + 0.78, y)], 0.2)
    bd.via('SYNC_1V8', x + 0.78, y)
    x, y = p('C2')
    bd.track('NCS', F, [(x, y), (x, ytop), (ux + 4.4, ytop), (ux + 4.4, uy - 0.9)], 0.2)
    bd.via('NCS', ux + 4.4, uy - 0.9)
    # U3 Vref_B straight into its 100 nF (C9); C9 then gets the plane via
    bd.track('3V3', P.B_Cu, [pad_xy(bd, 'U3', '14'), pad_xy(bd, 'C9', '1')], 0.3)
    # U3 EN (pin 8, 1V8) under the package body to Vref_A (pin 1), which sits over the 1V8 island
    e = pad_xy(bd, 'U3', '8'); a = pad_xy(bd, 'U3', '1')
    bd.track('1V8', P.B_Cu, [e, (16.3, e[1]), (16.3, e[1] + 0.65), (19.0, a[1] - 0.55), (19.0, a[1]), a], 0.25)
    # Keep the switch node, bypass and output loop on the component side.
    B = P.B_Cu
    def link(net, *ends, width=0.35):
        bd.track(net, B, [pad_xy(bd, *pt) if isinstance(pt[0], str) else pt for pt in ends], width)
    link('SW_O', ('U6', '5'), (9.9, 20.75), ('L1', '1'), width=0.30)
    link('3V3', ('L1', '2'), (7.6, 22.78), (8.33, 23.51), (11.115, 23.51), ('C19', '1'), width=0.30)
    link('3V3', ('U6', '6'), (11.225, 23.0), ('C19', '1'), width=0.30)
    link('GND', ('U6', '1'), (12.975, 21.4), ('C19', '2'), width=0.30)
    link('GND', ('U6', '1'), (12.2, 21.4), ('U6', '7'), width=0.30)
    link('GND', ('U6', '3'), (12.2, 20.1), ('U6', '7'), width=0.30)
    link('3V6', ('U6', '2'), (14.25, 20.75), ('C20', '1'), (15.35, 20.55), (16.9, 20.55), ('C21', '1'), width=0.30)
    link('GND', ('U6', '1'), (13.425, 21.4), (13.425, 22.75), width=0.30)
    link('GND', ('C19', '2'), (13.425, 22.75), ('C20', '2'), ('C21', '2'))
    link('3V0', ('U5', '5'), (29.45, 9.55), ('C18', '1'), width=0.3)


def pins_of(bd, ref, num):
    fp = bd.b.FindFootprintByReference(ref)
    for pad in fp.Pads():
        if pad.GetNumber() == num:
            return pad.GetNetname()
    return ''


# ------------------------------------------------------------------ 3V3 fan-out
def inside(poly, x, y, margin=0.0):
    """Point-in-polygon, with every point of a circle of radius `margin` inside too."""
    def pip(px, py):
        hit = False
        for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
            if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
                hit = not hit
        return hit
    pts = [(x, y)] + [(x + margin * math.cos(a * math.pi / 4), y + margin * math.sin(a * math.pi / 4)) for a in range(8)]
    return all(pip(px, py) for px, py in pts)


def blocked(bd, shape, layers, net, gap=0.25, skip=None):
    g = P.FromMM(gap)
    for fp in bd.b.GetFootprints():
        for pad in fp.Pads():
            if skip is not None and pad.m_Uuid.AsString() == skip.m_Uuid.AsString():
                continue
            same = pad.GetNetname() == net
            for layer in layers:
                if pad.IsOnLayer(layer) and pad.GetEffectiveShape(layer).Collide(shape, g):
                    return True
    for t in bd.b.GetTracks():
        if t.GetNetname() == net and t.GetClass() != 'PCB_VIA':
            continue
        for layer in layers:
            if t.IsOnLayer(layer) and t.GetEffectiveShape(layer).Collide(shape, g):
                return True
    return False


def near(a, b, r):
    return (a - b).EuclideanNorm() <= r


def via_ok(bd, net, x, y, region):
    if not (0.9 <= x <= W - 0.9 and 0.9 <= y <= H - 0.9) or not region(x, y):
        return False
    if x > NOTCH['x0'] - 0.9 and NOTCH['y0'] - 0.9 < y < NOTCH['y1'] + 0.9:
        return False
    if any(math.hypot(x - hx, y - hy) < POST_KEEPOUT_D / 2 + 0.35 for hx, hy in HOLES):
        return False
    for t in bd.b.GetTracks():
        if t.GetClass() == 'PCB_VIA' and (t.GetPosition() - K(x, y)).EuclideanNorm() < P.FromMM(0.95):
            return False
    return not blocked(bd, P.SHAPE_CIRCLE(K(x, y), P.FromMM(0.3)), (P.F_Cu, P.B_Cu), net)


def _hits_other(bd, seg, layer, net, *own):
    """True if `seg` touches copper of another net, or a same-net pad other than `own`."""
    ids = {o.m_Uuid.AsString() for o in own}
    g = P.FromMM(0.25)
    for fp in bd.b.GetFootprints():
        for pad in fp.Pads():
            if pad.m_Uuid.AsString() in ids or not pad.IsOnLayer(layer):
                continue
            if pad.GetEffectiveShape(layer).Collide(seg, g):
                return True
    for t in bd.b.GetTracks():
        if t.GetNetname() != net and t.IsOnLayer(layer) and t.GetEffectiveShape(layer).Collide(seg, g):
            return True
    return False


def on_plane(bd, net, pad):
    """True if `pad` already reaches a via of `net` through tracks (and other pads)."""
    tracks = [t for t in bd.b.GetTracks() if t.GetNetname() == net and t.GetClass() != 'PCB_VIA']
    pads = [q for f in bd.b.GetFootprints() for q in f.Pads() if q.GetNetname() == net]
    reached = [v.GetPosition() for v in bd.b.GetTracks() if v.GetClass() == 'PCB_VIA' and v.GetNetname() == net]
    hit_pads = set()
    grew = True
    while grew:
        grew = False
        for q in pads:
            key = q.m_Uuid.AsString()
            if key not in hit_pads and any(q.HitTest(r) for r in reached):
                hit_pads.add(key)
                reached.append(q.GetPosition())
                grew = True
        for t in tracks:
            ends = (t.GetStart(), t.GetEnd())
            touch = any(near(e, r, P.FromMM(0.3)) for e in ends for r in reached) or \
                any(q.m_Uuid.AsString() in hit_pads and q.HitTest(e) for q in pads for e in ends)
            if touch and not all(any(near(e, r, 1000) for r in reached) for e in ends):
                reached.extend(ends)
                grew = True
    return pad.m_Uuid.AsString() in hit_pads


def fanout(bd, net, region, w=0.3):
    """Give every SMD pad of `net` that has no copper yet a via into its plane (shortest legal spot)."""
    for fp in bd.b.GetFootprints():
        if fp.GetReference() in ('J2', 'R14'):  # explicit ground returns below
            continue
        for pad in fp.Pads():
            if pad.GetNetname() != net or pad.GetAttribute() == P.PAD_ATTRIB_NPTH or on_plane(bd, net, pad):
                continue
            # FB is already tied directly to the grounded EP and its dedicated via.
            if fp.GetReference() == 'U6' and pad.GetNumber() in ('3', '7'):
                continue
            layer = P.B_Cu if pad.IsOnLayer(P.B_Cu) and not pad.IsOnLayer(P.F_Cu) else P.F_Cu
            cx, cy = L(pad.GetPosition())
            bb = pad.GetBoundingBox()
            hw, hh = P.ToMM(bb.GetWidth()) / 2, P.ToMM(bb.GetHeight()) / 2
            cands = []
            for d in (0.45, 0.6, 0.8, 1.0, 1.3, 1.7, 2.2):
                for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    cands.append((cx + dx * (hw + d), cy + dy * (hh + d)))
            for vx, vy in cands:
                if not via_ok(bd, net, vx, vy, region):
                    continue
                seg = P.SHAPE_SEGMENT(K(cx, cy), K(vx, vy), P.FromMM(w))
                if blocked(bd, seg, (layer,), net, skip=pad):
                    continue
                bd.track(net, layer, [(cx, cy), (vx, vy)], w)
                bd.via(net, vx, vy)
                break
            else:
                # no room for a via: tie the pad to the nearest same-net pad on its layer instead
                mates = sorted((m for f2 in bd.b.GetFootprints() for m in f2.Pads()
                                if m.GetNetname() == net and m.IsOnLayer(layer) and
                                m.m_Uuid.AsString() != pad.m_Uuid.AsString()),
                               key=lambda m: (m.GetPosition() - pad.GetPosition()).EuclideanNorm())
                for m in mates[:4]:
                    seg = P.SHAPE_SEGMENT(pad.GetPosition(), m.GetPosition(), P.FromMM(w))
                    if not _hits_other(bd, seg, layer, net, pad, m):
                        bd.track(net, layer, [(cx, cy), L(m.GetPosition())], w)
                        break
                else:
                    raise SystemExit(f'no fan-out spot for {fp.GetReference()}.{pad.GetNumber()}')


# ------------------------------------------------------------------ zones and keepouts
def zones(bd):
    m = 0.0
    full = rect(m, m, W - m, H - m)
    bd.zone(P.In1_Cu, 'GND', full, 0, name='In1 GND')
    # In2 is split: a 1V8 island behind the sensor / translator / LDO, 3V3 everywhere else.
    # The two outlines do not overlap (Freerouting needs a clean split), 0.3 mm apart.
    bd.zone(P.In2_Cu, '3V3', V3_PLANE, 0, name='In2 3V3')
    bd.zone(P.In2_Cu, '1V8', ISLAND_1V8, 0, name='In2 1V8 island')
    # mounting posts (front) and screw heads (back): no copper
    for x, y in HOLES:
        bd.zone(P.F_Cu, None, circ(x, y, POST_KEEPOUT_D / 2), rule={'tracks', 'vias', 'fill'})
        bd.zone(P.B_Cu, None, circ(x, y, HEAD_KEEPOUT_D / 2), rule={'tracks', 'vias', 'fill'})


def placement_keepouts(bd):
    """Footprint-only rule areas, added after routing (Specctra would treat them as copper obstacles)."""
    # VL53L8CX optical keep-out on the front: nothing but U1 within 1 mm of the package
    ux, uy = U1_XY
    ring = rect(ux - 4.2, uy - 2.5, ux + 4.2, min(H, uy + 2.5))
    hole = rect(ux - 3.65, uy - 1.95, ux + 3.65, uy + 1.95)
    bd.zone(P.F_Cu, None, ring, rule={'footprints'}, holes=[hole], name='U1 optical keep-out')
    # J1 cable plug zone below the mouth
    bd.zone(P.B_Cu, None, rect(J1_XY[0] - 3.6, J1_XY[1] - 6.6, J1_XY[0] + 3.6, J1_XY[1] - 3.35),
            rule={'footprints'}, name='J1 plug keep-out')


def outer_pours(bd):
    full = rect(0, 0, W, H)
    bd.zone(P.F_Cu, 'GND', full, 0, name='F GND')
    bd.zone(P.B_Cu, 'GND', full, 0, name='B GND')


# ------------------------------------------------------------------ silkscreen
def arrow(bd, layer, x, y, h=2.4):
    bd.seg(layer, [(x, y - h / 2), (x, y + h / 2)], 0.2)
    bd.poly(layer, [(x - 0.6, y + h / 2 - 0.9), (x + 0.6, y + h / 2 - 0.9), (x, y + h / 2 + 0.1)])


def silk(bd):
    F, B = P.F_SilkS, P.B_SilkS
    # front
    bd.text(F, 'FRONT (ToF)', 18.0, 14.0, 1.0)
    bd.text(F, 'CRABBY FACE D', 18.0, 12.0, 1.0)
    for ref, label in (('TP1', '3V3'), ('TP2', '1V8'), ('TP3', 'GND'), ('TP4', 'SDA'), ('TP5', 'SCL')):
        x, y = PLACE[ref][:2]
        bd.text(F, label, x + {"TP2": -0.5, "TP5": 0.5}.get(ref, 0), y - 1.7, 1.0)
    arrow(bd, F, 30.6, 12.0)
    bd.text(F, 'UP', 30.6, 9.6, 1.0)
    bd.text(F, 'KEY', 32.6, 16.0, 1.0, rot=90)
    bd.text(F, '1', 6.4, 3.8, 1.0)
    # back (texts are mirrored by KiCad, coordinates stay in the front-view frame)
    bd.text(B, 'B', 21.0, 22.9, 1.0)
    arrow(bd, B, 33.6, 21.7)
    bd.text(B, 'UP', 33.6, 19.3, 1.0)
    bd.text(B, 'KEY', 31.7, 17.0, 1.0, rot=90)
    # J1 pin labels (pin positions are read back after the flip)
    p1 = pad_xy(bd, 'J1', '1'); p2 = pad_xy(bd, 'J1', '2')
    y0 = p1[1] + 1.25
    bd.text(B, '1 GND', 9.8, 17.55)
    bd.text(B, '2 3V3', 9.8, 19.0)

    bd.text(B, 'CABLE', J1_XY[0], J1_XY[1] - 7.0, 1.0)


# ------------------------------------------------------------------ stackup
STACKUP = '''		(stackup
			(layer "F.SilkS" (type "Top Silk Screen"))
			(layer "F.Paste" (type "Top Solder Paste"))
			(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
			(layer "F.Cu" (type "copper") (thickness 0.035))
			(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
			(layer "In1.Cu" (type "copper") (thickness 0.0152))
			(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
			(layer "In2.Cu" (type "copper") (thickness 0.0152))
			(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.02))
			(layer "B.Cu" (type "copper") (thickness 0.035))
			(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
			(layer "B.Paste" (type "Bottom Solder Paste"))
			(layer "B.SilkS" (type "Bottom Silk Screen"))
			(copper_finish "ENIG")
			(dielectric_constraints no)
		)
'''


def add_stackup():
    s = PCB.read_text()
    if '(stackup' not in s:
        s = s.replace('\t(setup\n', '\t(setup\n' + STACKUP, 1)
    PCB.write_text(s)


# ------------------------------------------------------------------ route
def route(bd):
    dsn = HERE / 'crabby-face.dsn'
    if not P.ExportSpecctraDSN(bd.b, str(dsn)):
        raise SystemExit('DSN export failed')
    # The reviewed SES also contains manually completed OLED connections.
    # An autorouter can exit successfully with open nets.
    candidate = HERE.parents[1] / '.artifacts/ecad/crabby-face-d-candidate.ses'
    candidate.parent.mkdir(parents=True, exist_ok=True)
    cmd = [JAVA, '-Djava.awt.headless=true', '-jar', JAR, '--gui.enabled=false',
           '--usage_and_diagnostic_data.disable_analytics=true', '--router.automatic_neckdown=false',
           '--router.fanout.enabled=false',
           '-de', str(dsn), '-do', str(candidate), '-mp', '40', '-inc', 'Supply']
    print(' '.join(cmd))
    subprocess.run(cmd, check=True, timeout=1800)
    dsn.unlink()


def drop_single_layer_vias(bd):
    """Remove signal vias the router ended up using on one layer only (pure junctions)."""
    planes = {'/GND', '/3V3', '/1V8'}
    vias = [t for t in bd.b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetname() not in planes]
    for v in vias:
        layers = set()
        for t in bd.b.GetTracks():
            if t.GetClass() == 'PCB_VIA' or t.GetNetCode() != v.GetNetCode():
                continue
            if near(v.GetPosition(), t.GetStart(), v.GetWidth(P.F_Cu) // 2) or \
                    near(v.GetPosition(), t.GetEnd(), v.GetWidth(P.F_Cu) // 2):
                layers.add(t.GetLayer())
        if len(layers) <= 1:
            bd.b.Remove(v)


def stitch(bd):
    """GND stitching vias between the outer pours and In1, on a 3 mm grid where there is room."""
    b = bd.b
    b.BuildConnectivity()
    added = 0
    for gx in [x * 0.5 for x in range(4, int(W * 2) - 3)]:
        for gy in [y * 0.5 for y in range(5, int(H * 2) - 3)]:
            if (gx * 2) % 6 or (gy * 2) % 6:
                continue
            if try_via(bd, gx, gy):
                added += 1
    return added


def try_via(bd, x, y, net='GND', clear=0.25):
    b = bd.b
    pos = K(x, y)
    r = P.FromMM(0.3)
    gap = P.FromMM(clear)
    # inside the board, away from edges and holes
    if not (1.0 <= x <= W - 1.0 and 1.0 <= y <= H - 1.0):
        return False
    if x > NOTCH['x0'] - 1.0 and NOTCH['y0'] - 1.0 < y < NOTCH['y1'] + 1.0:
        return False
    for hx, hy in HOLES:
        if math.hypot(x - hx, y - hy) < POST_KEEPOUT_D / 2 + 0.4:
            return False
    shape = P.SHAPE_CIRCLE(pos, r)
    for t in b.GetTracks():
        if t.HitTest(pos, r + gap + P.FromMM(0.3)) if t.GetClass() == 'PCB_VIA' else False:
            return False
        if t.GetClass() == 'PCB_VIA':
            if (t.GetPosition() - pos).EuclideanNorm() < P.FromMM(0.6 + 0.5):
                return False
            continue
        for layer in (P.F_Cu, P.B_Cu):
            if t.IsOnLayer(layer) and t.GetEffectiveShape(layer).Collide(shape, gap + t.GetWidth() // 2 * 0):
                return False
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            for layer in (P.F_Cu, P.B_Cu):
                if pad.IsOnLayer(layer) and pad.GetEffectiveShape(layer).Collide(shape, gap):
                    return False
        cy = fp.GetCourtyard(P.F_CrtYd if fp.GetLayer() == P.F_Cu else P.B_CrtYd)
        if cy.Contains(pos):
            return False
    bd.via(net, x, y).SetLocked(False)
    return True


def main():
    P.KIID.SeedGenerator(20261213)   # deterministic UUIDs -> byte-stable board file
    build_face.write_footprints()
    build_face.write_project()
    comps, pins = netlist()
    bd = Builder()
    setup_board(bd)
    outline(bd)
    place_parts(bd, comps, pins)
    prerouted(bd)
    zones(bd)
    fanout(bd, '/3V3', lambda x, y: inside(V3_PLANE, x, y, 0.6))
    fanout(bd, '/1V8', lambda x, y: inside(ISLAND_1V8, x, y, 0.6))
    fanout(bd, '/GND', lambda x, y: True)
    # Give the boost EP its own connection to In1 outside the stencil opening.
    bd.track('GND', P.B_Cu, [(12.2, 20.1), (12.2, 18.85)], 0.4)
    bd.via('GND', 12.2, 18.85)
    if '--route' in sys.argv:
        route(bd)
        return
    if not SES.is_file() or not P.ImportSpecctraSES(bd.b, str(SES)):
        raise SystemExit('Missing or invalid reviewed SES')
    drop_single_layer_vias(bd)
    # Ground bus below the solder lands, inside the edge clearance.
    bd.track('GND', P.F_Cu, [(7.85, .425), (28.15, .425)])
    for i in [1,8,10,12,13,15,16,17,21,22,23,24,25,29,30]:
        x = 7.85 + .7*(i-1)
        bd.track('GND', P.F_Cu, [(x, .425), (x, 1.95)])
    bd.track('GND', P.F_Cu, [(26.175, 5.1), (26.975, 5.9), (26.975, 7.525)])
    # Finish the signal connections left open by the SES.
    bd.track('VCOMH', P.F_Cu, [(26.05, 3.2), (26.05, 4.1)])
    bd.via('VCOMH', 26.05, 4.1)
    bd.track('VCOMH', P.B_Cu, [(26.05, 4.1), (26.05, 5.1)])
    bd.track('3V0', P.B_Cu, [(31.2, 14.65), (31.2, 13.05)])
    bd.track('3V0', P.B_Cu, [(31.2, 13.05), (30.65, 12.5), (30.65, 11.55), (30.55, 11.45), (30.55, 9.55)])
    bd.track('3V0', P.B_Cu, [(23.05, 5.95), (23.15, 5.85), (29.25, 5.85), (29.45, 6.05)])
    bd.track('SCL', P.B_Cu, [(22.35, 5.3), (21.95, 4.9), (21.95, 3.8), (21.4, 3.25), (13.4, 3.25), (12.65, 4.0), (12.65, 4.55)])
    bd.via('SCL', 12.65, 4.55)
    bd.track('SCL', P.F_Cu, [(12.65, 4.55), (16.4, 8.3), (16.45, 8.3), (17.75, 9.6)])
    bd.via('SCL', 17.75, 9.6)
    bd.track('SCL', P.B_Cu, [(17.75, 9.6), (18.0, 9.85), (18.0, 11.0), (18.55, 11.55)])
    bd.via('SCL', 18.55, 11.55)
    bd.track('SCL', P.F_Cu, [(18.55, 11.55), (18.1, 12.0), (17.1, 12.0)])
    bd.via('SCL', 17.1, 12.0)
    bd.track('SCL', P.B_Cu, [(17.1, 12.0), (16.2, 12.0)])
    bd.track('SCL_O', P.B_Cu, [(20.65, 5.3), (20.75, 5.2), (20.75, 4.6)])
    bd.via('SCL_O', 20.75, 4.6)
    bd.track('SCL_O', P.F_Cu, [(20.75, 4.6), (21.8, 5.65), (23.75, 5.65), (29.0, 10.9), (29.3, 10.9), (32.0, 13.6), (32.0, 13.8)])
    bd.via('SCL_O', 32.0, 13.8)
    bd.track('SCL_O', P.B_Cu, [(32.0, 13.8), (32.85, 14.65)])
    bd.track('SDA_O', P.B_Cu, [(22.35, 6.6), (24.35, 8.6), (24.35, 10.95), (25.2, 11.8), (26.15, 11.8), (26.65, 12.3), (26.65, 12.9), (27.35, 13.6), (28.8, 13.6), (30.65, 15.45), (33.35, 15.45), (33.55, 15.25), (33.55, 13.75), (32.85, 13.05)])
    outer_pours(bd)
    placement_keepouts(bd)
    n = stitch(bd) if '--no-stitch' not in sys.argv else 0
    silk(bd)
    bd.b.Save(str(PCB))
    add_stackup()
    # zone fill through kicad-cli (the SWIG filler needs a wxApp); the report is discarded here,
    # verification is a separate kicad-cli run (see README)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([KICAD_CLI, 'pcb', 'drc', '--refill-zones', '--save-board', '-o', str(Path(tmp) / 'fill.rpt'),
                        str(PCB)], check=True, capture_output=True)
    print(f'saved {PCB.name}: {len(bd.b.GetFootprints())} footprints, {len(bd.b.GetTracks())} tracks/vias, {n} stitching vias')


if __name__ == '__main__':
    main()

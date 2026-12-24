"""Read-only cross-board and CAM regression check. Run after native ERC/DRC.

    python3 scripts/check_jlc.py [FACE | FACE-D]    A4 with one face board, default both
"""
import csv
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
CLI = shutil.which('kicad-cli') or '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
if not __debug__:
    raise RuntimeError('Assertions required')


def geometry(data):
    # KiCad adds two timestamp records on each plot.
    return [line for line in data.splitlines() if not line.startswith(
        (b'%TF.CreationDate,', b'G04 Created by KiCad ', b'; DRILL file KiCad ', b'; #@! TF.CreationDate,'))]


def check(rev, folder, name, count, layers):
    project = ROOT / 'track-c-hw-fw' / folder
    package = ROOT / 'manufacturing' / ('JLCPCB-' + rev)
    files = ('BOM.csv', 'CPL.csv', 'Gerber.zip')
    sums = ''.join(f'{hashlib.sha256((package / f).read_bytes()).hexdigest()}  {f}\n' for f in files)
    assert sums == (package / 'SHA256SUMS').read_text(), rev
    with (package / 'BOM.csv').open() as f:
        bom = list(csv.DictReader(f))
        refs = [ref for row in bom for ref in row['Designator'].split(',')]
    with (package / 'CPL.csv').open() as f:
        cpl = list(csv.DictReader(f))
        placements = [row['Designator'] for row in cpl]
    if rev == 'FACE':
        socket, = [r for r in bom if r['Designator'] == 'J2']
        assert (socket['Comment'], socket['LCSC Part #']) == ('HC-FPC-0.5-30P-CSH20', 'C19273955')
        placement, = [r for r in cpl if r['Designator'] == 'J2']
        assert placement['Layer'] == 'Top'
        assert tuple(float(placement[k]) for k in ('Mid X', 'Mid Y', 'Rotation')) == (18, 4.05, 0)
        assert sum(r['Layer'] == 'Top' for r in cpl) == 7
    if rev == 'FACE-D':
        assert not {'J2', 'R14'} & set(refs) and sum(r['Layer'] == 'Top' for r in cpl) == 6
    assert sorted(refs) == sorted(placements) and len(set(refs)) == len(refs) == count, rev
    with tempfile.TemporaryDirectory() as tmp:
        def run(*args):
            subprocess.run([CLI, *args], cwd=project, check=True, stdout=subprocess.DEVNULL)

        board = name + '.kicad_pcb'
        fab = Path(tmp) / 'fab'
        fab.mkdir()
        stamp = package / 'GIT_SHA'  # commit printed on the rear legend
        define = ['-D', 'GIT_SHA=' + stamp.read_text().strip()] if stamp.exists() else []
        run('pcb', 'export', 'gerbers', '--use-drill-file-origin', '--check-zones', *define,
            '-l', layers, '-o', str(fab) + '/', board)
        run('pcb', 'export', 'drill', '--drill-origin', 'plot', '--excellon-separate-th',
            '-o', str(fab) + '/', board)
        with zipfile.ZipFile(package / 'Gerber.zip') as archive:
            outputs = [p for p in fab.iterdir() if p.suffix != '.gbrjob']
            assert sorted(archive.namelist()) == sorted(p.name for p in outputs), rev
            for path in outputs:
                assert geometry(path.read_bytes()) == geometry(archive.read(path.name)), path.name
        xml = Path(tmp) / 'net.xml'
        run('sch', 'export', 'netlist', '--format', 'kicadxml', '-o', xml, name + '.kicad_sch')
        root = ET.parse(xml)
        pins = {(n.get('ref'), n.get('pin')): net.get('name').lstrip('/')
                for net in root.findall('nets/net') for n in net.findall('node')}
        print(f'{rev}: {count} placements, {len(outputs)} CAM files matched')
        return pins


def check_supply(face, project):
    """Compare two of each assembly against the lower shared stock snapshot."""
    demand, stock = {}, {}
    for rev, folder, column in (
            ('A4', 'ecad-1s', 'JLC_overseas_stock_snapshot'),
            (face, project, 'JLC_stock_snapshot')):
        with (ROOT / 'track-c-hw-fw' / folder / 'availability.csv').open() as f:
            inventory = {row['LCSC']: int(row[column]) for row in csv.DictReader(f)}
        with (ROOT / 'manufacturing' / ('JLCPCB-' + rev) / 'BOM.csv').open() as f:
            for row in csv.DictReader(f):
                code = row['LCSC Part #']
                demand[code] = demand.get(code, 0) + 2 * len(row['Designator'].split(','))
                stock[code] = min(stock.get(code, inventory[code]), inventory[code])
    for code, qty in demand.items():
        # JLCPCB adds process losses at checkout. Keep 20 parts of headroom.
        assert stock[code] >= qty + 20, (code, stock[code], qty)
    print(f'A4 with {face}: {len(demand)} pooled codes, {sum(demand.values())} parts before attrition')


FACES = {'FACE': ('ecad-face', 43), 'FACE-D': ('ecad-face-d', 42)}


def main():
    faces = sys.argv[1:] or list(FACES)
    common = 'B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts,F.Paste'
    a = check('A4', 'ecad-1s', 'crabby', 122, 'F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,' + common)
    for rev in faces:
        folder, count = FACES[rev]
        check_supply(rev, folder)
        check_pair(a, rev, check(rev, folder, 'crabby-face', count, 'F.Cu,In1.Cu,In2.Cu,' + common + ',B.Paste'))


def check_pair(a, rev, b):
    for pin, pair in enumerate([('GND', 'GND'), ('3V3_LOGIC', '3V3'), ('TOF_SCL', 'SCL'),
                                ('TOF_SDA', 'SDA'), ('TOF_INT', 'TOF_INT'), ('TOF_LPN', 'TOF_LPN')], 1):
        assert (a['J7', str(pin)], b['J1', str(pin)]) == pair, pin
    for host, sensor, pin in [('11', '12', '3'), ('10', '13', '4'), ('8', '11', '5'), ('9', '10', '6')]:
        assert a['U1', host] == a['J7', pin] and b['U3', sensor] == b['J1', pin], pin
    check_oled(rev, b)
    print(f'A4 with {rev}: J7/J1, OLED rails and level translation matched. Bench approval pending.')


def check_oled(rev, pins):
    # Independent interface expectations: Winstar panel on C, SSD1315 solder tail on D.
    # Keep the two supplies separate.
    # Number contacts as viewed from the glass front, tail pointing down.
    pump, iref = {'FACE': ('C2N C2P', 'unconnected-(J2-IREF-Pad26)'), 'FACE-D': ('C2P C2N', 'IREF')}[rev]
    first, second = pump.split()
    expected_j2 = (
        f'GND {pump} C1P C1N 3V6 unconnected-(J2-NC-Pad7) GND 3V0 GND '
        '3V0 GND GND OLED_RES GND GND GND SCL_O SDA_O SDA_O '
        f'GND GND GND GND GND {iref} VCOMH VCC_OLED GND GND'
    ).split()
    if rev == 'FACE':
        expected_j2 += ['GND', 'GND']  # hold-down tabs 31 and 32 of the socket
    assert {k: v for (r, k), v in pins.items() if r == 'J2'} == {
        str(i): net for i, net in enumerate(expected_j2, 1)
    }, f'{rev} J2 pin assignment'
    for net, terminals in {
        'C1N': 'J2.5 C10.2',
        'C1P': 'J2.4 C10.1',
        first: f'J2.2 C11.{1 + (first == "C2N")}',
        second: f'J2.3 C11.{1 + (second == "C2N")}',
        'VCOMH': 'J2.27 C14.1',
        'VCC_OLED': 'J2.28 C15.1',
        '3V3': 'U5.1 U5.3 C17.1 U6.6 L1.2 C19.1',
        'GND': 'U5.2 U6.1 U6.3 U6.7 C17.2 C18.2 C19.2 C20.2 C21.2 C12.2 C13.2 C16.2',
        '3V0': 'U5.5 C18.1 U6.4 J2.9 J2.11 C13.1 R11.1 Q1.2 Q1.5 R12.1 R13.1',
        '3V6': 'U6.2 C20.1 C21.1 C12.1 J2.6',
        'SW_O': 'U6.5 L1.1',
        'SCL': 'Q1.3 J1.3 U3.12',
        'SDA': 'Q1.6 J1.4 U3.13',
        'SDA_O': 'Q1.1 R12.2 J2.19 J2.20',
        'SCL_O': 'Q1.4 R13.2 J2.18',
        'OLED_RES': 'J2.14 R11.2 C16.1',
    }.items():
        actual = {f'{ref}.{pin}' for (ref, pin), name in pins.items() if name == net}
        expected = set(terminals.split())
        if net in {'3V3', 'GND'}:
            assert expected <= actual, (net, expected - actual)
        else:
            assert actual == expected, (net, actual ^ expected)


if __name__ == '__main__':
    main()

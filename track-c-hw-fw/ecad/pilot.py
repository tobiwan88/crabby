"""Generate a separate A0-P engineering quote set. Requires KiCad 10 and Monkey."""
import csv
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

here = Path(__file__).resolve().parent
repo = here.parents[1]
mac = Path('/Applications/KiCad/KiCad.app/Contents')
python = os.getenv('KICAD_PYTHON', mac / 'Frameworks/Python.framework/Versions/Current/bin/python3')
libs = os.getenv('KICAD10_FOOTPRINT_DIR', mac / 'SharedSupport/footprints')
dnp = 'U4 L1 C8 C9 C10 C11 C12 R36 R37 R38 R39 R40'.split()
manual = {'J1', 'J2', 'J4', 'J6'}


def rows(file):
    with file.open(newline='') as f:
        return list(csv.DictReader(f))


def write(file, header, data):
    with file.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(data)


def archive(files, dest):
    with ZipFile(dest, 'w', ZIP_DEFLATED) as z:
        for path in sorted(files):
            z.write(path, path.name)


def build(stage):
    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=stage)

    shutil.copytree(here, stage, dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        '*.kicad_prl', '__pycache__', '*-backups', '~*'))
    run(python, here / 'pilot_board.py', 'drill', libs)
    run('kicad-cli', 'pcb', 'drc', '--refill-zones', '--save-board', '--schematic-parity',
        '--all-track-errors', '--exit-code-violations', '-o', 'checks.rpt', 'crabby.kicad_pcb')
    run(sys.executable, 'verify.py')
    run(python, here / 'pilot_board.py', 'stencil', *dnp)
    export = ('kicad-cli', 'pcb', 'export')
    run(*export, 'gerbers', '-l', 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts',
        '-o', 'pcb/', 'crabby.kicad_pcb')
    run(*export, 'drill', '--excellon-separate-th', '-o', 'pcb/', 'crabby.kicad_pcb')
    run(*export, 'gerbers', '-l', 'F.Paste', '-o', 'mask/', 'stencil.kicad_pcb')
    out = stage / 'quote'
    out.mkdir()
    paste = out / 'A0-P-F_Paste.gtp'
    shutil.copy(stage / 'mask/stencil-F_Paste.gtp', paste)
    fab = stage / 'pcb'
    assert len(list(fab.glob('*.drl'))) == 2
    assert {f.suffix for f in fab.iterdir()} >= {'.gtl','.g1','.g2','.gbl','.gts','.gbs','.gto','.gbo','.gm1'}
    assert 'C1.900' in (fab / 'crabby-PTH.drl').read_text()
    archive(fab.iterdir(), out / 'A0-P-PCB.zip')
    parts = {r['code']: r['MPN'] for r in rows(repo / 'docs/parts.csv')}
    bom, hand, fitted = [], [], set()
    for part in rows(stage / 'bom.csv'):
        refs = part['Ref'].split()
        if part['Process'] == 'Manual THT':
            hand.append([part['Ref'],part['Value'],part['LCSC']])
            continue
        refs = [r for r in refs if r not in dnp]
        if refs:
            code = part['LCSC']
            bom.append([parts[code], ','.join(refs), part['Footprint'].split(':')[1], code])
            fitted.update(refs)
    place = rows(stage / 'placement.csv')
    assert set(r[0] for r in hand) == manual
    assert len(fitted) == 81 and fitted == {p['Ref'] for p in place} - manual - set(dnp)
    assert fitted == set(re.findall(r'%TO\.C,([^*]+)', paste.read_text()))
    write(out / 'BOM.csv', ['Comment','Designator','Footprint','LCSC Part #'], bom)
    write(out / 'Manual.csv', ['Designator','Description','LCSC'], hand)
    # Gerbers are absolute. Keep CPL in that same frame with positive Y upwards.
    write(out / 'CPL.csv', ['Designator','Mid X','Mid Y','Layer','Rotation'],
          ([p['Ref'], f"{100+float(p['X_from_left_mm']):.4f}mm",
            f"{float(p['Y_from_front_mm'])-110:.4f}mm",'Top',p['Rotation_deg']]
           for p in place if p['Ref'] in fitted))
    shutil.copy(here / 'PILOT.md', out / 'READ-FIRST.md')
    shutil.copy(stage / 'checks.rpt', out)
    (out / 'SHA256SUMS').write_text(''.join(
        f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(out.iterdir())))
    dest = repo / '.artifacts/ecad/A0-P-QUOTE.zip'
    archive(out.iterdir(), dest)
    print(dest)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory(dir=here.parent, prefix='pilot-') as tmp:
        build(Path(tmp))

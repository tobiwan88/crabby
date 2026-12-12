"""Generate the local A1 simulator bench build. No upload or production release."""
import csv
import hashlib
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

here = Path(__file__).resolve().parent
repo = here.parents[1]
dest = repo / '.artifacts/ecad/A1-BENCH'
dest.parent.mkdir(parents=True, exist_ok=True)
if not __debug__:
    raise RuntimeError('Checks require Python assertions')


def rows(path):
    with path.open(newline='', encoding='utf-8-sig') as source:
        return list(csv.DictReader(source))


def write(path, fields, data):
    with path.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(data)


def run(*args):
    subprocess.run(args, cwd=here, check=True)


run(sys.executable, 'check.py')
with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
    out = Path(tmp)
    board = 'crabby.kicad_pcb'
    sch = 'crabby.kicad_sch'
    run('kicad-cli','sch','erc','--severity-all','--exit-code-violations','-o',out/'ERC.rpt',sch)
    run('kicad-cli','pcb','drc','--severity-all','--all-track-errors','--schematic-parity',
        '--exit-code-violations','-o',out/'DRC.rpt',board)
    run('kicad-cli','sch','export','pdf','-o',out/'A1.pdf',sch)
    fab = out/'layers'
    fab.mkdir()
    layers = 'F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts,F.Paste'
    run('kicad-cli','pcb','export','gerbers','-l',layers,'-o',str(fab)+'/',board)
    run('kicad-cli','pcb','export','drill','--excellon-separate-th','-o',str(fab)+'/',board)
    assert len(list(fab.glob('*.drl'))) == 2
    assert {f.suffix for f in fab.iterdir()} >= {'.gtl','.g1','.g2','.g3','.g4','.gbl','.gts','.gbs','.gto','.gbo','.gm1'}
    assert 'C1.900' in (fab/'crabby-PTH.drl').read_text()
    paste, = fab.glob('*.gtp')
    stock = {r['code']: r['MPN'] for r in rows(repo/'docs/parts.csv')}
    fitted, manual, bom = set(), [], []
    for group in rows(here/'bom.csv'):
        refs = group['Ref'].split()
        code = group['LCSC']
        if group['Process'] == 'Manual THT':
            manual.append([group['Ref'],group['Value'],code])
            continue
        assert len(refs) == int(group['Qty']) and not fitted.intersection(refs)
        fitted.update(refs)
        bom.append([stock[code],','.join(refs),group['Footprint'].split(':')[1],code])
    assert {r[0] for r in manual} == {'J1','J2','J4','J6'}
    assert len(fitted) == 98 and fitted == set(re.findall(r'%TO\.C,([^*]+)',paste.read_text()))
    place = rows(here/'placement.csv')
    assert fitted == {p['Ref'] for p in place} - {r[0] for r in manual}
    write(out/'BOM.csv',['Comment','Designator','Footprint','LCSC Part #'],bom)
    shutil.copy(here/'bench-bom.csv',out/'Manual.csv')
    write(out/'CPL.csv',['Designator','Mid X','Mid Y','Layer','Rotation'],
          ([p['Ref'],f"{100+float(p['X_from_left_mm']):.4f}mm",
            f"{float(p['Y_from_front_mm'])-110:.4f}mm",'Top',p['Rotation_deg']]
           for p in place if p['Ref'] in fitted))
    shutil.make_archive(str(out/'A1-PCB'),'zip',fab)
    shutil.rmtree(fab)
    for side in ('top','bottom'):
        run('kicad-cli','pcb','render','--quality','basic','-w','1800','-h','1600',
            '--zoom','0.87','--side',side,'-o',out/f'{side}.png',board)
    inventory = rows(here/'availability.csv')
    assert len(inventory) == len(bom)
    assert {(r['LCSC'], r['MPN'], r['References'], int(r['Required_two_boards_before_attrition']))
            for r in inventory} == {(code, mpn, refs.replace(',', ' '), 2*len(refs.split(',')))
                                    for mpn, refs, _, code in bom}
    assert sum(int(r['Required_two_boards_before_attrition']) for r in inventory) == 196
    for r in inventory:
        if r['SMT_service'] not in {'Standard Only', 'Economic and Standard'}:
            raise ValueError(f"Standard PCBA eligibility unconfirmed for {r['MPN']}")
        if (r['Status'] != 'InStock' or
                int(r['JLC_overseas_stock_snapshot']) < int(r['Required_two_boards_before_attrition'])):
            raise ValueError(f"Review JLCPCB shortage for {r['MPN']} before quoting the fitted BOM")
    for filename in ['availability.csv','JLCPCB.md']:
        shutil.copy(here/filename,out)
    shutil.copy(here/'BUILD.md',out/'READ-FIRST.md')
    shutil.copy(here/'README.md',out/'Engineering.md')
    shutil.copy(here/'pinout.csv',out)
    shutil.copy(here/'testpoints.csv',out)
    bundled = '/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3'
    native = os.environ.get('KICAD_PYTHON',bundled if Path(bundled).exists() else sys.executable)
    run(native, 'probe.py', out/'probe.svg')
    report = subprocess.check_output([native, here/'jlc_dfm.py'], text=True)
    (out/'DFM.txt').write_text(report)
    print(report)
    with (out/'power.txt').open('w') as stream:
        subprocess.run([sys.executable,repo/'track-b-sim/power_1s.py'],stdout=stream,check=True)
    (out/'SHA256SUMS').write_text(''.join(
        f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(out.iterdir())))
    dest.mkdir(exist_ok=True)
    for path in out.iterdir():
        shutil.copy(path,dest)
    shutil.make_archive(str(dest),'zip',out)
print(dest.with_suffix('.zip'))

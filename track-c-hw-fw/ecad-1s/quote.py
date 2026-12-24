"""Generate the local A4 simulator bench build. No upload or production release."""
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

from jlc_placement import placement

here = Path(__file__).resolve().parent
repo = here.parents[1]
dest = repo / '.artifacts/ecad/A4-review'
upload = repo / 'manufacturing/JLCPCB-A4'
dest.parent.mkdir(parents=True, exist_ok=True)
if not __debug__:
    raise RuntimeError('Checks require Python assertions')


def rows(path):
    with path.open(newline='', encoding='utf-8-sig') as source:
        return list(csv.DictReader(source))


def write(path, fields, data):
    with path.open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(data)


def run(*args):
    subprocess.run(args, cwd=here, check=True)


def revision():
    """Short commit for the rear legend. A + marks uncommitted design files."""
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=here, text=True).strip()
    dirty = git('status', '--porcelain', '--', 'crabby.kicad_pcb', 'crabby.kicad_sch',
                'crabby.kicad_pro', 'crabby.kicad_dru', 'CRABBY.pretty')
    return git('rev-parse', '--short=7', 'HEAD') + ('+' if dirty else '')


run(sys.executable, 'check.py')
sha = revision()
with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
    out = Path(tmp)
    board = 'crabby.kicad_pcb'
    sch = 'crabby.kicad_sch'
    run('kicad-cli','sch','erc','--severity-all','--exit-code-violations','-o',out/'ERC.rpt',sch)
    run('kicad-cli','pcb','drc','--severity-all','--all-track-errors','--schematic-parity',
        '--exit-code-violations','-o',out/'DRC.rpt',board)
    run('kicad-cli','sch','export','pdf','-o',out/'A4.pdf',sch)
    files = out/'upload'
    files.mkdir()
    fab = out/'layers'
    fab.mkdir()
    layers = 'F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts,F.Paste'
    run('kicad-cli','pcb','export','gerbers','--use-drill-file-origin','--check-zones','-D','GIT_SHA='+sha,'-l',layers,'-o',str(fab)+'/',board)
    run('kicad-cli','pcb','export','drill','--drill-origin','plot','--excellon-separate-th','-o',str(fab)+'/',board)
    assert len(list(fab.glob('*.drl'))) == 2
    assert {f.suffix for f in fab.iterdir()} >= {'.gtl','.g1','.g2','.g3','.g4','.gbl','.gts','.gbs','.gto','.gbo','.gm1'}
    assert 'C1.900' in (fab/'crabby-PTH.drl').read_text()
    paste, = fab.glob('*.gtp')
    stock = {r['code']: r['MPN'] for r in rows(repo/'docs/parts.csv')}
    fitted, manual, bom = set(), [], []
    codes = {}
    for group in rows(here/'bom.csv'):
        refs = group['Ref'].split()
        code = group['LCSC']
        if group['Process'] == 'Manual THT':
            manual.append([group['Ref'],group['Value'],code])
            continue
        assert len(refs) == int(group['Qty']) and not fitted.intersection(refs)
        fitted.update(refs)
        codes.update(dict.fromkeys(refs, code))
        bom.append([stock[code],','.join(refs),group['Footprint'].split(':')[1],code])
    assert {r[0] for r in manual} == {'J1','J2','J4','J6'}
    assert len(fitted) == 116 and fitted == set(re.findall(r'%TO\.C,([^*]+)',paste.read_text()))
    place = {p['Ref']:p for p in rows(here/'placement.csv')}
    assert fitted == set(place) - {r[0] for r in manual}
    run('kicad-cli','pcb','export','pos','--side','front','--format','csv','--units','mm',
        '--use-drill-file-origin','-o',out/'positions.csv',board)
    cpl = []
    for item in rows(out/'positions.csv'):
        ref = item['Ref']
        if ref not in fitted:
            continue
        x,y,angle = (float(item[k]) for k in ('PosX','PosY','Rot'))
        expected = place[ref]
        assert item['Side']=='top' and 0 <= x <= 65 and 0 <= y <= 55, ref
        assert abs(x-float(expected['X_from_left_mm'])) < .001, ref
        assert abs(y-float(expected['Y_from_front_mm'])) < .001, ref
        assert (angle-float(expected['Rotation_deg'])) % 360 == 0, ref
        x, y, angle = placement(ref, codes[ref], x, y, angle)
        cpl.append([ref,f'{x:.4f}',f'{y:.4f}',f'{angle%360:g}','Top'])
    assert len(cpl)==len(fitted) and {r[0] for r in cpl}==fitted
    (files/'GIT_SHA').write_text(sha+'\n')
    write(files/'BOM.csv',['Comment','Designator','Footprint','LCSC Part #'],bom)
    write(files/'CPL.csv',['Designator','Mid X','Mid Y','Rotation','Layer'],cpl)
    shutil.copy(here/'bench-bom.csv',out/'Manual.csv')
    # One flat CAM archive, no job manifests, assembly CSVs or report files.
    gerbers = ['gtl','g1','g2','g3','g4','gbl','gts','gbs','gto','gbo','gtp','gm1']
    outline, = fab.glob('*.gm1')
    assert all(pt in outline.read_text() for pt in ('X0Y0D01','X65000000Y55000000D01'))
    plated = (fab/'crabby-PTH.drl').read_text()
    assert plated.count('G85')==4 and 'X23.5Y50.0' in plated and 'X28.5Y50.0' in plated
    with zipfile.ZipFile(files/'Gerber.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for ext in gerbers:
            layer, = fab.glob('*.'+ext)
            assert '%MOMM*%' in layer.read_text() and layer.read_text().rstrip().endswith('M02*')
            archive.write(layer,layer.name)
        for drill in sorted(fab.glob('*.drl')):
            archive.write(drill,drill.name)
    with zipfile.ZipFile(files/'Gerber.zip') as archive:
        assert archive.testzip() is None and len(archive.namelist()) == 14
    shutil.rmtree(fab)
    for side in ('top','bottom'):
        run('kicad-cli','pcb','render','-D','GIT_SHA='+sha,'--quality','basic','-w','1800','-h','1600',
            '--zoom','0.87','--side',side,'-o',out/f'{side}.png',board)
    inventory = rows(here/'availability.csv')
    assert len(inventory) == len(bom)
    assert {(r['LCSC'], r['MPN'], r['References'], int(r['Required_two_boards_before_attrition']))
            for r in inventory} == {(code, mpn, refs.replace(',', ' '), 2*len(refs.split(',')))
                                    for mpn, refs, _, code in bom}
    assert sum(int(r['Required_two_boards_before_attrition']) for r in inventory) == 232
    for r in inventory:
        if r['SMT_service'] not in {'Standard Only', 'Economic and Standard'}:
            raise ValueError(f"Standard PCBA eligibility unconfirmed for {r['MPN']}")
        if (r['Status'] != 'InStock' or
                int(r['JLC_overseas_stock_snapshot']) < int(r['Required_two_boards_before_attrition']) + 20):
            raise ValueError(f"Review JLCPCB shortage for {r['MPN']} before quoting the fitted BOM")
    for filename in ['availability.csv','JLCPCB.md']:
        shutil.copy(here/filename,out)
    shutil.copy(here/'BUILD.md',out/'READ-FIRST.md')
    shutil.copy(here/'README.md',out/'Engineering.md')
    shutil.copy(here/'pinout.csv',out)
    shutil.copy(here/'testpoints.csv',out)
    bundled = '/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3'
    native = os.environ.get('KICAD_PYTHON',bundled if Path(bundled).exists() else sys.executable)
    run(native, 'jlc_placement.py', files/'CPL.csv')
    run(native, 'probe.py', out/'probe.svg')
    report = subprocess.check_output([native, here/'jlc_dfm.py'], text=True)
    (out/'DFM.txt').write_text(report)
    print(report)
    with (out/'power.txt').open('w') as stream:
        subprocess.run([sys.executable,repo/'track-b-sim/power_1s.py'],stdout=stream,check=True)
    dest.mkdir(exist_ok=True)
    upload.mkdir(parents=True,exist_ok=True)
    for folder in (files,out):
        for path in folder.iterdir():
            if path.is_file():
                shutil.copy(path,(upload if folder==files else dest)/path.name)
    (dest/'SHA256SUMS').write_text(''.join(
        f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(files.iterdir()) if f.name != 'GIT_SHA'))
    shutil.copy(dest/'SHA256SUMS', upload/'SHA256SUMS')
print(upload)

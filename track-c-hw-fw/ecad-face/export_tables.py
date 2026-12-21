"""Write bom.csv, pinout.csv and netlist.csv from the KiCad netlist.

Run after build_face.py:  python3 export_tables.py
Needs kicad-cli (macOS app path below or on PATH).
"""
import csv
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
KICAD = shutil.which('kicad-cli') or '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
SCH = here / 'crabby-face.kicad_sch'
NO_BOM = ('FLG', 'TP')
PINOUT_REFS = ['J1', 'U1', 'U2', 'U3', 'J2', 'U5', 'U6', 'Q1', 'L1']


def refkey(ref):
    head = ''.join(c for c in ref if c.isalpha())
    return head, int(''.join(c for c in ref if c.isdigit()))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / 'net.xml'
        subprocess.run([KICAD, 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', str(xml), str(SCH)],
                       check=True, capture_output=True)
        root = ET.parse(xml).getroot()
    comps = {}
    for c in root.find('components'):
        fields = {f.get('name'): (f.text or '') for f in c.find('fields')} if c.find('fields') is not None else {}
        comps[c.get('ref')] = dict(value=c.findtext('value'), fp=c.findtext('footprint'), **fields,
                                   lib=c.find('libsource').get('part'))
    nets = {}
    pin_net = {}
    for net in root.find('nets'):
        name = net.get('name').lstrip('/')
        for node in net:
            ref, pin = node.get('ref'), node.get('pin')
            nets.setdefault(name, []).append(f'{ref}.{pin}')
            pin_net[(ref, pin)] = name
    pin_fn = {}
    for part in root.find('libparts'):
        pins = part.find('pins')
        for pin in (pins if pins is not None else []):
            pin_fn[(part.get('part'), pin.get('num'))] = pin.get('name')

    # BOM grouped by value + footprint + LCSC
    groups = {}
    for ref, c in comps.items():
        if ref.startswith(NO_BOM):
            continue
        groups.setdefault((c['value'], c['fp'], c.get('LCSC', ''), c.get('MPN', ''), c.get('Process', '')), []).append(ref)
    rows = []
    for (value, fp, lcsc, mpn, proc), refs in groups.items():
        refs.sort(key=refkey)
        url = f'https://jlcpcb.com/partdetail/{lcsc}' if lcsc else ''
        rows.append([len(refs), ' '.join(refs), value, fp.split(':')[-1], lcsc, mpn, proc, url])
    order = {'U': 0, 'J': 1, 'F': 2, 'R': 3, 'C': 4}
    rows.sort(key=lambda r: (order.get(refkey(r[1].split()[0])[0][0], 9), refkey(r[1].split()[0])[1]))
    with (here / 'bom.csv').open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['Qty', 'Ref', 'Value', 'Footprint', 'LCSC', 'MPN', 'Process', 'Catalog'])
        w.writerows(rows)

    with (here / 'pinout.csv').open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['Ref', 'Pin', 'Function', 'Net'])
        for ref in PINOUT_REFS:
            lib = comps[ref]['lib']
            pins = [(p[1], fn) for p, fn in ((k, v) for k, v in pin_fn.items() if k[0] == lib)]
            numeric = lambda x: (0, int(x)) if x.isdigit() else (1, x)
            for pin, fn in sorted(pins, key=lambda t: numeric(t[0])):
                net = pin_net.get((ref, pin), 'NC')
                if net.startswith('unconnected-'):
                    net = 'NC'
                w.writerow([ref, pin, fn, net])

    with (here / 'netlist.csv').open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['Net', 'Nodes'])
        for name in sorted(nets):
            if name.startswith('unconnected-'):
                continue
            w.writerow([name, ' '.join(sorted(nets[name], key=lambda s: (refkey(s.split('.')[0]), s)))])
    print(len(rows), 'BOM lines;', sum(r[0] for r in rows), 'parts')


if __name__ == '__main__':
    main()

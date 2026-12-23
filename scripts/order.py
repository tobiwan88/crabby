"""JLCPCB order sheet: form options, part tiers, fees and estimate per package.

    python3 scripts/order.py        after building the packages

Writes ORDER.txt beside each upload set and prints a summary. Stock comes from the
availability.csv snapshots. Places no order. Fees are the published prices of
2026-12-23 (jlcpcb.com/help/article/pcb-assembly-price). PCB, shipping and tax
are only known at checkout.
"""
import csv
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARDS = 2                          # assembled samples per design, JLCPCB minimum
MAX_AGE = 7                         # days a stock snapshot may be old
SPARE = 20
SETUP = {1: 25.56, 2: 51.12}        # Standard PCBA by number of sides
STENCIL = {1: 8.21, 2: 16.42}
FEEDER, JOINT, XRAY, CONFIRM = 1.53, .0016, 1.64, .45

COMMON = {
    'Base material': 'FR-4',
    'PCB qty': '5 (minimum)',
    'Different design': '1',
    'Delivery format': 'Single PCB',
    'PCB thickness': '1.6 mm',
    'PCB color / silkscreen': 'Green / White',
    'Surface finish': 'ENIG',
    'Outer copper': '1 oz',
    'Mark on PCB': 'Remove mark',
    'Confirm production file': 'Yes',
    'PCBA type': 'STANDARD (Economic is not offered: Standard Only parts)',
    'PCBA qty': str(BOARDS),
    'Edge rails / fiducials': 'Added by JLCPCB',
    'Tooling holes': 'Added by JLCPCB',
    'Confirm parts placement': 'Yes',
    'Bake components': 'Yes if offered (moisture-sensitive modules and sensors)',
}
DESIGNS = {
    'A4': {
        'folder': 'ecad-1s', 'stock': 'JLC_overseas_stock_snapshot', 'sides': 1, 'count': 108,
        'xray': ('U1', 'U3', 'U4', 'U5', 'U7'),
        'options': {
            'Dimensions': '65 x 55 mm', 'Layers': '6',
            'Inner copper': '1 oz (0.5 oz is acceptable, see ecad-1s/ir_drop.py)',
            'Impedance control': 'No (USB is 12 Mbit/s over 30 mm)',
            'Via covering': 'Epoxy filled & capped (default on 6 layers, needed for via-in-pad)',
            'Min via hole / diameter': '0.3 mm / 0.5 mm',
            'Assembly side': 'Top',
        },
        'remark': 'Do not fit J1, J2, J4, J6. Rails: the USB socket and the radio module overhang the top '
                  'edge. Use routed slots with mouse bites, no V-cut and no tab under the overhang. '
                  'Do not modify pads or silkscreen. No part substitution.',
    },
    'FACE': {
        'folder': 'ecad-face', 'stock': 'JLC_stock_snapshot', 'sides': 2, 'count': 43,
        'xray': ('U1', 'U6'),
        'options': {
            'Dimensions': '36 x 24 mm', 'Layers': '4', 'Inner copper': '0.5 oz',
            'Impedance control': 'No', 'Via covering': 'Tented',
            'Min via hole / diameter': '0.3 mm / 0.6 mm',
            'Assembly side': 'Both',
        },
        'remark': 'J2 (FPC socket) is on top with its opening to the lower edge. Rails: routed slots with '
                  'mouse bites, no tab at J1, J2 or the side notch. Keep the U1 optical ports clean, no wash. '
                  'No part substitution.',
    },
}


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def sheet(rev, d):
    project = ROOT / 'track-c-hw-fw' / d['folder']
    package = ROOT / 'manufacturing' / f'JLCPCB-{rev}'
    stock = {r['LCSC']: r for r in rows(project / 'availability.csv')}
    bom, cpl = rows(package / 'BOM.csv'), rows(package / 'CPL.csv')
    assert len(cpl) == d['count'], f'{rev}: rebuild the package'
    assert {r['Layer'] for r in cpl} == ({'Top'} if d['sides'] == 1 else {'Top', 'Bottom'})
    sha = package / 'GIT_SHA'
    assert not sha.exists() or '+' not in sha.read_text(), f'{rev}: built from uncommitted design files'
    fitted = {r['Designator'] for r in cpl}
    need = {}
    for line in bom:
        need.setdefault(line['LCSC Part #'], []).extend(line['Designator'].split(','))
    parts, table, tiers = 0., [], {}
    for code, refs in need.items():
        r = stock[code]
        qty, have, price = BOARDS*len(refs), int(r[d['stock']]), float(r['Unit_price_USD_qty1'])
        age = (date.today() - date.fromisoformat(r['Checked'])).days
        assert age <= MAX_AGE, f'{code}: stock snapshot is {age} days old, run jlc_stock.py'
        assert have >= qty + SPARE, f'{code} {r["MPN"]}: {have} in stock, {qty} needed'
        tiers.setdefault(r['Class'], []).append(code)
        parts += qty*price
        table.append((r['Class'], code, r['MPN'], qty, have, price, r['SMT_service'], ' '.join(refs)))
    assert any(row[6] == 'Standard Only' for row in table)
    joints = sum(r['Ref'] in fitted for r in rows(project / 'pinout.csv'))
    fees = {
        'Setup': SETUP[d['sides']], 'Stencil': STENCIL[d['sides']],
        f'Feeder loading, {len(need)} part types': FEEDER*len(need),
        f'SMT, {BOARDS*joints} joints': JOINT*BOARDS*joints,
        f'X-ray, {BOARDS*len(d["xray"])} parts': XRAY*BOARDS*len(d['xray']),
        'Confirm placement': CONFIRM,
        f'Parts for {BOARDS} boards before losses': parts,
    }
    out = [f'CRABBY {rev} - JLCPCB order sheet - {date.today()}',
           f'Design commit {sha.read_text().strip()}' if sha.exists() else '',
           '', 'Upload Gerber.zip first, then BOM.csv and CPL.csv at the assembly step.', '']
    out += [f'  {k:26} {v}' for k, v in {**d['options'], **COMMON}.items()]
    out += ['', 'PCB and PCBA remark:', '  ' + d['remark'], '', 'Part tiers: ' +
            ', '.join(f'{k} {len(v)}' for k, v in sorted(tiers.items())), '',
            f'  {"tier":9} {"code":10} {"part":26} {"need":>4} {"stock":>9} {"USD":>8}  refs']
    out += [f'  {t:9} {c:10} {m:26} {q:4} {h:9} {p:8.4f}  {refs}'
            for t, c, m, q, h, p, _, refs in sorted(table, key=lambda x: (x[0] == 'Basic', -x[5]))]
    out += ['', 'Assembly estimate in USD, without PCB, shipping, tax and process losses:']
    out += [f'  {k:42} {v:8.2f}' for k, v in fees.items()]
    out += [f'  {"Total":42} {sum(fees.values()):8.2f}', '']
    (package / 'ORDER.txt').write_text('\n'.join(out))
    low = min(table, key=lambda x: x[4] - x[3])
    print(f'{rev}: Standard PCBA, {len(cpl)} placements, ' + ', '.join(f'{len(v)} {k}' for k, v in tiers.items())
          + f' part types, about {sum(fees.values()):.0f} USD plus PCB. Tightest stock {low[2]}: {low[4]}')


if __name__ == '__main__':
    for rev, design in DESIGNS.items():
        sheet(rev, design)

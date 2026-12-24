"""Refresh availability.csv for a Faceboard BOM from public JLCPCB catalog data.

    python3 jlc_stock.py [../ecad-face-d]

Only LCSC part numbers leave this machine.  A listing does not approve a PCB land
pattern.  Keep the previous snapshot on network or parsing failure.
"""
import csv
from datetime import date
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import time

here = Path(__file__).resolve().parent
API = 'https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList'


def catalog(code):
    if not re.fullmatch(r'C[0-9]+', code):
        raise ValueError(code)
    body = json.dumps({'keyword': code, 'currentPage': 1, 'pageSize': 5, 'searchSource': 'search'})
    out = subprocess.check_output(['curl', '-sS', '-m', '25', '-X', 'POST', API, '-H', 'Content-Type: application/json', '-d', body])
    hits = [c for c in json.loads(out)['data']['componentPageInfo']['list'] if c['componentCode'] == code]
    if len(hits) != 1:
        raise ValueError(f'catalog lookup for {code} returned {len(hits)} matches')
    return hits[0]


def service(code):
    page = subprocess.check_output(['curl', '-fsSL', '--retry', '2', '--max-time', '20', f'https://jlcpcb.com/partdetail/{code}'],
                                   encoding='utf-8')
    text = ' '.join(html.unescape(re.sub('<[^>]*>', ' ', page)).split())
    m = re.search(r'Assembly Type SMT Assembly PCBA Type (Standard Only|Economic and Standard) (.*?)Note:', text)
    if not m:
        raise ValueError(f'No PCBA service text for {code}')
    return m[1], 'Required' if 'X-ray Inspection Required' in m[2] else 'Unspecified'


def refresh(project):
    rows = []
    for row in csv.DictReader((project / 'bom.csv').open(encoding='utf-8-sig')):
        code = row['LCSC']
        if not code:
            continue
        c = catalog(code)
        svc, xray = service(code)
        klass = 'Basic' if c['componentLibraryType'] == 'base' else ('Preferred' if c.get('preferredComponentFlag') else 'Extended')
        price = c['componentPrices'][0]['productPrice'] if c['componentPrices'] else ''
        status = 'InStock' if c['stockCount'] > 0 else 'OutOfStock'
        rows.append([date.today().isoformat(), code, c['componentModelEn'], row['Ref'], row['Qty'],
                     c['stockCount'], status, klass, price, svc, xray, f'https://jlcpcb.com/partdetail/{code}'])
        print(code, c['componentModelEn'], c['stockCount'], klass, svc, flush=True)
        time.sleep(.5)
    out = project / 'availability.csv'
    tmp = out.with_suffix('.csv.tmp')
    with tmp.open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['Checked', 'LCSC', 'MPN', 'References', 'Qty_per_board', 'JLC_stock_snapshot', 'Status', 'Class',
                    'Unit_price_USD_qty1', 'SMT_service', 'Xray_listing', 'Source'])
        w.writerows(rows)
    tmp.replace(out)


if __name__ == '__main__':
    refresh(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else here)

"""Refresh stock, part class and price from public JLCPCB part pages and catalog.

Only the catalog codes leave this machine. A listing does not approve a PCB
land pattern. Keep the previous snapshot on network or parsing failure.
"""
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import html
import json
from pathlib import Path
import re
import subprocess
import time

here = Path(__file__).resolve().parent
API = 'https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList'


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def listing(code, mpn):
    if not re.fullmatch(r'C[0-9]+', code):
        raise ValueError(code)
    url = 'https://jlcpcb.com/partdetail/' + code
    page = subprocess.check_output(['curl', '-fsSL', '--retry', '2', '--max-time', '20', url],
                                   encoding='utf-8')
    title = re.search(r'<title>(.*?) \|', page)
    counts = set(re.findall(r'"overseasStockCount":(\d+)', page.replace(r'\"', '"')))
    status = set(re.findall(r'schema.org/(InStock|OutOfStock)', page))
    visible = ' '.join(html.unescape(re.sub('<[^>]*>', ' ', page)).split())
    service = re.search(r'Assembly Type SMT Assembly PCBA Type (Standard Only|Economic and Standard) (.*?)Note:', visible)
    if (not title or html.unescape(title[1]) != mpn or len(counts) != 1
            or len(status) != 1 or not service):
        raise ValueError(f'Check listing and Standard PCBA eligibility for {code} {mpn}')
    return [int(counts.pop()), status.pop(), url, service[1],
            'Required' if 'X-ray Inspection Required' in service[2] else 'Unspecified']


def catalog(code):
    """Basic parts have no extended fee. Price is for one piece in USD."""
    body = json.dumps({'keyword': code, 'currentPage': 1, 'pageSize': 5, 'searchSource': 'search'})
    reply = subprocess.check_output(['curl', '-sS', '-m', '25', '-X', 'POST', API,
                                     '-H', 'Content-Type: application/json', '-d', body])
    hit, = [c for c in json.loads(reply)['data']['componentPageInfo']['list'] if c['componentCode'] == code]
    kind = 'Basic' if hit['componentLibraryType'] == 'base' else (
        'Preferred' if hit['preferredComponentFlag'] else 'Extended')
    return kind, hit['componentPrices'][0]['productPrice'] if hit['componentPrices'] else ''


def lookup(job):
    code, mpn = job
    # Transient responses can omit the offer or say too many requests. Require
    # a complete, internally consistent page even on the last attempt.
    for attempt in range(5):
        try:
            return listing(code, mpn) + list(catalog(code))
        except (ValueError, TypeError, KeyError, subprocess.CalledProcessError):
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def refresh():
    names = {r['code']: r['MPN'] for r in rows(here.parents[1]/'docs/parts.csv')}
    fitted = [r for r in rows(here/'bom.csv') if r['Process'] != 'Manual THT']
    # JLCPCB throttles above a few parallel requests.
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lookup, [(r['LCSC'], names[r['LCSC']]) for r in fitted]))
    data = []
    for row, result in zip(fitted, results):
        code = row['LCSC']
        data.append([date.today().isoformat(), code, names[code], row['Ref'], 2*int(row['Qty']), *result])
        print(code, names[code], *result[:2], result[3], *result[5:])
    out = here/'availability.csv'
    temp = out.with_suffix('.csv.tmp')
    with temp.open('w', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow(['Checked','LCSC','MPN','References','Required_two_boards_before_attrition',
                         'JLC_overseas_stock_snapshot','Status','Source','SMT_service','Xray_listing','Class','Unit_price_USD_qty1'])
        writer.writerows(data)
    temp.replace(out)


if __name__ == '__main__':
    refresh()

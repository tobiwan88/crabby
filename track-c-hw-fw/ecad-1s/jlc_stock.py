"""Refresh the Standard PCBA snapshot from public JLCPCB part pages.

Only the catalog codes leave this machine. A listing does not approve a PCB
land pattern. Keep the previous snapshot on network or parsing failure.
"""
import csv
from datetime import date
import html
from pathlib import Path
import re
import subprocess
import time

here = Path(__file__).resolve().parent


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


def refresh():
    catalog = {r['code']: r['MPN'] for r in rows(here.parents[1]/'docs/parts.csv')}
    data = []
    for row in rows(here/'bom.csv'):
        if row['Process'] == 'Manual THT':
            continue
        code = row['LCSC']
        mpn = catalog[code]
        # A transient catalog response can omit the structured offer. Require
        # a complete, internally consistent page even on the last attempt.
        for attempt in range(3):
            try:
                result = listing(code, mpn)
                break
            except (ValueError, subprocess.CalledProcessError):
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        data.append([date.today().isoformat(), code, mpn, row['Ref'], 2*int(row['Qty']), *result])
        print(code, mpn, *result[:2], result[3], flush=True)
        time.sleep(.5)
    out = here/'availability.csv'
    temp = out.with_suffix('.csv.tmp')
    with temp.open('w', newline='') as file:
        writer = csv.writer(file, lineterminator='\n')
        writer.writerow(['Checked','LCSC','MPN','References','Required_two_boards_before_attrition',
                         'JLC_overseas_stock_snapshot','Status','Source','SMT_service','Xray_listing'])
        writer.writerows(data)
    temp.replace(out)


if __name__ == '__main__':
    refresh()

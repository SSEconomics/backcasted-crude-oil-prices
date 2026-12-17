"""Build or check the offline RAC, WTI and Brent calculator."""
import argparse
import csv
from datetime import date
from decimal import Decimal
import json
import re
from pathlib import Path
from statistics import mean

from rebuild import HERE, MASTER, months, read, require

HTML = HERE.parent / 'docs' / 'index.html'
RAC_COLUMNS = ('rac', 'rac_lastday_expost', 'rac_lastday_rt', 'rac_average_rt')


START = {'rac': '1990-01', 'wti': '1986-01', 'brent': '1987-06'}


def observations():
    """Check anchor months and price calculations before selecting recorded vintages."""
    data = read(MASTER)
    monthly = dict(zip(months('1973-01', '2099-12'), data))
    require(len(data) == len(monthly), 'Check master calendar')
    for t, row in monthly.items():
        require(row['Date'] == t[:4] + 'M' + str(int(t[5:])), f'Date mismatch in {t}')
    last = max(t for t, r in monthly.items() if r['rac'] != '.')
    inputs = read(HERE / 'inputs' / 'rac_inputs.csv')
    result = []
    for t, anchor in zip(months('1983-08', last), inputs, strict=False):
        require(t == anchor['origin'], f'Origin mismatch in {t}')
        row = monthly[t]
        ref = anchor['reference']
        for price, estimate in [('wti', 'rac_average_rt'), ('wti_lastday', 'rac_lastday_rt')]:
            value = (Decimal(anchor['imported_rac']) * Decimal(row[price])
                     / Decimal(monthly[ref]['wti']))
            require(abs(value - Decimal(row[estimate])) < Decimal('1e-12'),
                    f'Check {estimate} in {t}')
        result.append([t, *(float(row[k]) for k in RAC_COLUMNS), ref,
                       float(anchor['imported_rac'])])
    require(result[-1][0] == last and result[77][0] == '1990-01', 'Incomplete RAC sample')
    values = {'rac': [row for row in result if row[0] >= START['rac']]}
    for market in ('wti', 'brent'):
        values[market] = [[t, float(row[market]), float(row[market+'_lastday'])]
                          for t, row in monthly.items()]
    return values


def evaluate(values, h=1, market="rac", backcasts=False):
    """No-change forecasts of the single monthly level h months after each origin."""
    for now, later in zip(values, values[h:]):
        if not backcasts and now[0] < START[market]:
            continue
        y = later[1]
        if market != 'rac':
            t, avg, close = now
            yield {
                'origin': t, 'target': later[0], 'horizon': h,
                market+'_origin': avg, market+'_target': y, market+'_lastday': close,
                'se_average': (y-avg)**2, 'se_lastday': (y-close)**2,
                'hit_lastday': int((close-avg)*(y-avg) > 0),
            }
            continue
        t, rac, ex, rt, avg, ref, source = now
        change = y - rac
        yield {
            'origin': t, 'target': later[0], 'horizon': h,
            'reference': ref, 'vintage_rac': source, 'rac_origin': rac, 'rac_target': y,
            'rac_lastday_expost': ex, 'rac_average_rt': avg, 'rac_lastday_rt': rt,
            'se_expost': (y-ex)**2, 'se_rt': (y-rt)**2,
            'se_average_expost': change**2, 'se_average_rt': (y-avg)**2,
            'hit_expost': int((ex-rac)*change > 0),
            'hit_rt_common': int((rt-rac)*change > 0),
            'hit_rt_own': int((rt-avg)*change > 0),
        }


def display(t):
    return date.fromisoformat(t+'-01').strftime('%B %Y')


def render(values, release):
    template = (HERE / 'forecast_template.html').read_text(encoding='utf-8')
    keys = {'RELEASE_DATE': display(release), 'START_MONTHS': json.dumps(START),
            'DATA_PLACEHOLDER': json.dumps(values, separators=(',', ':'))}
    for key, val in keys.items():
        require(key in template, f'Missing template parameter {key}')
        template = template.replace(key, val)
    return template


def release_month():
    cff = (HERE.parent / 'CITATION.cff').read_text(encoding='utf-8')
    version = re.search(r'^version: "([0-9]{4})[.]([0-9]{2})(?:[.][0-9]+)?"$', cff, re.M)
    require(version, 'Check release version in CITATION.cff')
    return version[1] + '-' + version[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', default=release_month(), help='Release month, YYYY-MM')
    parser.add_argument('--write', action='store_true', help='Refresh the calculator.')
    parser.add_argument('--csv', type=Path, help='Write a new file of individual forecast errors')
    parser.add_argument('--horizon', type=int, choices=range(1,37), default=1)
    parser.add_argument('--series', choices=START, default='rac')
    parser.add_argument('--backcasts', action='store_true', help='Include pre-spot WTI or Brent.')
    args = parser.parse_args()
    if args.series == 'rac' and args.backcasts:
        parser.error('--backcasts only applies to WTI or Brent')
    data = observations()
    page = render(data,args.release)
    results = list(evaluate(data[args.series], args.horizon, args.series, args.backcasts))
    if args.series == 'rac':
        require(all(r['hit_expost']==r['hit_rt_own'] for r in results),
                'Forecast signals differ using own monthly baselines')
    if args.write:
        HTML.parent.mkdir(exist_ok=True)
        HTML.write_text(page, encoding='utf-8')
    else:
        require(HTML.read_text(encoding='utf-8') == page, 'Refresh interactive results with --write')
    if args.csv:
        with args.csv.open('x',newline='',encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(results[0]))
            writer.writeheader()
            writer.writerows(results)
    print(f"{len(results)} origins, {results[0]['origin']} to {results[-1]['origin']}, h={args.horizon}")
    for k in results[0]:
        if k.startswith(('se_', 'hit_')):
            print(f'Mean {k}: {mean(row[k] for row in results):.6f}')


if __name__ == '__main__':
    main()

"""Build or check the self-contained RAC calculator."""
import argparse
import csv
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
from statistics import mean

from rebuild import HERE, MASTER, months, read, require

HTML = HERE.parent / 'docs' / 'index.html'
RAC_COLUMNS = ('rac', 'rac_lastday_expost', 'rac_lastday_rt', 'rac_average_rt')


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
    return result


def evaluate(values, h=1):
    """No-change forecasts of the single monthly level h months after each origin."""
    for now, later in zip(values, values[h:]):
        t, rac, ex, rt, avg, ref, source = now
        if t < '1990-01':
            continue
        y = later[1]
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
    keys = {'RELEASE_DATE': display(release), 'LAST_TARGET': display(values[-1][0]),
            'DATA_PLACEHOLDER': json.dumps(values, separators=(',', ':'))}
    for key, val in keys.items():
        require(key in template, f'Missing template parameter {key}')
        template = template.replace(key, val)
    return template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', default='2026-12', help='Release month, YYYY-MM')
    parser.add_argument('--write', action='store_true', help='Refresh the calculator.')
    parser.add_argument('--csv', type=Path, help='Write a new file of individual forecast errors')
    parser.add_argument('--horizon', type=int, choices=range(1,37), default=1)
    args = parser.parse_args()
    data = observations()
    page = render(data,args.release)
    results = list(evaluate(data, args.horizon))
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
    for k in ('se_expost','se_rt','se_average_expost','se_average_rt',
              'hit_expost','hit_rt_common','hit_rt_own'):
        print(f'Mean {k}: {mean(row[k] for row in results):.6f}')


if __name__ == '__main__':
    main()

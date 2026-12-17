"""Extract the three inputs for rebuild.py from archived source workbooks.

Optional maintenance step. The distributed extracts run without pandas or Excel.
Inputs are local. The program writes a new directory and never edits a workbook.
"""
import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re

import pandas as pd

MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
RAC = 'Refiner Acquisition Cost of Crude Oil, Imported'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def value(x):
    return '' if pd.isna(x) else format(Decimal(str(x)).normalize(), 'f')


def petroleum(path, columns):
    raw = pd.read_excel(path, sheet_name='Data 1', header=1)
    data = raw.iloc[1:].infer_objects().set_index('Sourcekey')[columns].apply(pd.to_numeric)
    data.index = pd.to_datetime(data.index)
    require(data.index.is_unique and not data.index.hasnans, f'Check dates in {path}')
    return data.dropna(how='all').sort_index()


def vintage(label):
    match = re.fullmatch(r'mer_([a-z]{3})_(\d{2})', str(label).strip().lower())
    require(match is not None, f'Unknown vintage {label}')
    year = int(match[2])
    return pd.Period(year=year+(1900 if year >= 90 else 2000),
                     month=MONTHS.index(match[1])+1, freq='M')


def macro(args, end):
    cpi = pd.read_excel(args.pcpi, sheet_name='pcpi', index_col='DATE')
    cpi.index = pd.PeriodIndex(cpi.index.str.replace(':', '-'), freq='M')
    cpi = cpi[f'PCPI{end.year%100:02d}M{end.month}']
    require(cpi.index.is_unique and cpi.last_valid_index() >= end-1, 'Stale CPI vintage')
    mer = pd.read_excel(args.mer, sheet_name='Monthly Data', header=8, index_col='Month')[RAC]
    mer = mer[mer.index.notna()]
    mer.index = pd.PeriodIndex([f'{s[:4]}-{MONTHS.index(s[5:8].lower())+1:02d}'
                                for s in mer.index], freq='M')
    mer = pd.to_numeric(mer.replace('Not Available', None)).dropna()
    require(mer.index.equals(pd.period_range('1974-01',mer.index[-1],freq='M')), 'MER gap')
    vint = pd.read_excel(args.rac, sheet_name='nominal RAC', index_col='date')
    vint.index = pd.to_datetime(vint.index).to_period('M')
    vint.columns = pd.PeriodIndex([vintage(c) for c in vint])
    vint = vint.loc[:, :end].apply(pd.to_numeric)
    require(vint.columns.equals(pd.period_range('1990-01', end, freq='M'))
            and vint.index.equals(pd.period_range('1973-01',vint.index[-1],freq='M')),
            'Check RAC observation and vintage dates')
    last = vint[end].loc['1974-01':].dropna()
    require(last.index.equals(mer.index) and (last-mer).abs().max() < 1e-9,
            'The selected vintage and imported MER RAC disagree')
    rac = pd.concat([vint[end].loc['1973'], mer])
    anchors = []
    for origin, series in vint.items():
        ref = series.last_valid_index()
        require(ref is not None and ref <= origin and series.loc[:ref].notna().all(),
                f'Check RAC vintage {origin}')
        anchors.append([origin, ref, value(series.at[ref])])
    # Use January 1990 data for the earlier reconstruction. The reference
    # month precedes the proxy month by that first observed release lag.
    first, ref, _ = anchors[0]
    lag = first.ordinal - ref.ordinal
    early = [[t, t-lag, value(vint.at[t-lag,first])] for t in
             pd.period_range(pd.Period('1983-04')+lag, first-1, freq='M')]
    return cpi, rac, early+anchors


def spot(args, end):
    keys = ['RWTC','RBRTE']
    published = petroleum(args.monthly, keys)
    published.index = published.index.to_period('M')
    require(published.index.is_unique and end in published.index, 'Check monthly file')
    daily = [petroleum(path, keys) for path in [*args.archive, args.daily]]
    closes = {}
    for key, start in zip(keys, ['1986-01','1987-06']):
        history = daily[0][key].dropna()
        for book in daily[1:]:
            new = book[key].dropna()
            common = new.index.intersection(history.index)
            require(len(common) and new.loc[common].eq(history.loc[common]).all(),
                    f'Check overlapping {key} daily prices')
            history = history.combine_first(new).sort_index()
        require(end+1 in daily[-1][key].dropna().index.to_period('M'),
                f'Wait for the first {key} quote in the following month')
        q = history.loc[start:str(end)]
        final = q.groupby(q.index.to_period('M')).tail(1)
        closes[key] = {day.to_period('M'): [day.date(),value(price)]
                       for day,price in final.items()}
        calendar = pd.period_range(start, end, freq='M')
        require(list(closes[key]) == list(calendar)
                and published[key].reindex(calendar).notna().all(), f'Gap in {key}')
        # November 2026 was distributed with sub-cent precision. Retain it
        # only if supported by both the daily history and the published series.
        nov = pd.Period('2026-11')
        if nov <= end:
            quotes = q.loc[str(nov)]
            mean = sum(Decimal(str(x)) for x in quotes) / len(quotes)
            require(mean.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
                    == Decimal(str(published.at[nov,key])), f'Check November {key}')
            published.at[nov,key] = float(format(mean,'.10g'))
    return published, closes


def extract(args):
    end = pd.Period(args.through, freq='M')
    cpi, rac, anchors = macro(args, end)
    published, closes = spot(args,end)
    rows = []
    for t in pd.period_range('1973-01', end, freq='M'):
        row = [t, value(cpi.get(t)), value(rac.get(t))]
        for key in ('RWTC','RBRTE'):
            if t in closes[key]:
                row.extend([value(published.at[t,key]), *closes[key][t]])
            else:
                row.extend(['','',''])
        rows.append(row)
    front = petroleum(args.futures, ['RCLC1']).RCLC1.loc['1983-04':'1986-01'].dropna()
    require(len(front)==711, 'Check archived front contract')
    args.out.mkdir(parents=True, exist_ok=False)
    def write(name, header, records):
        with (args.out/name).open('x',newline='',encoding='utf-8') as file:
            writer = csv.writer(file, lineterminator='\n')
            writer.writerow(header.split())
            writer.writerows(records)
    write('monthly.csv','period pcpi imported_rac wti_mean wti_date wti_close '
          'brent_mean brent_date brent_close',rows)
    write('rac_inputs.csv','origin reference imported_rac',anchors)
    write('front.csv','date RCLC1',[(d.date(),value(x)) for d,x in front.items()])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through',required=True,help='Last complete month, YYYY-MM')
    parser.add_argument('--archive',type=Path,action='append',required=True,
                        help='Preserved daily spot workbook. Repeat for additional archives.')
    for name in ['monthly','daily','futures','pcpi','mer','rac','out']:
        parser.add_argument('--'+name,type=Path,required=True)
    extract(parser.parse_args())

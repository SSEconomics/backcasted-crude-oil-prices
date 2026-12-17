"""Extract the three inputs for rebuild.py from archived source workbooks.

Optional maintenance step. The distributed extracts run without pandas or Excel.
Inputs are local. The program writes a new directory and never edits a workbook.
"""
import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re
import shutil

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


def extend(args, end, cpi, rac, anchors):
    """Append one confirmed spot month, retaining archived quotes from prior releases."""
    def prior(name):
        with (args.extend/name).open(encoding='utf-8-sig', newline='') as stream:
            return list(csv.reader(stream))[1:]

    rows = prior('monthly.csv')
    calendar = pd.period_range('1973-01', end-1, freq='M')
    require([row[0] for row in rows] == list(map(str, calendar)), 'Extend one month at a time')
    require(prior('rac_inputs.csv') == [list(map(str, a)) for a in anchors[:-1]],
            'The history of reported RAC vintages changed')
    for t, row in zip(calendar, rows):
        row[1] = value(cpi.get(t))
        if t.year >= 1974:
            row[2] = value(rac.get(t))

    keys = ['RWTC', 'RBRTE']
    monthly = petroleum(args.monthly, keys)
    monthly.index = monthly.index.to_period('M')
    require(monthly.index.is_unique and end in monthly.index, 'Wait for the monthly spot file')
    daily = petroleum(args.daily, keys)
    archives = [petroleum(f, keys) for f in args.archive]
    latest = [end, value(cpi.get(end)), value(rac.get(end))]
    for k in keys:
        require(pd.notna(monthly.at[end,k]), f'Wait for published {k} in {end}')
        observed = daily[k].dropna()
        require(end+1 in observed.index.to_period('M'), f'Wait for {k} in {end+1}')
        pieces = [book.loc[book.index.to_period('M') == end, k] for book in [*archives, daily]]
        quotes = pd.concat(pieces).dropna().sort_index()
        require(len(quotes) and quotes.groupby(level=0).nunique().eq(1).all(),
                f'Check missing or conflicting daily quotes for {k}')
        quotes = quotes[~quotes.index.duplicated()]
        avg = sum(Decimal(str(x)) for x in quotes) / len(quotes)
        official = value(monthly.at[end,k])
        close = quotes.index[-1].date()
        print(k, end, len(quotes), 'trading days, daily mean', avg, 'published', official,
              'final quote', close, quotes.iloc[-1])
        matches = avg.quantize(Decimal('.01'), rounding=ROUND_HALF_UP) == Decimal(official)
        if not matches:
            print('REVIEW daily coverage and published average before release:', k, end)
        if end == pd.Period('2026-11'):
            require(matches, f'Check November {k}')
            official = format(avg, '.10g')
        latest.extend([official, close, value(quotes.iloc[-1])])
    return rows + [latest]


def extract(args):
    end = pd.Period(args.through, freq='M')
    cpi, rac, anchors = macro(args, end)
    if args.extend:
        rows = extend(args, end, cpi, rac, anchors)
    else:
        require(args.archive and args.futures, 'Provide --archive and --futures or use --extend')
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
    if args.extend:
        shutil.copyfile(args.extend/'front.csv', args.out/'front.csv')
    else:
        write('front.csv','date RCLC1',[(d.date(),value(x)) for d,x in front.items()])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through',required=True,help='Last complete month, YYYY-MM')
    parser.add_argument('--extend', type=Path, help='Previous input folder for one monthly update')
    parser.add_argument('--futures', type=Path)
    parser.add_argument('--archive',type=Path,action='append',default=[],
                        help='Preserved daily spot workbook. Repeat for additional archives.')
    for name in ['monthly','daily','pcpi','mer','rac','out']:
        parser.add_argument('--'+name,type=Path,required=True)
    extract(parser.parse_args())

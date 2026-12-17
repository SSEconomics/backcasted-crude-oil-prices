"""Rebuild all eleven fields from the supplied extracts with standard Python 3.10+."""
import argparse
import csv
import hashlib
from datetime import date
from decimal import Decimal as D, localcontext
from pathlib import Path

HERE = Path(__file__).resolve().parent
MASTER = HERE.parent / 'MasterFile_CDataM.csv'
FIELDS = ('Date month cpi_us wti wti_lastday brent brent_lastday rac '
          'rac_lastday_expost rac_average_rt rac_lastday_rt').split()

# SHA-256 of period,date,close lines through November 2026. A replacement
# daily file with missing late-month quotes must not silently rewrite history.
CLOSE_HASH = {
    'wti': '2bf1fdad3dc5b2e24668cc6862922a0f125b1363a01a0cc55169f766ffa3c795',
    'brent': '30b508de68b8146fde1ed05e57b02bc2fb9409ebce09929bceba266890d29248',
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def months(first, last):
    year, month = map(int, first.split('-'))
    while f'{year:04}-{month:02}' <= last:
        yield f'{year:04}-{month:02}'
        year, month = year + month//12, month%12 + 1


def text(x, digits=None):
    if x is None:
        return '.'
    if digits:
        x = D(format(x, f'.{digits}g'))
    return format(x.normalize(), 'f')


def futures(folder):
    # Prices are reported in cents. Keep the entire average when linking.
    quotes = read(folder/'front.csv')
    days = [date.fromisoformat(r['date']) for r in quotes]
    require(len(days)==711 and days==sorted(set(days)), 'Check RCLC1 daily calendar')
    groups = {}
    for r in quotes:
        groups.setdefault(r['date'][:7], []).append(D(r['RCLC1']))
    require(list(groups)==list(months('1983-04','1986-01')), 'RCLC1 splice gap')
    return {t: (sum(q)/len(q), q[-1]) for t,q in groups.items()}


def backcasts(rows, front):
    """Separate mean and close links. Retain the published history at both joins."""
    wti, brent = {}, {}
    for key, prices, start in [('wti',wti,'1986-01'),('brent',brent,'1987-06')]:
        for t, r in rows.items():
            if t >= start:
                require(r[key+'_date'][:7]==t, f'{key} close outside {t}')
                prices[t] = (D(r[key+'_mean']), D(r[key+'_close']))
        lines = ''.join(f"{t},{r[key+'_date']},{r[key+'_close']}\n"
                        for t, r in rows.items() if start <= t <= '2026-11')
        require(hashlib.sha256(lines.encode()).hexdigest()==CLOSE_HASH[key],
                f'Check {key} close dates and prices against the preserved daily archive')
    anchor = '1986-01'
    for t in months('1983-04','1985-12'):
        wti[t] = tuple(wti[anchor][i]*front[t][i]/front[anchor][i] for i in (0,1))
    for t in months('1973-01','1983-03'):
        cost = D(rows[t]['imported_rac'])
        # Only the original 1973 spot splice used the cent-valued imputation.
        if t < '1974-01':
            cost = cost.quantize(D('.01'))
        wti[t] = tuple(price*cost/D(rows['1983-04']['imported_rac'])
                       for price in wti['1983-04'])

    # The previously released Brent history used the old WTI means in
    # these two months. The corrected WTI series itself is never overwritten.
    prior_mean = {'1986-02': D('15.45'), '1986-07': D('11.58')}
    link = '1987-06'
    for t in months('1973-01','1987-05'):
        mean = prior_mean.get(t, wti[t][0])
        close = D(text(wti[t][1],10))  # inherited WTI close precision
        brent[t] = (brent[link][0]*mean/wti[link][0],
                    brent[link][1]*close/wti[link][1])
    return wti, brent


def build(folder):
    data = read(folder/'monthly.csv')
    end = data[-1]['period']
    require([r['period'] for r in data]==list(months('1973-01',end)), 'Monthly gap')
    rows = {r['period']:r for r in data}
    anchors = read(folder/'rac_inputs.csv')
    require([a['origin'] for a in anchors]==list(months('1983-08',end)), 'RAC origin gap')
    rt = {a['origin']:a for a in anchors}
    wti, brent = backcasts(rows, futures(folder))
    # Serialize historical backcasts at their original precision. All RAC
    # calculations use exactly the WTI values that a reader sees in the CSV.
    wti = {t:tuple(text(v,10 if t<'1986-01' else None) for v in pair)
           for t,pair in wti.items()}
    result = []
    for t,r in rows.items():
        year, month = map(int,t.split('-'))
        w, close = wti[t]
        b, bclose = (text(v,10 if t<'1987-06' else None) for v in brent[t])
        rac = text(D(r['imported_rac']),10 if t<'1974-01' else None) if r['imported_rac'] else '.'
        ex_post = D(rac)*D(close)/D(w) if rac!='.' else None
        average_rt = real_time = None
        if t in rt:
            ref = rt[t]['reference']
            require('1983-04' <= ref <= t, f'Invalid reference for {t}')
            ref_cost = D(rt[t]['imported_rac'])
            ref_wti = D(wti[ref][0])
            require(ref_cost > 0 and ref_wti > 0, f'Check source prices at {t}')
            average_rt = ref_cost * D(w) / ref_wti
            real_time = ref_cost * D(close) / ref_wti
        result.append([f'{year}M{month}', str(month), r['pcpi'] or '.', w, close,
                       b, bclose, rac, text(ex_post,17), text(average_rt,17), text(real_time,17)])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,default=HERE/'inputs')
    parser.add_argument('--output',type=Path,help='Write a new file instead of checking the release')
    args = parser.parse_args()
    with localcontext() as ctx:
        ctx.prec = 40
        rows = build(args.inputs)
    if args.output:
        with args.output.open('x',encoding='utf-8',newline='') as file:
            csv.writer(file).writerows([FIELDS,*rows])
        print(f'Wrote {len(rows)} months to {args.output}')
    else:
        with MASTER.open(encoding='utf-8-sig',newline='') as file:
            expected = list(csv.reader(file))
        require(expected[0]==FIELDS and len(expected)==len(rows)+1, 'Check master dimensions')
        for obs, ref in zip(rows, expected[1:]):
            require(obs==ref, f"Mismatch in {obs[0]}: {[k for k,x,y in zip(FIELDS,obs,ref) if x!=y]}")
        print(f'All {len(rows)} months and {len(FIELDS)} fields match exactly.')


if __name__ == '__main__':
    main()

"""python examples/no_change.py 1 [CSV path or URL]. Standard Python 3.10+."""
import argparse
import csv
from io import StringIO
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

URL = "https://raw.githubusercontent.com/SSEconomics/backcasted-crude-oil-prices/main/MasterFile_CDataM.csv"
LOCAL = Path("MasterFile_CDataM.csv")
PAIRS = [("wti", "wti", "wti_lastday"), ("brent", "brent", "brent_lastday"),
         ("rac", "rac", "rac_lastday_expost"), ("rac", "rac_average_rt", "rac_lastday_rt")]

def ym(k):
    return f"{k//12:04}-{k%12+1:02}"

def no_change(source, h):
    if source.startswith("https://"):
        with urlopen(source, timeout=30) as response:
            text = response.read().decode("utf-8-sig")
    else:
        text = Path(source).read_text(encoding="utf-8-sig")
    oil = list(csv.DictReader(StringIO(text)))
    months = [int(x["Date"][:4])*12 + int(x["month"])-1 for x in oil]
    if not months or months != list(range(months[0], months[-1]+1)):
        raise ValueError("Expected consecutive monthly observations.")
    forecasts = []
    for i, (k, row) in enumerate(zip(months, oil)):
        if k < 1990*12:
            continue
        f = {"origin": ym(k), "target": ym(k+h)}
        # Only the realized outcome uses a future row.
        for price in ("wti", "brent", "rac"):
            f["actual_"+price] = oil[i+h][price] if i+h < len(oil) else "."
        for _, avg, eom in PAIRS:
            f[avg], f[eom] = row[avg], row[eom]
        forecasts.append(f)
    return forecasts

def scores(forecasts):
    for target, avg, eom in PAIRS:
        keys = ["actual_"+target, avg, eom]
        sample = [[float(f[k]) for k in keys] for f in forecasts
                  if all(f[k] not in (".", "") for k in keys)]
        yield (target, avg, eom, len(sample), mean((y-a)**2 for y,a,b in sample),
               mean((y-b)**2 for y,a,b in sample))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("h", nargs="?", default=1, type=int, choices=range(1,37))
    parser.add_argument("source", nargs="?", default=str(LOCAL) if LOCAL.exists() else URL)
    parser.add_argument("--csv", help="Save all forecasts to a new CSV file.")
    args = parser.parse_args()
    forecasts = no_change(args.source, args.h)
    print("Target  Monthly forecast  Month-end forecast     N    Monthly MSFE  Month-end MSFE")
    for t,a,b,n,ma,mb in scores(forecasts):
        print(f"{t:8}{a:18}{b:22}{n:4}  {ma:14.6f}  {mb:14.6f}")
    print("Latest row", forecasts[-1])
    if args.csv:
        with open(args.csv, "x", newline="", encoding="utf-8") as out:
            writer = csv.DictWriter(out, fieldnames=list(forecasts[0]))
            writer.writeheader()
            writer.writerows(forecasts)

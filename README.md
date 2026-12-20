# Monthly crude oil prices since 1973

[![Zenodo DOI for all versions](https://zenodo.org/badge/DOI/10.5281/zenodo.25465582.svg)](https://doi.org/10.5281/zenodo.25465582)

**[Download CSV](https://raw.githubusercontent.com/SSEconomics/backcasted-crude-oil-prices/main/MasterFile_CDataM.csv)** · [Forecast calculator](https://sseconomics.github.io/backcasted-crude-oil-prices/) · [Documentation (PDF)](Price%20Data%20Documentation.pdf)

Monthly averages and end-of-month prices for West Texas Intermediate (WTI), Brent and the U.S. refiner acquisition cost of imported crude oil (RAC). Prices are in nominal U.S. dollars per barrel. Updated monthly. [Previous releases](https://github.com/SSEconomics/backcasted-crude-oil-prices/releases) are available for replication.

| Series | Monthly average | End of month |
| --- | --- | --- |
| WTI spot | `wti` | `wti_lastday` |
| Brent spot | `brent` | `brent_lastday` |
| Imported RAC, ex post | `rac` | `rac_lastday_expost` |
| Imported RAC, vintage-based | `rac_average_rt` | `rac_lastday_rt` |

The spot series include historical backcasts. Both month-end RAC prices are estimates. For vintage-based comparisons, pair `rac_average_rt` with `rac_lastday_rt`. Only RAC varies by vintage.

## No-change forecasts

[Stata](examples/no_change.do) · [R](examples/no_change.R) · [Python](examples/no_change.py)

Each script loads the CSV and carries forward the monthly average and month-end price. Run the command for your software from the repository root. Change 1 to any horizon up to 36 months. The examples start in January 1990.

```text
do examples/no_change.do 1
Rscript examples/no_change.R 1
python examples/no_change.py 1
```

The [forecast calculator](https://sseconomics.github.io/backcasted-crude-oil-prices/) compares the two prices as forecasts of a future monthly average. Select RAC, WTI or Brent and download monthly results, summaries or a figure. By default, the chart shows the ratio of month-end to monthly average mean squared forecast error (MSFE) over an expanding window. A ratio below one favors the month-end price. See [rw-cheatsheet](https://github.com/SSEconomics/rw-cheatsheet) for forecast methods.

[Rebuild the data](code/README.md) · [Full RAC vintages](https://github.com/SSEconomics/real-time-crude-oil-market-data) · [Download calculator for offline use](https://github.com/SSEconomics/backcasted-crude-oil-prices/raw/refs/heads/main/docs/index.html)

## Methods

Each row is a calendar month. `Date` gives the year and month (e.g. `1973M1`), `month` runs from 1 to 12, and a period (`.`) marks a missing value. `cpi_us` is the seasonally adjusted U.S. CPI for All Urban Consumers in index points from the [Philadelphia Fed’s PCPI database](https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/pcpi).

### WTI and Brent

We use [EIA monthly spot prices](https://www.eia.gov/dnav/pet/pet_pri_spt_s1_m.htm), the simple averages of trading-day closes. For November 2026 we retain extra precision from the daily means, which agree with the published averages to the cent. Each market’s month-end price is the last trading day’s spot quote. Trading dates can differ. We preserve archived closes because some historical quotes are missing from current EIA daily files. See the [daily spot price audit](https://github.com/SSEconomics/eia-daily-oil-spot-audit).

Observed prices begin in January 1986 for WTI and June 1987 for Brent, the first full month after partial coverage in May. The calculator uses these starts unless you select **Include backcasts**.

### Historical backcasts

We link averages and closing prices separately. Multiply the price in the link month by the ratio of the indicator in the earlier month to its value in the link month.

| Backcast | Indicator | Link month |
| --- | --- | --- |
| WTI, April 1983 to December 1985 | Front-month WTI futures average or final quote | January 1986 |
| WTI, January 1973 to March 1983 | Monthly imported RAC for both prices | April 1983 |
| Brent, January 1973 to May 1987 | WTI average or final quote | June 1987 |

Before April 1983, the two WTI prices move in fixed proportions. The [rebuild code](code/rebuild.py) preserves the original precision and the two historical WTI averages used in the Brent backcast.

### Imported RAC

`rac` is the latest monthly U.S. refiner acquisition cost of imported crude oil from the [EIA Monthly Energy Review](https://www.eia.gov/totalenergy/data/monthly/), Table 9.1. The 1973 values follow Mork (1989). RAC typically arrives two months after the observation month.

**Ex post.** Multiply the month’s published RAC by the ratio of the final WTI price to the WTI average for that month. This requires RAC released after month-end.

`rac_lastday_expost = rac × wti_lastday / wti`

**RAC vintages.** At each month-end, find the last reported RAC in that vintage. Divide it by the WTI average for the **same observation month** to get a factor. Apply that factor to the current month’s WTI prices.

- `rac_average_rt = factor × wti`
- `rac_lastday_rt = factor × wti_lastday`

Both estimates use the latest verified WTI history. The [reference file](code/inputs/rac_inputs.csv) gives each vintage’s observation month and RAC value. Recorded vintages and the RAC calculator sample start in January 1990. For August 1983 through December 1989, we use the January 1990 history and a four-month lag. Earlier estimates are missing because the required WTI reference price would itself be based on RAC.

## Citation

SSEconomics (2026). *WTI, Brent and imported RAC: Monthly average and end-of-month crude oil prices since 1973* ([v2026.12.1](https://github.com/SSEconomics/backcasted-crude-oil-prices/releases/tag/v2026.12.1)) [Data set]. Zenodo. <https://doi.org/10.5281/zenodo.25465583> · [Citation file](CITATION.cff)

Ellwanger, R. and S. Snudden (2023). [Forecasts of the Real Price of Oil Revisited: Do They Beat the Random Walk?](https://doi.org/10.1016/j.jbankfin.2023.106962) *Journal of Banking & Finance*, 154, 106962. Report the series, sample and release tag or commit.

<details>
<summary>Additional sources and replication files</summary>

- Backcasts — [Ellwanger and Snudden (2023), The Energy Journal](https://doi.org/10.5547/01956574.44.4.rell).
- RAC vintages — [Benyo, Ellwanger and Snudden (2026), Economic Inquiry](https://doi.org/10.1111/ecin.70009).
- Imputed 1973 RAC — [Mork (1989), Journal of Political Economy](https://doi.org/10.1086/261625).
- Original replication packages — [Journal of Banking & Finance](https://www.dropbox.com/scl/fi/flxmw6a23ft00dk4g6yfi/Forecasts_M_Revisited.zip?rlkey=cebwndtl5kdcjljqdsmqw6tuf&dl=0) and [The Energy Journal](https://www.dropbox.com/scl/fi/q5zfryq4ftamh7n8rwhpf/ReplicationCode.zip?rlkey=ids5orur80dtnfmfwo0orcoc1&dl=0).

</details>

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

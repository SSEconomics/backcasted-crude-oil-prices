# Monthly crude oil prices since 1973

**[Download CSV](https://raw.githubusercontent.com/SSEconomics/backcasted-crude-oil-prices/main/MasterFile_CDataM.csv)** · [RAC calculator](https://sseconomics.github.io/backcasted-crude-oil-prices/) · [Methods](METHODS.md) · [PDF](Price%20Data%20Documentation.pdf) · [Cite](#citation)

Monthly averages and end-of-month prices for West Texas Intermediate (WTI), Brent and the U.S. refiner acquisition cost of imported crude oil (RAC). Prices are in nominal U.S. dollars per barrel. Updated monthly.

| Series | Monthly average | End of month |
| --- | --- | --- |
| WTI spot | `wti` | `wti_lastday` |
| Brent spot | `brent` | `brent_lastday` |
| Imported RAC, ex post | `rac` | `rac_lastday_expost` |
| Imported RAC, vintage-based | `rac_average_rt` | `rac_lastday_rt` |

**Spot prices.** Observed WTI starts in January 1986 and Brent in June 1987. Earlier values are backcast. We use published EIA monthly averages and preserve archived month-end quotes. See the [EIA daily spot audit](https://github.com/SSEconomics/eia-daily-oil-spot-audit).

**RAC estimates.** Both month-end series are proxies. The `_rt` columns use recorded RAC vintages from January 1990 and the latest WTI history. August 1983 through December 1989 is reconstructed. The ex-post proxy uses subsequently released RAC.

## No-change forecasts

[Stata](examples/no_change.do) · [R](examples/no_change.R) · [Python](examples/no_change.py)

Each script loads the CSV and carries forward the monthly average and month-end price. Run the command for your software from the repository root. Change 1 to any horizon up to 36 months. The examples start in January 1990.

```text
do examples/no_change.do 1
Rscript examples/no_change.R 1
python examples/no_change.py 1
```

The [RAC calculator](https://sseconomics.github.io/backcasted-crude-oil-prices/) exports monthly results, horizon summaries and figures. See [rw-cheatsheet](https://github.com/SSEconomics/rw-cheatsheet) for forecast methods.

[Rebuild the data](code/README.md) · [Full RAC vintages](https://github.com/SSEconomics/real-time-crude-oil-market-data) · [Download calculator for offline use](https://github.com/SSEconomics/backcasted-crude-oil-prices/raw/refs/heads/main/docs/index.html)

## Citation

Ellwanger, R. and S. Snudden (2023). [Forecasts of the Real Price of Oil Revisited: Do They Beat the Random Walk?](https://doi.org/10.1016/j.jbankfin.2023.106962) *Journal of Banking & Finance*, 154, 106962. Report the series, sample and release tag or commit.

<details>
<summary>Additional sources and replication files</summary>

- Backcasts — [Ellwanger and Snudden (2023), The Energy Journal](https://doi.org/10.5547/01956574.44.4.rell).
- RAC vintages — [Benyo, Ellwanger and Snudden (2026), Economic Inquiry](https://doi.org/10.1111/ecin.70009).
- Imputed 1973 RAC — [Mork (1989), Journal of Political Economy](https://doi.org/10.1086/261625).
- Original replication packages — [Journal of Banking & Finance](https://www.dropbox.com/scl/fi/flxmw6a23ft00dk4g6yfi/Forecasts_M_Revisited.zip?rlkey=cebwndtl5kdcjljqdsmqw6tuf&dl=0) and [The Energy Journal](https://www.dropbox.com/scl/fi/q5zfryq4ftamh7n8rwhpf/ReplicationCode.zip?rlkey=ids5orur80dtnfmfwo0orcoc1&dl=0).

</details>

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

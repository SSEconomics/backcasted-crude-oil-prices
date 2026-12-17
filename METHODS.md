# Monthly crude oil prices

Prices are nominal U.S. dollars per barrel. Each row represents one calendar month from January 1973. A period (`.`) marks a missing value.

## WTI and Brent

`wti` and `brent` are the published EIA monthly averages. `wti_lastday` and `brent_lastday` use the last available spot quote in each market. The trading dates can differ.

Full months of observed spot prices start in January 1986 for WTI and June 1987 for Brent. We preserve archived closes because current EIA daily files omit historical quotes. See the [daily spot audit](https://github.com/SSEconomics/eia-daily-oil-spot-audit).

## Historical backcasts

We link the average and last price separately. For each earlier month, multiply the spot price in the link month by the ratio of the indicator in the earlier month to its value in the link month.

- **WTI, April 1983 to December 1985.** Use the front-month WTI futures average or final quote and link in January 1986.
- **WTI, January 1973 to March 1983.** Use monthly imported RAC and link in April 1983. The two WTI series therefore move in fixed proportions over this period.
- **Brent, January 1973 to May 1987.** Use the corresponding WTI series and link in June 1987.

## Imported crude oil

`rac` is the U.S. refiner acquisition cost of imported crude oil from the EIA Monthly Energy Review, Table 9.1. The 1973 observations follow Mork (1989). Both month-end RAC series are estimates.

- **Ex post.** `rac_lastday_expost` multiplies the month's RAC by the ratio of the final WTI price to the monthly WTI average. It requires the subsequent release of that month's RAC.
- **RAC vintages.** Divide the last available RAC in each vintage by average WTI for that same observation month. Multiply this ratio by the current month's average WTI for `rac_average_rt` or final WTI price for `rac_lastday_rt`.

Recorded [RAC vintages](https://github.com/SSEconomics/real-time-crude-oil-market-data) begin in January 1990. August 1983 through December 1989 uses the January 1990 history and a four-month reporting lag. Both estimates use the latest WTI history. Only RAC varies by vintage.

## Dates and CPI

`Date` is the month identifier (e.g. `1973M1`). `month` runs from 1 to 12. `cpi_us` is the seasonally adjusted U.S. consumer price index in index points from the Philadelphia Fed's PCPI database.

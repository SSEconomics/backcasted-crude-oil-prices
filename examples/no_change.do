* do examples/no_change.do 1 [CSV path or URL]
* Use a quoted path if it contains spaces. The original data are restored.
version 16
args h source
if "`h'" == "" local h 1
confirm integer number `h'
if !inrange(`h', 1, 36) exit 198
if `"`source'"' == "" {
    local source "MasterFile_CDataM.csv"
    capture confirm file "`source'"
    if _rc local source "https://raw.githubusercontent.com/SSEconomics/backcasted-crude-oil-prices/main/MasterFile_CDataM.csv"
}

preserve
import delimited using "`source'", clear varnames(1) case(lower) asdouble numericcols(2/11)
confirm numeric variable rac_average_rt rac_lastday_rt
assert inrange(month, 1, 12)
generate int origin = ym(real(substr(date, 1, 4)), month)
assert !missing(origin)
isid origin, sort
assert origin == origin[_n-1] + 1 if _n > 1
keep if origin >= ym(1990, 1)
generate int target = origin + `h'
format origin target %tm
tsset origin, monthly

* Prices recorded on row t are forecasts for t+h. Only actuals use leads.
foreach series in wti brent rac {
    generate double actual_`series' = F`h'.`series'
}
display "Target   Monthly forecast   Month-end forecast   N   Monthly MSFE   Month-end MSFE"
foreach pair in wti brent rac_expost rac_rt {
    if inlist("`pair'", "wti", "brent") {
        local series `pair'
        local avg `pair'
        local eom `pair'_lastday
    }
    if "`pair'" == "rac_expost" {
        local series rac
        local avg rac
        local eom rac_lastday_expost
    }
    if "`pair'" == "rac_rt" {
        local series rac
        local avg rac_average_rt
        local eom rac_lastday_rt
    }
    quietly {
        generate byte use_pair = !missing(actual_`series', `avg', `eom')
        generate double se_avg = (actual_`series' - `avg')^2 if use_pair
        generate double se_eom = (actual_`series' - `eom')^2 if use_pair
        summarize se_avg, meanonly
        local m1 = r(mean)
        summarize se_eom, meanonly
        local m2 = r(mean)
        local n = r(N)
        drop se_avg se_eom use_pair
    }
    display "`series'" _col(10) "`avg'" _col(29) "`eom'" _col(50) `n' _col(54) %11.6f `m1' _col(69) %11.6f `m2'
}
keep origin target actual_* wti wti_lastday brent brent_lastday rac rac_lastday_expost rac_average_rt rac_lastday_rt
order origin target actual_wti actual_brent actual_rac
list in l, noobs
* Optional export before restoring the original data
* export delimited using "no_change_Stata.csv", datafmt
restore

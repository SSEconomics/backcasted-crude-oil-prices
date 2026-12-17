# Reproduce the data

From the repository root, run these checks with Python 3.10 or later. They work offline with the standard library.

```sh
python code/rebuild.py
python code/forecast.py
```

The first command compares every CSV cell with a reconstruction from [monthly inputs](inputs/monthly.csv), [front-month WTI futures](inputs/front.csv) and [RAC reference months](inputs/rac_inputs.csv). The second checks that the calculator matches the CSV and template. To export individual forecasts, choose `rac`, `wti` or `brent` and a horizon from 1 to 36 months.

```sh
python code/forecast.py --series wti --horizon 1 --csv wti_h1.csv
```

RAC starts with the January 1990 vintage. The spot samples start in January 1986 for WTI and June 1987 for Brent. Add `--backcasts` for either spot series to start in January 1973.

To write a separate reconstruction, run `python code/rebuild.py --output rebuilt.csv`.

## Refresh from workbooks

Install pandas, openpyxl and xlrd. Supply local workbook paths. Use the last complete observation month for `--through` and a new output folder. Repeat `--archive` to include additional preserved daily files.

```sh
python -m pip install "pandas>=2.2,<3" openpyxl xlrd
python code/prepare.py --through 2026-11 --out new_inputs \
  --monthly M_2026-12-02.xls --daily D_2026-12-02.xls \
  --archive D_2026-09-02.xls --futures PET_PRI_FUT_S1_D_2026_05.xls \
  --mer "Table 09.01.xlsx" --pcpi pcpiMvMd.xlsx --rac MASTERFILE_RealTime_Data.xlsx
python code/rebuild.py --inputs new_inputs --output candidate.csv
```

Check changes against the preceding release, especially the final spot dates and RAC reference months. Update the three extracts and master CSV together. Historical precision and splice conventions are in [rebuild.py](rebuild.py).

## Monthly releases

The version identifies the publication cycle. For example, v2027.01 includes December 2026 spot prices. The final dates for CPI and reported RAC can differ. The release notes list coverage and changes to previously reported values. For replication, download the source archive from [Releases](https://github.com/SSEconomics/backcasted-crude-oil-prices/releases) and use its CSV, code and offline calculator together.

### Prepare an update

Start from a clean copy of main. Use the previous release's inputs and the new workbooks. The following example advances the December 2026 release by one month. Supply the actual paths and use a temporary folder outside the repository.

```sh
python code/prepare.py --extend code/inputs --through 2026-12 --out ../new_inputs \
  --monthly M.xls --daily D.xls --archive D_earlier_snapshot.xls \
  --mer "Table 09.01.xlsx" --pcpi pcpiMvMd.xlsx --rac MASTERFILE_RealTime_Data.xlsx
python code/rebuild.py --inputs ../new_inputs --output ../candidate.csv
```

The monthly update preserves existing spot prices and uses published EIA monthly averages. It waits for a quote in each market in the following month. Repeat the optional `--archive` for other daily snapshots. Check the final trading dates and investigate daily mean discrepancies against the archived observations before proceeding. Verify the new RAC reference month against the vintage and review CPI and RAC revisions.

Replace the input extracts with the checked files and the master CSV with the candidate. Keep the previous release available as a Git tag. Without local tags, pass `--previous-dir PATH` to both commands below, pointing to a separate copy of the previous tagged repository.

```sh
python code/release.py --prepare 2027.01 --note "Added December 2026 spot prices and updated CPI and RAC."
python code/release.py
```

Preparation updates the citation version, regenerates the calculator and records file hashes in `code/release.json`. Review the changes and commit them together on main. Only a change to this manifest triggers automatic publication. Keep private workbooks out of the repository.

### Publish and verify

[Monthly oil release](../.github/workflows/monthly-release.yml) checks the reconstruction, calculator, coverage and revisions before creating a draft. It verifies the CSV and PDF against their SHA-256 digests before publishing. The workflow checks the immutable tag and assets after publication. A retry can resume a matching draft or verify a completed release. If a run fails, inspect the log before retrying it. A manual run is available in GitHub Actions on main.

Use the next correction number for an error in the current release (for example, `2026.12.1`) and explain the reason in `--note`. Never move a published tag. The next monthly release proceeds from the latest correction.

## Refresh the PDF

The [methods](../README.md#methods) are in the main README. Edit the [calculator template](forecast_template.html) before regenerating the HTML. Edit [guide.py](guide.py) to update the PDF. Install python-docx and LibreOffice with `soffice` on the system path. The optional `--word` argument saves an editable copy.

```sh
python -m pip install python-docx
python code/guide.py --word "Price Data Documentation.docx"
```

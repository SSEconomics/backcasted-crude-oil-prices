# Reproduce the data

From the repository root, run these checks with Python 3.10 or later. They work offline with the standard library.

```sh
python code/rebuild.py
python code/forecast.py
```

The first command compares every CSV cell with a reconstruction from [monthly inputs](inputs/monthly.csv), [front-month WTI futures](inputs/front.csv) and [RAC reference months](inputs/rac_inputs.csv). The second checks the calculator against the CSV.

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

## Refresh the calculator and PDF

Set the release month in [forecast.py](forecast.py) and [CITATION.cff](../CITATION.cff). Run `python code/forecast.py --write` to generate [docs/index.html](../docs/index.html). Then repeat the checks above.

Edit [METHODS.md](../METHODS.md) for changes to the series guide. Install ReportLab and run `python code/guide.py` to regenerate the one-page PDF.

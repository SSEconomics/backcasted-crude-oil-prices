"""Build the public PDF and, optionally, a matching editable Word document."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'Price Data Documentation.pdf'
REPO = 'https://github.com/SSEconomics/backcasted-crude-oil-prices'
DATA = 'https://raw.githubusercontent.com/SSEconomics/backcasted-crude-oil-prices/main/MasterFile_CDataM.csv'
VINTAGES = 'https://github.com/SSEconomics/real-time-crude-oil-market-data'
AUDIT = 'https://github.com/SSEconomics/eia-daily-oil-spot-audit'
EIA = 'https://www.eia.gov/dnav/pet/pet_pri_spt_s1_'
MER = 'https://www.eia.gov/totalenergy/data/monthly/'
PCPI = 'https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/pcpi'
CENTER = WD_ALIGN_PARAGRAPH.CENTER


def section(doc, landscape=False, first=False):
    s = doc.sections[0] if first else doc.add_section(WD_SECTION.NEW_PAGE)
    s.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    s.page_width, s.page_height = (Inches(11), Inches(8.5)) if landscape else (Inches(8.5), Inches(11))
    s.left_margin = s.right_margin = Inches(.85 if landscape else 1)
    s.top_margin = s.bottom_margin = Inches(.8 if landscape else 1)


def para(parent, after=7, before=0, spacing=1.12, indent=0, center=False):
    p = parent.add_paragraph()
    f = p.paragraph_format
    f.space_after, f.space_before = Pt(after), Pt(before)
    f.line_spacing = spacing
    f.left_indent = Inches(indent)
    if center:
        p.alignment = CENTER
    return p


def link(p, label, url, size=None, blue=True):
    h = OxmlElement('w:hyperlink')
    h.set(qn('r:id'), p.part.relate_to(url, RT.HYPERLINK, is_external=True))
    r = p.add_run(label)
    if size:
        r.font.size = Pt(size)
    if blue:
        r.font.color.rgb = RGBColor.from_string('0000CA')
        r.underline = True
    h.append(r._r)
    p._p.append(h)


def heading(doc, title, titlepage=False, under=False):
    p = para(doc, 6, 0 if titlepage else 3, center=titlepage)
    r = p.add_run(title)
    r.bold = True
    r.underline = under or titlepage
    if titlepage:
        r.font.size = Pt(14)
    p.paragraph_format.keep_with_next = True


def item(doc, name):
    p = para(doc, 3, indent=.5)
    p.paragraph_format.first_line_indent = Inches(-.25)
    p.paragraph_format.tab_stops.add_tab_stop(Inches(.5))
    p.paragraph_format.keep_with_next = True
    p.add_run('•\t')
    p.add_run(name).italic = True
    return para(doc, 8, indent=.5)


def overview(doc):
    heading(doc, 'Crude Oil Price Data Documentation', True)
    heading(doc, 'Overview')
    p = para(doc)
    p.add_run('The ')
    link(p, 'monthly data file', DATA)
    p.add_run(' (MasterFile_CDataM.csv, formerly MasterFile_CDataM.xlsx) begins in January 1973. '
              'Oil prices are in nominal U.S. dollars per barrel. The cutoff for each real-time vintage is '
              '11:59 p.m. Eastern time on the last day of the month. We update the file monthly once the spot prices are available.')
    p = para(doc)
    p.add_run('The price series come from Ellwanger and Snudden (2023a) and the historical backcasts from '
              'Ellwanger and Snudden (2023b). Please cite the sources for the series you use. The ')
    link(p, 'real-time global crude oil market data', VINTAGES)
    p.add_run(' include the full history of refiner acquisition cost (RAC) vintages.')
    heading(doc, 'Spot Prices of Crude Oil and Petroleum Products Spreadsheet Documentation')
    p = item(doc, 'Monthly average and end-of-month spot prices of WTI and Brent')
    p.add_run('The U.S. Energy Information Administration (EIA) publishes ')
    link(p, 'monthly averages', EIA+'m.htm')
    p.add_run(' of daily closing spot prices for West Texas Intermediate (WTI) and Brent. Each trading day has equal weight. '
              'The end-of-month price is the ')
    link(p, 'closing quote', EIA+'d.htm')
    p.add_run(' on the last trading day in each market. The two markets can close on different dates. '
              'We retain archived quotes because some historical trading days are missing from current EIA daily files. See the ')
    link(p, 'daily spot price audit', AUDIT)
    p.add_run('. For November 2026, we retain the extra precision of the daily means after verifying that both match the published averages to the cent.')
    p = para(doc, indent=.5)
    p.add_run('Full months begin in January 1986 for WTI and June 1987 for Brent. '
              'Brent quotes cover only part of May 1987. We extend each price series back to January 1973 using separate links for averages and closing prices (Table 1).')
    p = para(doc, indent=.5)
    p.add_run('For WTI from April 1983 to December 1985, we use the front-month WTI futures contract, '
              'linked in January 1986. For January 1973 through March 1983, we use monthly RAC, linked in April 1983. '
              'For Brent through May 1987, we use the corresponding WTI series, linked in June 1987.')
    p = item(doc, 'Nominal RAC')
    p.add_run('The imported RAC is the weighted average cost per barrel of imported crude oil acquired by U.S. refiners during the month. '
              'The file uses the latest vintage of Table 9.1 in the EIA’s ')
    link(p, 'Monthly Energy Review', MER)
    p.add_run('. Publication typically lags the observation month by two months. '
              'The 1973 imputation follows Mork (1989, p. 741). Page 3 describes the three RAC estimates.')
    p = item(doc, 'U.S. consumer price index (CPI)')
    p.add_run('The file includes the latest seasonally adjusted monthly CPI for All Urban Consumers. '
              'The Council of Economic Advisers publishes the index in ')
    p.add_run('Economic Indicators').italic = True
    p.add_run('. We obtain it from the ')
    link(p, 'Federal Reserve Bank of Philadelphia’s real-time macroeconomic database (PCPI)', PCPI)
    p.add_run('. The typical publication lag is one month.')


def sources(doc):
    section(doc, landscape=True)
    table = doc.add_table(rows=0, cols=4)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = (1.65, 1.94, 1.12, 4.59)
    for col, width in zip(table.columns, widths):
        col.width = Inches(width)

    def row(values, pad=3.5, header=False):
        cells = table.add_row().cells
        for c, w, value in zip(cells, widths, values):
            c.width = Inches(w)
            c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = c.paragraphs[0]
            p.alignment = CENTER
            f = p.paragraph_format
            f.space_before = f.space_after = Pt(pad)
            f.line_spacing = 1
            for piece in value if isinstance(value, list) else [value]:
                if isinstance(piece, tuple):
                    link(p, *piece, size=10.5)
                else:
                    r = p.add_run(piece)
                    r.font.size = Pt(10.5)
                    r.underline = header
        return cells

    caption = row(['Table 1. Crude Oil Prices', '', '', ''], 5, True)
    c = caption[0].merge(caption[-1])
    for extra in c.paragraphs[1:]:
        c._tc.remove(extra._p)
    p = c.paragraphs[0]
    p.runs[0].bold = True
    p.add_run('\n(Filename: MasterFile_CDataM.csv)').italic = True
    row(['Series', 'Unit of Measurement', 'Start Date¹', 'Data Sources'], 6, True)
    avg = 'Dollars per barrel\n(monthly average)'
    eom = 'Dollars per barrel\n(last trading day)'
    for sym, name, start in [('wti', 'WTI', '1986-01'), ('brent', 'Brent', '1987-06')]:
        row([sym, avg, start, [('EIA, Petroleum & Other Liquids', EIA+'m.htm'),
                               '. Monthly average of '+name+' spot prices.']])
    for sym, name, start in [('wti', 'WTI', '1986-01'), ('brent', 'Brent', '1987-06')]:
        row([sym+'_lastday', eom, start, [('EIA, Petroleum & Other Liquids', EIA+'d.htm'),
                                          '. Last archived '+name+' spot quote of the month.']])
    a = row(['rac', avg, '1973-01', 'Imputed following Mork (1989, p. 741).'], 3)
    b = row(['', '', '1974-01', ['EIA, ', ('Monthly Energy Review', MER),
                                 ', Table 9.1, Crude Oil Price Summary. Imported crude oil.']], 3)
    for i in (0, 1):
        a[i].merge(b[i])
    row(['rac_lastday_expost', 'Dollars per barrel\n(month-end estimate)', '1973-01',
         'Latest monthly RAC, adjusted by the ratio of the final WTI price to the monthly WTI average.'])
    row(['rac_average_rt', 'Dollars per barrel\n(monthly estimate)', '1983-08²',
         ['Last available RAC in each ', ('vintage', VINTAGES),
          ', updated using the change in monthly average WTI.']])
    row(['rac_lastday_rt', 'Dollars per barrel\n(month-end estimate)', '1983-08²',
         'Same RAC vintage and reference month as rac_average_rt, updated to the final WTI price.'])
    row(['cpi_us', 'U.S. CPI, index points\n(seasonally adjusted)', '1973-01',
         ['Latest release from the ', ('Federal Reserve Bank of Philadelphia', PCPI),
          ', Real-Time Data Set for Macroeconomists (PCPI).']])
    row(['Date and month', 'Calendar month', '1973-01',
         'Date identifies the year and month (1973M1). The month column runs from 1 to 12. A period (.) marks a missing value.'])
    for note in [
            '¹ For spot prices, the date is the first full observed month. The CSV includes backcasts from January 1973.',
            '² Recorded RAC vintages begin in January 1990. The earlier estimates use the reconstruction described on page 3.']:
        para(doc, 0, 4, 1).add_run(note).font.size = Pt(10.5)
    p = para(doc, 0, 6, 1.04)
    p.add_run('Backcasts. ').bold = True
    p.add_run('Multiply the price in the link month by the ratio of the earlier indicator to its link-month value. '
              'Match averages to averages and closes to closes. Before April 1983 both WTI series use monthly RAC, so their ratio is constant. ')
    link(p, 'The replication code', REPO+'/blob/main/code/rebuild.py')
    p.add_run(' preserves the original precision. The 1973 WTI splice uses RAC rounded to cents. '
              'The Brent backcast retains the earlier WTI averages of $15.45 in February 1986 and $11.58 in July 1986.')
    for r in p.runs:
        r.font.size = Pt(10.5)


def formula(doc, field, parts):
    p = para(doc, after=5, center=True)
    p.add_run(field+' = ')
    for name, sub in parts:
        p.add_run(name).italic = True
        if sub:
            r = p.add_run(sub)
            r.font.subscript = True
            r.italic = True


def estimates(doc):
    section(doc)
    heading(doc, 'Estimates of the Refiner Acquisition Cost of Imported Crude Oil', under=True)
    p = para(doc)
    p.add_run('The EIA reports a monthly average acquisition cost. We estimate a month-end cost by assuming that '
              'RAC changes in proportion to WTI. Let ')
    p.add_run('A').italic = True
    p.add_run(' denote the average WTI price and ')
    p.add_run('C').italic = True
    p.add_run(' the final WTI price. Subscripts identify months. All three estimates are in dollars per barrel.')
    heading(doc, 'Ex-post month-end estimate')
    p = para(doc)
    p.add_run('For month t, multiply the latest published RAC for that month by the ratio of the final WTI price '
              'to the monthly WTI average. This estimate requires the subsequent release of RAC for month t.')
    formula(doc, 'rac_lastday_expost', [('RAC', 't'), (' × C', 't'), (' / A', 't')])
    heading(doc, 'Monthly and month-end estimates using RAC vintages')
    p = para(doc)
    p.add_run('In the vintage available at the end of month t, let s be the most recent month with a reported RAC. '
              'Use the value for s as published in that vintage, denoted by ')
    p.add_run('RAC').italic = True
    p.add_run('s,t').font.subscript = True
    p.add_run('. Divide it by the WTI average for the same month s. Multiply this ratio by the WTI average or the final WTI price in month t.')
    formula(doc, 'rac_average_rt', [('RAC', 's,t'), (' × A', 't'), (' / A', 's')])
    formula(doc, 'rac_lastday_rt', [('RAC', 's,t'), (' × C', 't'), (' / A', 's')])
    p = para(doc, before=3)
    p.add_run('From January 1990 onward, the ')
    link(p, 'RAC vintages', VINTAGES)
    p.add_run(' determine the actual reporting lag each month (Benyo, Ellwanger and Snudden, 2026). '
              'Both estimates use the latest verified WTI history. Only RAC varies by vintage. '
              'Published WTI averages can become available after month-end.')
    p = para(doc)
    p.add_run('For August 1983 through December 1989, we use the January 1990 RAC history and its four-month lag. '
              'The first reference month is April 1983, when the WTI backcast first uses futures. '
              'Earlier values are missing to avoid using WTI derived from RAC itself. The ')
    link(p, 'reference file', REPO+'/blob/main/code/inputs/rac_inputs.csv')
    p.add_run(' lists each origin, reference month and RAC value.')
    p = para(doc)
    p.add_run('To compare the two prices using the same RAC vintage, pair rac_average_rt '
              'with rac_lastday_rt. Both use the same reported cost and differ only in the WTI price for month t. '
              'For a comparison using the latest RAC, pair rac with rac_lastday_expost.')
    heading(doc, 'References', under=True)
    refs = [
        ('Benyo, E., R. Ellwanger and S. Snudden (2026). ', 'A Reappraisal of Real-Time Forecasts of the Real Price of Oil.',
         '10.1111/ecin.70009', 'Economic Inquiry', '64(1), 167–176.'),
        ('Ellwanger, R. and S. Snudden (2023a). ', 'Forecasts of the Real Price of Oil Revisited: Do They Beat the Random Walk?',
         '10.1016/j.jbankfin.2023.106962', 'Journal of Banking & Finance', '154, 106962, 1–8.'),
        ('Ellwanger, R. and S. Snudden (2023b). ', 'Futures Prices Are Useful Predictors of the Spot Price of Crude Oil.',
         '10.5547/01956574.44.4.rell', 'The Energy Journal', '44(4), 65–82.'),
        ('Mork, K. A. (1989). ', 'Oil and the Macroeconomy When Prices Go Up and Down: An Extension of Hamilton’s Results.',
         '10.1086/261625', 'Journal of Political Economy', '97(3), 740–744.')]
    for author, title, doi, journal, issue in refs:
        p = para(doc, 6, spacing=1.05, indent=.3)
        p.paragraph_format.first_line_indent = Inches(-.3)
        p.add_run(author)
        link(p, title, 'https://doi.org/'+doi, blue=False)
        p.add_run(' '+journal).italic = True
        p.add_run(', '+issue)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--word', type=Path, help='Also save an editable .docx copy here.')
    args = parser.parse_args()
    doc = Document()
    doc.core_properties.title = 'Crude Oil Price Data Documentation'
    doc.core_properties.author = 'SSEconomics'
    doc.core_properties.comments = ''
    norm = doc.styles['Normal']
    norm.font.name = 'Times New Roman'
    norm.font.size = Pt(12)
    section(doc, first=True)
    overview(doc)
    sources(doc)
    estimates(doc)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        source = tmp / PDF.with_suffix('.docx').name
        doc.save(source)
        if args.word:
            shutil.copyfile(source, args.word)
        subprocess.run(['soffice', '-env:UserInstallation='+(tmp/'profile').as_uri(),
                        '--headless', '--convert-to', 'pdf', '--outdir', str(tmp), str(source)],
                       check=True)
        shutil.copyfile(tmp / PDF.name, PDF)


if __name__ == '__main__':
    main()

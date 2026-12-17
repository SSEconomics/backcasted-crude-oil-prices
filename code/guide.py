"""Generate the one-page PDF from METHODS.md. Requires reportlab."""
import re
from html import escape
from pathlib import Path
from reportlab.platypus import Paragraph
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.styles import ParagraphStyle

root = Path(__file__).resolve().parents[1]
out = root / "Price Data Documentation.pdf"
url = "https://github.com/SSEconomics/backcasted-crude-oil-prices"
teal, ink, grey = "#006769", "#162f43", "#455e70"

def markup(s):
    s = escape(s)
    s = re.sub(r"`([^`]+)`", r'<font name="Courier-Bold" size="9.5">\1</font>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)",r'<a href="\2" color="#006769"><u>\1</u></a>',s)

def build():
    c = Canvas(str(out), pagesize=(612,792))
    c.setTitle("Monthly crude oil prices | Series guide")
    c.setAuthor("SSEconomics")
    c.setFillColor(teal)
    c.rect(42,755,528,3,fill=1,stroke=0)
    c.setFont("Helvetica-Bold",9)
    c.drawString(42,735,"SSECONOMICS     /     DATA GUIDE")
    c.drawRightString(570,735,"WTI     BRENT     RAC")
    y = 722
    for raw in (root/"METHODS.md").read_text(encoding="utf-8").splitlines():
        if not raw: continue
        h1, h2, item = (raw.startswith(start) for start in ("# ","## ","- "))
        y -= 6 if h2 else 0
        size = 24 if h1 else 14 if h2 else 11.0
        style = ParagraphStyle("line",fontName="Helvetica-Bold" if h1 or h2 else "Helvetica",
            fontSize=size,leading=size*1.28,textColor=teal if h2 else ink,
            leftIndent=13 if item else 0,bulletFontSize=9,bulletIndent=2,splitLongWords=False)
        block = Paragraph(markup(raw.lstrip("#- ")),style,bulletText="•" if item else None)
        y -= block.wrap(528,750)[1]
        block.drawOn(c,42,y)
        y -= 7
    if y<65: raise ValueError("Shorten the methods text to fit one page")
    c.setStrokeColor("#cbdedc")
    c.line(42,53,570,53)
    c.setFont("Helvetica",9)
    c.setFillColor(grey)
    c.drawString(42,34,"Series definitions and sources")
    c.setFillColor(teal)
    c.drawRightString(570,34,"SSEconomics / backcasted-crude-oil-prices")
    c.linkURL(url,(376,27,570,49),relative=0)
    c.save()

if __name__=="__main__":
    build()

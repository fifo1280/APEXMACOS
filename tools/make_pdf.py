"""Přehled služeb (oběhů) do PDF – u každé služby tabulka spojů: odjezd, odkud, kam, příjezd.
Použití: python tools/make_pdf.py [gtfs] [výstup.pdf]"""
import os, sys, collections, datetime as dt

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle, PageBreak,
                                CondPageBreak, NextPageTemplate)
from apexsim.gtfs import Gtfs, DAYNAMES, hhmm

FD = os.path.join(HERE, "assets", "fonts")
pdfmetrics.registerFont(TTFont("S", os.path.join(FD, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("SB", os.path.join(FD, "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFontFamily("S", normal="S", bold="SB")

INK, MUTED, LINE = colors.HexColor("#17202a"), colors.HexColor("#66727f"), colors.HexColor("#dde1e6")
ZEBRA, HEAD, ACC = colors.HexColor("#f6f7f9"), colors.HexColor("#2b2d31"), colors.HexColor("#ff9900")
PAGE = landscape(A4)
M = 12 * mm
GAP = 8 * mm
CW = (PAGE[0] - 2 * M - GAP) / 2          # šířka sloupce


def st(name, **kw):
    base = dict(fontName="S", fontSize=9, leading=12, textColor=INK)
    base.update(kw)
    return ParagraphStyle(name, **base)


H1 = st("h1", fontName="SB", fontSize=26, leading=30)
H2 = st("h2", fontName="SB", fontSize=15, leading=19)
BODY = st("b", fontSize=10, leading=14)
SMALL = st("s", fontSize=8, leading=10.5, textColor=MUTED)
CELL = st("c", fontSize=9, leading=11.5)
CELLB = st("cb", fontName="SB", fontSize=9, leading=11.5)
HDR = st("hd", fontName="SB", fontSize=7.5, leading=9, textColor=colors.white)
TR = st("tr", fontSize=8.6, leading=10.4)
TRB = st("trb", fontName="SB", fontSize=9.2, leading=10.4)


def line_key(l):
    return (0, int(l), l) if l.isdigit() else (1, 0, l)


def route_text(duties):
    cnt = collections.Counter()
    for d in duties:
        for tr in d:
            cnt[(tr["stops"][0]["name"], tr["stops"][-1]["name"])] += 1
    pairs = [p for p, _ in cnt.most_common(2)]
    if not pairs:
        return ""
    if len(pairs) == 1 or pairs[0][0] == pairs[0][1]:
        a, b = pairs[0]
        return f"okružní: {a}" if a == b else f"{a} → {b}"
    return f"{pairs[0][0]} → {pairs[0][1]}   ·   {pairs[1][0]} → {pairs[1][1]}"


def card(code, d):
    first, last = d[0]["dep"], d[-1]["end"]
    head = [Paragraph(f'<font color="white" size="15"><b>Služba {code}</b></font>', st("ch", leading=18)),
            "", "", Paragraph(f'<font color="white">{hhmm(first)}–{hhmm(last)}<br/>{len(d)} spojů</font>', st("cr", fontSize=7.5, leading=9, alignment=2))]
    rows = [head, [Paragraph(x, HDR) for x in ("ODJEZD", "ODKUD", "KAM", "PŘÍJEZD")]]
    prev_end = None
    for tr in d:
        a, b = tr["stops"][0]["name"], tr["stops"][-1]["name"]
        rows.append([Paragraph(hhmm(tr["dep"]), TRB), Paragraph(a, TR), Paragraph(b, TR), Paragraph(hhmm(tr["end"]), TRB)])
    cw = [16 * mm, (CW - 40 * mm) / 2, (CW - 40 * mm) / 2, 24 * mm]
    t = Table(rows, colWidths=cw, repeatRows=2)
    sty = [("SPAN", (0, 0), (2, 0)), ("BACKGROUND", (0, 0), (-1, 0), HEAD), ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#66727f")),
           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 2), (-1, -1), .3, LINE), ("BOX", (0, 0), (-1, -1), .6, HEAD),
           ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
           ("TOPPADDING", (0, 0), (-1, 0), 5), ("BOTTOMPADDING", (0, 0), (-1, 0), 5), ("ALIGN", (3, 2), (3, -1), "RIGHT")]
    for r in range(3, len(rows), 2):
        sty.append(("BACKGROUND", (0, r), (-1, r), ZEBRA))
    t.setStyle(TableStyle(sty))
    return t


def build(g, out):
    today = dt.date.today()
    secs = []
    for typ in (1, 2, 3):
        date = g.pick_date(typ, today)
        du = g.duties(date)
        bylines = collections.defaultdict(list)
        for code, d in du.items():
            bylines[d[0]["line"]].append((code, d))
        secs.append((typ, date, du, bylines))

    def foot(c, d):
        c.saveState(); c.setFont("S", 7.5); c.setFillColor(MUTED)
        c.drawString(M, 7 * mm, f"Přehled služeb · {g.agency}")
        c.drawRightString(PAGE[0] - M, 7 * mm, f"strana {d.page}")
        c.restoreState()

    doc = BaseDocTemplate(out, pagesize=PAGE, leftMargin=M, rightMargin=M, topMargin=M, bottomMargin=13 * mm,
                          title="Přehled služeb – APEX simulace", author="APEX simulace")
    H = PAGE[1] - M - 13 * mm
    doc.addPageTemplates([
        PageTemplate("cover", frames=[Frame(M, 13 * mm, PAGE[0] - 2 * M, H, id="c", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=foot),
        PageTemplate("cols", frames=[Frame(M, 13 * mm, CW, H, id="a", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0),
                                     Frame(M + CW + GAP, 13 * mm, CW, H, id="b", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=foot),
    ])
    el = [Paragraph("Přehled služeb", H1), Spacer(1, 4),
          Paragraph(f"{g.agency} · jízdní řád (feed {g.feed.get('feed_version', '?')}) platný {g.first} – {g.last}", BODY), Spacer(1, 10)]
    how = ("<b>Jak to číst:</b> každá služba má vlastní tabulku. Řádek = jeden spoj: <b>kdy odjíždí</b>, <b>odkud</b>, <b>kam jede</b> a <b>kdy dojede</b>. "
           "Spoje jdou shora dolů v pořadí, v jakém je řidič jede.<br/>"
           "<b>Jak službu zadat v APEXu:</b> Menu → Otevření odpočtu (přihlášení), pak Služba/Typ JŘ → číslo služby (např. <b>034</b>), Enter, "
           "typ JŘ (<b>1</b> pracovní den · <b>2</b> sobota · <b>3</b> neděle a svátek), Enter.<br/>"
           "<b>Číslování:</b> <b>001–099 tramvaje</b> (vč. výlukových X2/X3), <b>101–699 městské autobusy</b>, <b>801+ zvláštní linky</b> (500, 600, poptávková). Číslo služby závisí na typu JŘ. GTFS oběhy neobsahuje, služby jsou sestavené řetězením návazných spojů (autobusy mohou střídat nejvýš dvě linky na téže zastávce; služba trvá nejvýš 14 h) – nejsou to originální turnusy DPMLJ.")
    el += [Paragraph(how, BODY), Spacer(1, 12)]
    for typ, date, du, bylines in secs:
        el += [Paragraph(f'<a name="idx{typ}"/>Typ JŘ {typ} – {DAYNAMES[typ]} <font size="9" color="#6b7785">· jízdní řád pro {date:%d. %m. %Y} · {len(du)} služeb</font>', H2), Spacer(1, 4)]
        rows = [[Paragraph(x, HDR) for x in ("LINKA", "TRASA", "SLUŽBY (čísla)")]]
        for ln in sorted(bylines, key=line_key):
            items = sorted(bylines[ln])
            rows.append([Paragraph(f'<a href="#t{typ}l{ln}" color="#0b5cad"><b>{ln}</b></a>', CELLB), Paragraph(route_text([d for _, d in items]), CELL),
                         Paragraph(", ".join(c for c, _ in items), st("cc", fontSize=8, leading=10))])
        t = Table(rows, colWidths=[18 * mm, 105 * mm, PAGE[0] - 2 * M - 123 * mm], repeatRows=1)
        sty = [("BACKGROUND", (0, 0), (-1, 0), HEAD), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 1), (-1, -1), .3, LINE),
               ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
        for r in range(2, len(rows), 2):
            sty.append(("BACKGROUND", (0, r), (-1, r), ZEBRA))
        t.setStyle(TableStyle(sty))
        el += [t, Spacer(1, 14)]
    el.append(NextPageTemplate("cols"))
    for typ, date, du, bylines in secs:
        el.append(PageBreak())
        el.append(Paragraph(f"Typ JŘ {typ} – {DAYNAMES[typ]}", H1))
        el.append(Paragraph(f"jízdní řád pro {date:%d. %m. %Y}", SMALL))
        el.append(Spacer(1, 10))
        for ln in sorted(bylines, key=line_key):
            items = sorted(bylines[ln])
            col = items[0][1][0].get("color") or "444444"
            try:
                bc = colors.HexColor("#" + col.lstrip("#"))
                if sum(bc.rgb()) > 2.3:
                    bc = HEAD
            except Exception:
                bc = HEAD
            nsv = len(items)
            head = Table([[Paragraph(f'<font color="white"><b>{ln}</b></font>', st("bd", fontName="SB", fontSize=22, leading=24, alignment=1)),
                           [Paragraph(f'<a name="t{typ}l{ln}"/><b>Linka {ln}</b> · {nsv} {"služba" if nsv == 1 else "služby" if nsv < 5 else "služeb"}', st("lh", fontName="SB", fontSize=12, leading=15)),
                            Paragraph(route_text([d for _, d in items]), st("lr", fontSize=8.5, leading=11, textColor=MUTED))]]],
                         colWidths=[20 * mm, CW - 20 * mm])
            head.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), bc), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (1, 0), (1, 0), 8),
                                      ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LINEBELOW", (0, 0), (-1, -1), 2, ACC)]))
            el += [CondPageBreak(70 * mm), head, Spacer(1, 6)]
            for code, d in items:
                el += [card(code, d), Spacer(1, 9)]
            el.append(Spacer(1, 6))
    doc.build(el)
    return out


if __name__ == "__main__":
    gp = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "data", "gtfs")
    op = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "prehled_sluzeb.pdf")
    print(build(Gtfs(gp), op))


def build_stext(g, out):
    """PDF s kódy služebních textů: zvláštní texty (čertovská jízda, autoškola…) a kódy všech zastávek."""
    from apexsim.stext import SPECIAL, stop_codes
    codes = stop_codes(g)
    doc = BaseDocTemplate(out, pagesize=PAGE, leftMargin=M, rightMargin=M, topMargin=M, bottomMargin=13 * mm,
                          title="Služební texty – kódy", author="APEX simulace")
    H = PAGE[1] - M - 13 * mm

    def foot(c, d):
        c.saveState(); c.setFont("S", 7.5); c.setFillColor(MUTED)
        c.drawString(M, 7 * mm, f"Služební texty – kódy · {g.agency}")
        c.drawRightString(PAGE[0] - M, 7 * mm, f"strana {d.page}")
        c.restoreState()
    doc.addPageTemplates([
        PageTemplate("cover", frames=[Frame(M, 13 * mm, PAGE[0] - 2 * M, H, id="c", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=foot),
        PageTemplate("cols", frames=[Frame(M, 13 * mm, CW, H, id="a", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0),
                                     Frame(M + CW + GAP, 13 * mm, CW, H, id="b", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=foot),
    ])
    el = [Paragraph("Služební texty – kódy", H1), Spacer(1, 4),
          Paragraph(f"{g.agency} · jízdní řád (feed {g.feed.get('feed_version', '?')})", BODY), Spacer(1, 10)]
    how = ("<b>Jak zadat služební text v APEXu:</b> Menu → <b>2. strana</b> → <b>Služební text</b>. "
           "Zadejte <b>linku</b> (nepovinné, např. <b>99</b>) a <b>kód cíle / textu</b> (nepovinné, např. <b>106</b> nebo <b>902</b>), "
           "mezi poli přepíná <b>Ent</b>. Pod kódem se hned ukáže název. Potvrzení druhým <b>Ent</b>.<br/>"
           "Na panelu se objeví linka a název cíle (např. <b>99 · KUNRATICE MŠENSKÁ</b>), na APEXu se název ukáže v poli Cílová zastávka. "
           "Obě pole jde vyplnit zvlášť – stačí jen linka, nebo jen kód. <b>Obě prázdná + Ent</b> = text zrušit. "
           "Text se zruší také zadáním služby nebo odhlášením.")
    el += [Paragraph(how, BODY), Spacer(1, 12), Paragraph("Zvláštní texty (kódy 901 a výš)", H2), Spacer(1, 4)]
    rows = [[Paragraph(x, HDR) for x in ("KÓD", "TEXT NA PANELU")]]
    for c, t in sorted(SPECIAL.items()):
        rows.append([Paragraph(f"<b>{c}</b>", CELLB), Paragraph(t.upper(), CELL)])
    t = Table(rows, colWidths=[24 * mm, 110 * mm], hAlign="LEFT", repeatRows=1)
    sty = [("BACKGROUND", (0, 0), (-1, 0), HEAD), ("LINEBELOW", (0, 1), (-1, -1), .3, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
    for r in range(2, len(rows), 2):
        sty.append(("BACKGROUND", (0, r), (-1, r), ZEBRA))
    t.setStyle(TableStyle(sty))
    el += [t, Spacer(1, 10), Paragraph("Kódy zastávek jsou na dalších stranách (řazeno podle názvu). Kód zastávky = sloupec stop_code z GTFS.", SMALL),
           NextPageTemplate("cols"), PageBreak(), Paragraph("Kódy zastávek", H2), Spacer(1, 4)]
    rows = [[Paragraph(x, HDR) for x in ("KÓD", "ZASTÁVKA")]]
    for c, n in sorted(codes.items(), key=lambda kv: (kv[1].lower(), int(kv[0]) if kv[0].isdigit() else 0)):
        rows.append([Paragraph(f"<b>{c}</b>", CELLB), Paragraph(n, CELL)])
    t = Table(rows, colWidths=[18 * mm, CW - 18 * mm], repeatRows=1)
    sty = [("BACKGROUND", (0, 0), (-1, 0), HEAD), ("LINEBELOW", (0, 1), (-1, -1), .3, LINE), ("TOPPADDING", (0, 0), (-1, -1), 1.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6)]
    for r in range(2, len(rows), 2):
        sty.append(("BACKGROUND", (0, r), (-1, r), ZEBRA))
    t.setStyle(TableStyle(sty))
    el.append(t)
    doc.build(el)
    return out

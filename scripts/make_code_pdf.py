"""Build submission/AEROTHERM_source_code.pdf: every source file of the project, syntax-highlighted, with line numbers.
Vendored third-party code (static/vendor/three.module.min.js) and generated results are excluded.
    python scripts/make_code_pdf.py
"""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from pygments import lex
from pygments.lexers import get_lexer_for_filename
from pygments.token import Comment, Keyword, Name, Number, Operator, String, Token
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, XPreformatted

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submission" / "AEROTHERM_source_code.pdf"
GROUPS = [
    ("Entry point", ["app.py"]),
    ("Engine: thermodynamic and flight models (no UI code)", ["engine/*.py"]),
    ("Game layer: catalog, missions, scoring, state", ["game/*.py"]),
    ("Visualisation: plots, worked solutions, theme", ["viz/*.py", "viz/*.css"]),
    ("Browser components (Python wrappers and JavaScript)", ["components/*.py", "components/*/*.js"]),
    ("Streamlit screens", ["screens/*.py"]),
    ("Investigations and mission verification", ["investigations/*.py"]),
    ("Build scripts", ["scripts/*.py"]),
    ("Tests", ["tests/*.py"]),
]
WRAP = 118
# Menlo (macOS) covers the Greek, subscript and math symbols used in the sources; the few glyphs it lacks are
# replaced for printing only (the source files are not changed).
SUBST = {"①": "(1)", "②": "(2)", "③": "(3)", "✅": "[ok]", "❌": "[x]", "\ufe0f": "", "🎓": "[learn]",
         "📼": "[rec]", "🛠": "[tools]", "🧪": "[lab]", "🔒": "[locked]", "＝": "="}
from reportlab.pdfbase import pdfmetrics  # noqa: E402
from reportlab.pdfbase.ttfonts import TTFont  # noqa: E402
try:
    pdfmetrics.registerFont(TTFont("Menlo", "/System/Library/Fonts/Menlo.ttc", subfontIndex=0))
    MONO = "Menlo"
except Exception:  # not on macOS: fall back to Courier (non-Latin-1 symbols may not render)
    MONO = "Courier"
COLORS = [(Comment, "#6a737d"), (String, "#0a7d32"), (Number, "#b35900"), (Keyword, "#8a2be2"),
          (Name.Function, "#005cc5"), (Name.Class, "#005cc5"), (Name.Builtin, "#1b6b8a"), (Operator.Word, "#8a2be2")]


def color(tt):
    while tt is not Token:
        for base, c in COLORS:
            if tt in base:
                return c
        tt = tt.parent
    return None


def highlighted_lines(path: Path):
    """Return [(lineno or None, markup)]; long lines wrap at WRAP characters, continuation rows have no number."""
    src = path.read_text(encoding="utf-8")
    for a, b in SUBST.items():
        src = src.replace(a, b)
    lexer = get_lexer_for_filename(path.name, stripnl=False)
    out, line, col, n, cont = [], [], 0, 1, False

    def flush():
        nonlocal line, col, cont
        out.append((None if cont else n, "".join(line)))
        line, col = [], 0

    for tt, val in lex(src, lexer):
        c = color(tt)
        for i, part in enumerate(val.split("\n")):
            if i > 0:
                flush(); n += 1; cont = False
            while part:
                chunk, part = part[:WRAP - col], part[WRAP - col:]
                txt = escape(chunk)
                line.append(f'<font color="{c}">{txt}</font>' if c else txt)
                col += len(chunk)
                if part:
                    flush(); cont = True
                    line.append('<font color="#999999">&#8618; </font>'); col = 2
    if line:
        flush()
    while out and out[-1][1] == "":
        out.pop()
    return out


def main():
    files = []
    for title, pats in GROUPS:
        fs = sorted({p for pat in pats for p in ROOT.glob(pat) if p.is_file()})
        files.append((title, fs))
    styles = getSampleStyleSheet()
    code = ParagraphStyle("code", fontName=MONO, fontSize=6.3, leading=7.8)
    h1, h2, body = styles["Title"], styles["Heading2"], styles["BodyText"]
    story = [Paragraph("AEROTHERM: Source Code", h1),
             Paragraph("AME 310 Advanced Interactive Project, Category 6 · Melania Mirijanian · December 2026", body),
             Spacer(1, 10),
             Paragraph("Run: <font face='%s'>streamlit run app.py</font>. Tests: "
                       "<font face='%s'>PYTHONPATH=. pytest -q</font>. The vendored Three.js library "
                       "(static/vendor, MIT licence) is third-party and not reproduced here." % (MONO, MONO), body),
             Spacer(1, 10)]
    rows = [["File", "Lines"]]
    total = 0
    for title, fs in files:
        rows.append([title, ""])
        for p in fs:
            k = len(p.read_text(encoding="utf-8").splitlines()); total += k
            rows.append(["    " + str(p.relative_to(ROOT)), str(k)])
    rows.append(["Total", str(total)])
    t = Table(rows, colWidths=[5.6 * inch, 0.8 * inch])
    ts = [("FONT", (0, 0), (-1, -1), "Helvetica", 8), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8),
          ("LINEBELOW", (0, 0), (-1, 0), 0.5, HexColor("#333333")), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1)]
    for i, r in enumerate(rows):
        if r[1] == "" or r[0] == "Total":
            ts.append(("FONT", (0, i), (-1, i), "Helvetica-Bold", 8))
    t.setStyle(TableStyle(ts))
    story += [t]
    for title, fs in files:
        for p in fs:
            story += [PageBreak(), Paragraph(escape(str(p.relative_to(ROOT))), h2),
                      Paragraph(f"<i>{escape(title)}</i>", body), Spacer(1, 4)]
            block = []
            for no, mk in highlighted_lines(p):
                num = f"{no:>4} " if no is not None else "     "
                block.append(f'<font color="#999999">{num}</font>{mk}')
                if len(block) == 80:
                    story.append(XPreformatted("\n".join(block), code)); block = []
            if block:
                story.append(XPreformatted("\n".join(block), code))

    def footer(c, d):
        c.saveState(); c.setFont("Helvetica", 7); c.setFillColor(HexColor("#666666"))
        c.drawRightString(letter[0] - 0.6 * inch, 0.45 * inch, f"AEROTHERM source code · page {d.page}")
        c.restoreState()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                      topMargin=0.6 * inch, bottomMargin=0.7 * inch, title="AEROTHERM source code",
                      author="Melania Mirijanian").build(story, onFirstPage=footer, onLaterPages=footer)
    print("saved", OUT, total, "lines")


if __name__ == "__main__":
    main()

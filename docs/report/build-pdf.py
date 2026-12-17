"""Build docs/report/Team-Model-Locker-Report.pdf from report.md: Markdown -> styled HTML -> PDF (headless Edge) -> page numbers.

Usage (Windows, with Microsoft Edge):  python docs/report/build-pdf.py   (needs: markdown, pypdf, reportlab)
"""
import pathlib
import posixpath
import re
import subprocess
import sys

import markdown

REPO = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parents[2]).resolve()
OUT_PDF = REPO / "docs" / "report" / "Team-Model-Locker-Report.pdf"
WORK = REPO / ".e2e" / "report-build"   # scratch output, ignored by Git
WORK.mkdir(parents=True, exist_ok=True)
GH = "https://github.com/YasseenAbdelghany/team-model-locker-Cloud"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

src = (REPO / "docs/report/report.md").read_text(encoding="utf-8")
src = re.sub(r"<!--.*?-->", "", src, flags=re.S)
sections = [s.strip() for s in re.split(r"\n---\n", src) if s.strip()]

md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "attr_list"])


def fix_links(html: str) -> str:
    def repl(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r"^(https?:|mailto:|#)", url):
            return m.group(0)
        path, _, frag = url.partition("#")
        resolved = posixpath.normpath(posixpath.join("docs/report", path))
        if attr == "src":
            return f'src="{(REPO / resolved).as_uri()}"'
        kind = "tree" if path.endswith("/") or "." not in posixpath.basename(resolved) else "blob"
        return f'href="{GH}/{kind}/main/{resolved}' + (f"#{frag}" if frag else "") + '"'
    return re.sub(r'(href|src)="([^"]+)"', repl, html)


parts = []
for i, sec in enumerate(sections):
    md.reset()
    html = fix_links(md.convert(sec))
    cls = "cover" if i == 0 else "section"
    parts.append(f'<section class="{cls}">{html}</section>')

CSS = """
@page { size: A4; margin: 18mm 16mm 20mm 16mm; }
* { box-sizing: border-box; }
body { font-family: 'Segoe UI', Calibri, Arial, sans-serif; font-size: 10pt; line-height: 1.45; color: #1f2328; }
section.section { page-break-before: always; }
section.cover { display: flex; flex-direction: column; justify-content: center; min-height: 245mm; text-align: center; }
section.cover h1 { font-size: 30pt; margin: 0 0 6mm; color: #0b3d91; letter-spacing: .5px; }
section.cover p { font-size: 12pt; margin: 2mm 0; }
section.cover table { margin: 10mm auto 6mm; font-size: 10.5pt; text-align: left; }
h1 { font-size: 17pt; color: #0b3d91; border-bottom: 2px solid #0b3d91; padding-bottom: 2mm; margin: 0 0 4mm; }
h2 { font-size: 12.5pt; color: #0b3d91; margin: 6mm 0 2mm; page-break-after: avoid; }
h3 { font-size: 11pt; margin: 4mm 0 1.5mm; page-break-after: avoid; }
p { margin: 1.5mm 0 2.5mm; text-align: justify; }
ul, ol { margin: 1mm 0 2.5mm 5mm; padding-left: 4mm; }
li { margin: .6mm 0; }
table { border-collapse: collapse; width: 100%; margin: 2.5mm 0 4mm; font-size: 8.6pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #e8eef9; color: #0b3d91; text-align: left; font-weight: 600; }
th, td { border: 1px solid #c9d1e0; padding: 1.4mm 2mm; vertical-align: top; }
tbody tr:nth-child(even) td { background: #f7f9fc; }
code { font-family: Consolas, 'Cascadia Mono', monospace; font-size: 8.4pt; background: #f1f3f6; padding: 0 1mm; border-radius: 2px; word-break: break-word; }
pre { background: #f6f8fa; border: 1px solid #d8dee4; border-radius: 3px; padding: 2.5mm 3mm; font-size: 8.2pt; white-space: pre-wrap; word-break: break-all; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
img { max-width: 100%; display: block; margin: 3mm auto; border: 1px solid #d8dee4; }
a { color: #0b5cad; text-decoration: none; }
strong { color: #111; }
"""

html_doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Team Model Locker · Technical report</title><style>{CSS}</style></head>
<body>{''.join(parts)}</body></html>"""
html_path = WORK / "report.html"
html_path.write_text(html_doc, encoding="utf-8")

raw_pdf = WORK / "report-raw.pdf"
subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--print-to-pdf-no-header",
                f"--print-to-pdf={raw_pdf}", "--virtual-time-budget=5000", html_path.as_uri()],
               check=True, capture_output=True, timeout=180)

# Page numbers and running footer (not on the cover)
from io import BytesIO
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

writer = PdfWriter(clone_from=str(raw_pdf))
total = len(writer.pages)
for idx, page in enumerate(writer.pages):
    if idx == 0:
        continue
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setFont("Helvetica", 8)
    c.setFillColorRGB(0.42, 0.45, 0.5)
    c.drawString(45, 28, "Team Model Locker  |  CSE363 Cloud Computing  |  Technical report")
    c.drawRightString(w - 45, 28, f"Page {idx + 1} of {total}")
    c.save()
    buf.seek(0)
    page.merge_page(PdfReader(buf).pages[0])
writer.add_metadata({"/Title": "Team Model Locker - Technical report", "/Author": "Team Model Locker",
                     "/Subject": "CSE363 Cloud Computing, Milestone C"})
with open(OUT_PDF, "wb") as f:
    writer.write(f)
print(f"{OUT_PDF} pages={total}")

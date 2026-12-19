"""Build docs/report/Team-Model-Locker-Report.pdf: assemble report.md from the section files (0*.md), then
Markdown -> styled HTML -> PDF (headless Edge) -> page numbers. docs/build-final-report.py reuses these functions.

Usage (Windows, with Microsoft Edge):  python docs/report/build-pdf.py   (needs: markdown, pypdf, reportlab)
"""
import pathlib
import posixpath
import re
import subprocess
from io import BytesIO

import markdown

REPO = pathlib.Path(__file__).resolve().parents[2]
OUT_PDF = REPO / "docs" / "report" / "Team-Model-Locker-Report.pdf"
REPORT_MD = REPO / "docs" / "report" / "report.md"
WORK = REPO / ".e2e" / "report-build"   # scratch output, ignored by Git
WORK.mkdir(parents=True, exist_ok=True)
GH = "https://github.com/YasseenAbdelghany/team-model-locker-Cloud"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "attr_list"])


def assemble() -> str:
    """Join the section files in name order into report.md, without the authors' draft notes."""
    parts = []
    for f in sorted((REPO / "docs" / "report").glob("[0-9][0-9]*.md")):
        lines = [l for l in f.read_text(encoding="utf-8").splitlines() if not l.startswith("*Draft by")]
        parts.append(re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip())
    out = ("<!-- Assembled from docs/report/0*.md by build-pdf.py. Edit the section files, then rebuild. -->\n\n"
           + "\n\n---\n\n".join(parts) + "\n")
    REPORT_MD.write_text(out, encoding="utf-8", newline="\n")
    return out


def sections() -> list[str]:
    src = re.sub(r"<!--.*?-->", "", REPORT_MD.read_text(encoding="utf-8"), flags=re.S)
    return [s.strip() for s in re.split(r"\n---\n", src) if s.strip()]


def titles() -> list[str]:
    """The H1 title of every section after the cover, in order."""
    return [next(l[2:].strip() for l in sec.splitlines() if l.startswith("# ")) for sec in sections()[1:]]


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


CSS = """
@page { size: A4; margin: 18mm 16mm 20mm 16mm; }
* { box-sizing: border-box; }
body { font-family: 'Segoe UI', Calibri, Arial, sans-serif; font-size: 10pt; line-height: 1.45; color: #1f2328; }
section.section { page-break-before: always; }
section.cover { display: flex; flex-direction: column; justify-content: center; min-height: 245mm; text-align: center; }
section.cover h1 { font-size: 30pt; margin: 0 0 6mm; color: #0b3d91; letter-spacing: .5px; border: none; }
section.cover p { font-size: 11pt; margin: 2mm 0; text-align: center; }
section.cover table { margin: 8mm auto 6mm; font-size: 10.5pt; text-align: left; width: auto; }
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
section.toc h1 { margin-bottom: 6mm; }
table.toc { font-size: 10.5pt; }
table.toc td { border: none; border-bottom: 1px dotted #b8c2d6; padding: 1.5mm 1mm; background: none !important; }
table.toc tr.part td { font-weight: 700; color: #0b3d91; border-bottom: 2px solid #0b3d91; padding-top: 5mm; font-size: 11pt; }
table.toc td.n { text-align: right; width: 18mm; color: #0b3d91; font-weight: 600; }
table.toc tr.sub td:first-child { padding-left: 7mm; color: #333; }
"""


def render(toc_html: str | None = None) -> str:
    parts = []
    for i, sec in enumerate(sections()):
        md.reset()
        body = fix_links(md.convert(sec))
        parts.append(f'<section class="{"cover" if i == 0 else "section"}">{body}</section>')
        if i == 0 and toc_html:
            parts.append(f'<section class="section toc">{toc_html}</section>')
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f"<title>Team Model Locker · Technical report</title><style>{CSS}</style></head>"
            f"<body>{''.join(parts)}</body></html>")


def print_pdf(html_doc: str, raw_pdf: pathlib.Path) -> pathlib.Path:
    html_path = raw_pdf.with_suffix(".html")
    html_path.write_text(html_doc, encoding="utf-8")
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--print-to-pdf-no-header",
                    f"--print-to-pdf={raw_pdf}", "--virtual-time-budget=5000", html_path.as_uri()],
                   check=True, capture_output=True, timeout=180)
    return raw_pdf


def footer(page, text: str, number: int, total: int, font: str = "Helvetica") -> None:
    """Stamp a running footer and 'Page n of N' onto one pypdf page."""
    from pypdf import PdfReader
    from reportlab.pdfgen import canvas

    w, h = float(page.mediabox.width), float(page.mediabox.height)
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setFont(font, 8)
    c.setFillColorRGB(0.42, 0.45, 0.5)
    c.drawString(45, 28, text)
    c.drawRightString(w - 45, 28, f"Page {number} of {total}")
    c.save()
    buf.seek(0)
    page.merge_page(PdfReader(buf).pages[0])


def main() -> None:
    from pypdf import PdfWriter

    assemble()
    raw_pdf = print_pdf(render(), WORK / "report-raw.pdf")
    writer = PdfWriter(clone_from=str(raw_pdf))
    total = len(writer.pages)
    for idx, page in enumerate(writer.pages):
        if idx:
            footer(page, "Team Model Locker  |  CSE363 Cloud Computing  |  Technical report", idx + 1, total)
    writer.add_metadata({"/Title": "Team Model Locker - Technical report", "/Author": "Team Model Locker",
                         "/Subject": "CSE363 Cloud Computing, Milestone C"})
    with open(OUT_PDF, "wb") as f:
        writer.write(f)
    print(f"{OUT_PDF} pages={total}")


if __name__ == "__main__":
    main()

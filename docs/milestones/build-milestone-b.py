"""Build docs/milestones/Milestone-B-Technical-Checkpoint.pdf from milestone-b.md, in the report's style.

Usage (Windows, with Microsoft Edge):  python docs/milestones/build-milestone-b.py   (needs: markdown, pypdf, reportlab)
"""
import importlib.util
import pathlib
import posixpath
import re

from pypdf import PdfWriter

REPO = pathlib.Path(__file__).resolve().parents[2]
SRC = REPO / "docs" / "milestones" / "milestone-b.md"
OUT = REPO / "docs" / "milestones" / "Milestone-B-Technical-Checkpoint.pdf"

spec = importlib.util.spec_from_file_location("report_build", REPO / "docs" / "report" / "build-pdf.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def fix_links(html: str) -> str:
    """Relative links resolve from docs/milestones: images to local files, documents to GitHub."""
    def repl(m):
        attr, url = m.group(1), m.group(2)
        if re.match(r"^(https?:|mailto:|#)", url):
            return m.group(0)
        path, _, frag = url.partition("#")
        resolved = posixpath.normpath(posixpath.join("docs/milestones", path))
        if attr == "src":
            return f'src="{(REPO / resolved).as_uri()}"'
        kind = "tree" if path.endswith("/") or "." not in posixpath.basename(resolved) else "blob"
        return f'href="{R.GH}/{kind}/main/{resolved}' + (f"#{frag}" if frag else "") + '"'
    return re.sub(r'(href|src)="([^"]+)"', repl, html)


def main() -> None:
    sections = [s.strip() for s in re.split(r"\n---\n", SRC.read_text(encoding="utf-8")) if s.strip()]
    parts = []
    for i, sec in enumerate(sections):
        R.md.reset()
        parts.append(f'<section class="{"cover" if i == 0 else "section"}">{fix_links(R.md.convert(sec))}</section>')
    css = R.CSS + """
body, table, th, td { font-family: 'Times New Roman', Times, serif; }
body { font-size: 11pt; line-height: 1.35; }
table { font-size: 9.5pt; }
code, pre { font-family: Consolas, 'Courier New', monospace; }
img { max-height: 78mm; margin: 2mm auto; }
.pair { display: flex; gap: 3mm; align-items: flex-start; page-break-inside: avoid; }
.pair img { width: 49%; max-height: 95mm; object-fit: contain; margin: 0; }
pre { font-size: 7.6pt; }
.newpage { page-break-before: always; margin-top: 0; }
h1 { font-size: 18pt; } h2 { font-size: 13pt; margin-top: 4mm; }
"""
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Team Model Locker · Milestone B</title>'
           f"<style>{css}</style></head><body>{''.join(parts)}</body></html>")
    raw = R.print_pdf(doc, R.WORK / "milestone-b-raw.pdf")
    writer = PdfWriter(clone_from=str(raw))
    total = len(writer.pages)
    for i, page in enumerate(writer.pages):
        if i:
            R.footer(page, "Team Model Locker  |  CSE363 Cloud Computing  |  Milestone B · Technical checkpoint", i + 1, total, font="Times-Roman")
    writer.add_metadata({"/Title": "Team Model Locker - Milestone B technical checkpoint",
                         "/Author": "Team Model Locker (CSE363 Cloud Computing)"})
    with open(OUT, "wb") as fh:
        writer.write(fh)
    print(f"{OUT} pages={total}")


if __name__ == "__main__":
    main()

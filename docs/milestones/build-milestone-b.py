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
    css = R.CSS + "\nimg { max-height: 120mm; }\n"
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Team Model Locker · Milestone B</title>'
           f"<style>{css}</style></head><body>{''.join(parts)}</body></html>")
    raw = R.print_pdf(doc, R.WORK / "milestone-b-raw.pdf")
    writer = PdfWriter(clone_from=str(raw))
    total = len(writer.pages)
    for i, page in enumerate(writer.pages):
        if i:
            R.footer(page, "Team Model Locker  |  CSE363 Cloud Computing  |  Milestone B · Technical checkpoint", i + 1, total)
    writer.add_metadata({"/Title": "Team Model Locker - Milestone B technical checkpoint",
                         "/Author": "Team Model Locker (CSE363 Cloud Computing)"})
    with open(OUT, "wb") as fh:
        writer.write(fh)
    print(f"{OUT} pages={total}")


if __name__ == "__main__":
    main()

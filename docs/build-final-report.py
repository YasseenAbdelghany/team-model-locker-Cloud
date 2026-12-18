"""Build docs/Team-Model-Locker-Final-Report.pdf, the single document handed in to the university:

  Part I   the technical report (docs/report/0*.md), with a table of contents
  Part II  the evidence pack (every screenshot and command output, docs/evidence/build-evidence-pdf.py)

One continuous page numbering, a contents page with real page numbers and PDF bookmarks for every section.

Usage (Windows, with Microsoft Edge; needs: markdown, pypdf, reportlab, pypdfium2)
  python docs/build-final-report.py                    full version: the bonus is report section 6
  python docs/build-final-report.py --bonus-appendix   submission version: the bonus moves to Appendix G, so the
                                                       main report keeps to the brief's 5-10 pages
                                                       (docs/Team-Model-Locker-Final-Report-v2.pdf)
"""
import argparse
import html
import importlib.util
import pathlib
import re

import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter

REPO = pathlib.Path(__file__).resolve().parents[1]
OUT = REPO / "docs" / "Team-Model-Locker-Final-Report.pdf"
WORK = REPO / ".e2e" / "final-build"   # scratch output, ignored by Git
WORK.mkdir(parents=True, exist_ok=True)


def load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = load("report_build", REPO / "docs" / "report" / "build-pdf.py")
E = load("evidence_build", REPO / "docs" / "evidence" / "build-evidence-pdf.py")


def bonus_as_appendix() -> None:
    """Render the bonus section as Appendix G after the appendices and renumber the conclusion from 7 to 6.
    Only the rendering changes; the section files and report.md stay as they are."""
    original = R.sections

    def sections() -> list[str]:
        secs = original()
        bonus = next(s for s in secs if s.startswith("# 6 · Bonus"))
        secs.remove(bonus)
        bonus = re.sub(r"(?m)^## 6\.", "## G.", bonus.replace("# 6 · Bonus:", "# Appendix G · Bonus:", 1))
        out = []
        for s in secs:
            if s.startswith("# 7 · Cost"):
                s = re.sub(r"(?m)^## 7\.", "## 6.", s.replace("# 7 · Cost", "# 6 · Cost", 1))
                s = s.replace("(section 6)", "(Appendix G)")
            s = s.replace("report §3, §5–§7", "report §3, §5, §6, Appendix G")
            out.append(s)
        return out + [bonus]

    R.sections = sections


def key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def page_keys(pdf_path: pathlib.Path) -> list[str]:
    doc = pdfium.PdfDocument(str(pdf_path))
    keys = [key(doc[i].get_textpage().get_text_range()) for i in range(len(doc))]
    doc.close()
    return keys


def find(keys: list[str], title: str, start: int) -> int | None:
    """1-based page whose text starts with the title (sections always start on a new page)."""
    k = key(title)[:40]
    for i in range(start, len(keys)):
        if keys[i].startswith(k):
            return i + 1
    for i in range(start, len(keys)):
        if k in keys[i]:
            return i + 1
    return None


def toc(report_titles: list[str], evidence_titles: list[str], pages: dict) -> str:
    def row(title: str, page, cls: str = "") -> str:
        return f'<tr class="{cls}"><td>{html.escape(title)}</td><td class="n">{page or ""}</td></tr>'

    rows = [row("Part I · Technical report", pages.get("part1"), "part")]
    rows += [row(t, pages.get(("R", t))) for t in report_titles]
    rows.append(row("Part II · Evidence pack", pages.get("part2"), "part"))
    rows += [row(t, pages.get(("E", t)), "sub") for t in evidence_titles]
    return '<h1>Contents</h1><table class="toc">' + "".join(rows) + "</table>"


def n_pages(pdf_path: pathlib.Path) -> int:
    return len(PdfReader(str(pdf_path)).pages)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bonus-appendix", action="store_true", help="bonus as Appendix G (submission version)")
    args = ap.parse_args()
    out = REPO / "docs" / ("Team-Model-Locker-Final-Report-v2.pdf" if args.bonus_appendix else OUT.name)

    R.assemble()
    if args.bonus_appendix:
        bonus_as_appendix()
    report_titles = R.titles()
    evidence_titles = [t for t, _, _ in E.SECTIONS]

    ev_raw = E.print_pdf(E.build_html("Part II · Evidence pack",
                                      "Team Model Locker · every screenshot and command output, with what it proves"),
                         WORK / "evidence-raw.pdf")
    ev_keys = page_keys(ev_raw)

    # Two passes: the first finds where each section lands, the second prints those numbers in the contents page.
    pages: dict = {}
    for _ in range(3):
        rep_raw = R.print_pdf(R.render(toc(report_titles, evidence_titles, pages)), WORK / "report-raw.pdf")
        n_rep = n_pages(rep_raw)
        rep_keys = page_keys(rep_raw)
        found = {"part1": 3, "part2": n_rep + 1}
        for t in report_titles:
            found[("R", t)] = find(rep_keys, t, 2)          # skip the cover and the contents page
        for t in evidence_titles:
            p = find(ev_keys, t, 1)                         # skip the Part II cover, which lists the titles
            found[("E", t)] = n_rep + p if p else None
        if found == pages:
            break
        pages = found
    missing = [k for k, v in pages.items() if v is None]
    if missing:
        raise SystemExit(f"section not found in the PDF: {missing}")

    writer = PdfWriter(clone_from=str(rep_raw))
    writer.append(str(ev_raw))
    total = len(writer.pages)
    for i, page in enumerate(writer.pages):
        if i == 0:
            continue
        part = "Part I · Technical report" if i < n_rep else "Part II · Evidence pack"
        R.footer(page, f"Team Model Locker  |  CSE363 Cloud Computing  |  {part}", i + 1, total)

    p1 = writer.add_outline_item(title="Part I · Technical report", page_number=0)
    writer.add_outline_item(title="Contents", page_number=1, parent=p1)
    for t in report_titles:
        writer.add_outline_item(title=t, page_number=pages[("R", t)] - 1, parent=p1)
    p2 = writer.add_outline_item(title="Part II · Evidence pack", page_number=n_rep)
    for t in evidence_titles:
        writer.add_outline_item(title=t, page_number=pages[("E", t)] - 1, parent=p2)
    writer.page_mode = "/UseOutlines"
    writer.add_metadata({"/Title": "Team Model Locker - Technical report and evidence",
                         "/Author": "Team Model Locker (CSE363 Cloud Computing)",
                         "/Subject": "CSE363 Cloud Computing, Milestone C: final report with evidence pack and bonus"})
    with open(out, "wb") as fh:
        writer.write(fh)
    print(f"{out} pages={total} (report {n_rep}, evidence {total - n_rep}, "
          f"evidence items {sum(len(s[2]) for s in E.SECTIONS)})")


if __name__ == "__main__":
    main()

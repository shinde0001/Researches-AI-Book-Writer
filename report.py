"""Turns the checked analysis into Markdown and PDF."""
import pathlib
import re
from typing import List

from md2pdf.core import md2pdf

from models.analysis import FieldMap, GapReview, HiddenClue, Narrative, Point, ResearchRequest
from models.paper import Paper


def _safe(text: str) -> str:
    """Paper and model text must not be read as HTML."""
    return text.replace("&", "&amp;").replace("<", "&lt;").strip()


def _line(text: str) -> str:
    return re.sub(r"\s+", " ", _safe(text))


def _cite(ids: List[int]) -> str:
    return "".join(f"[{i}]" for i in sorted(set(ids)))


def _point(point: Point) -> str:
    return f"{_line(point.text)} {_cite(point.papers)}"


def _years(papers: List[Paper]) -> str:
    years = [p.year for p in papers if p.year]
    if not years:
        return "-"
    return str(min(years)) if min(years) == max(years) else f"{min(years)}-{max(years)}"


def build(request: ResearchRequest, papers: List[Paper], found: int, queries: List[str], field: FieldMap,
          gaps: GapReview, clues: List[HiddenClue], story: Narrative, removed: int) -> str:
    full = sum(p.full_text for p in papers)
    out = [f"# {_line(request.topic)}", "",
           f"*Research report. {found} papers found, {len(papers)} read: {full} in full, {len(papers) - full} "
           f"from the abstract only. Numbers like [3] point to the paper list at the end.*", ""]

    def section(title, *lines):
        out.extend([f"## {title}", "", *lines, ""])

    def bullets(points):
        return [f"- {_point(p)}" for p in points] or ["Nothing here passed the source check."]

    section("The short answer", _safe(story.short_answer))
    section("Explained simply", _safe(story.simple_explanation))
    section("Going deeper", _safe(story.deeper_explanation))

    themes = sorted(field.themes, key=lambda t: -len(t.papers))
    table = ["| Theme | Papers | Years | Stage |", "|---|---|---|---|"]
    table += [f"| {_line(t.name).replace('|', '/')} | {len(t.papers)} of {len(papers)} | "
              f"{_years([papers[i - 1] for i in t.papers])} | {t.stage} |" for t in themes]
    detail = []
    for t in themes:
        detail += ["", f"### {_line(t.name)}", "", _point(t.focus), "", f"**Why the focus is here:** {_line(t.reason)}"]
    section("Where the focus is, and why", *table, *detail)

    section("What is settled", *bullets(field.settled))
    section("Where papers disagree",
            *(bullets(field.disagreements) if field.disagreements else ["No clear conflict was found between the papers reviewed."]))

    pending = []
    for n, q in enumerate(gaps.pending, 1):
        pending += [f"**{n}. {_point(q.gap)}**", "", f"- **Why it is still open:** {_line(q.why_open)}",
                    f"- **Next step:** {_line(q.next_step)}", ""]
    section("What is still pending", *(pending or ["Nothing here passed the source check."]))

    section("What is good and what is weak", "### Good", "", *bullets(gaps.strengths), "",
            "### Weak", "", *bullets(gaps.weaknesses))

    hidden = ["These links are **ideas made by AI**, not findings. The facts under each one were checked against the papers. "
              "The idea that joins them is a guess to test.", ""]
    for n, c in enumerate(clues, 1):
        hidden += [f"### {n}. {_line(c.title)}", "", "**What the papers show:**", "", *bullets(c.evidence), "",
                   f"**The hidden link:** {_line(c.inference)}", "", f"**Why it matters:** {_line(c.why_it_matters)}", "",
                   f"**How to test it:** {_line(c.how_to_test)}", "",
                   f"**Is it new?** {c.novelty.capitalize()}. {_line(c.novelty_note)}", ""]
    section("Hidden clues", *(hidden if clues else ["No hidden link had enough checked evidence from two or more papers."]))

    section("What to read, in order", *[f"{n}. **{_line(papers[s.paper - 1].title)}** [{s.paper}]: {_line(s.why)}"
                                        for n, s in enumerate(story.reading_path, 1)])

    section("Limits of this report",
            f"- It covers {len(papers)} papers, not the whole field. \"Pending\" and \"not found\" mean not seen in this sample or search.",
            f"- Papers read from the abstract only: {len(papers) - full}. Their details and stated weaknesses may be missing.",
            f"- {removed} statements failed the source check and were removed. The checking is done by AI, so open the paper before you rely on a claim.",
            f"- Searches used: {_line('; '.join(queries))}.")

    refs = []
    for i, p in enumerate(papers, 1):
        facts = [_line(p.author_label), str(p.year or "no date"), _line(p.venue),
                 "" if p.citations is None else f"{p.citations} citations", "full text" if p.full_text else "abstract only"]
        refs += [f"[{i}] **{_line(p.title)}**. {', '.join(f for f in facts if f)}. <{p.url}>", ""]
    section("Papers reviewed", *refs)
    return "\n".join(out)


def save(markdown: str, folder: pathlib.Path, css: pathlib.Path) -> None:
    """Writes report.md, then report.pdf. Raises if the PDF fails, after the Markdown is safe."""
    (folder / "report.md").write_text(markdown, encoding="utf-8")
    # md2pdf runs its input as a Jinja template, so paper text containing {{ }} has to be shielded.
    shielded = "{% raw %}" + re.sub(r"\{%(\s*-?\s*endraw)", r"{ %\1", markdown) + "{% endraw %}"
    md2pdf(folder / "report.pdf", raw=shielded, css=css, extras=["tables", "sane_lists"])

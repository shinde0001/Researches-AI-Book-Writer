from typing import List, Optional

from pydantic import BaseModel, Field


class Finding(BaseModel):
    statement: str = Field(description="One self-contained sentence, with exact figures and conditions")
    quote: str = Field(description="One continuous passage copied word for word from the paper that supports it")


class PaperNotes(BaseModel):
    """What the reader agent takes from one paper."""
    question: str = Field(description="The question the paper tries to answer")
    method: str = Field(description="How they studied it, including data and sample size")
    findings: List[Finding] = Field(description="2 to 5 main results")
    limitations: List[Finding] = Field(description="Weaknesses the paper admits. Empty if none are stated")
    future_work: List[Finding] = Field(description="What the paper says is still unknown or should be done next. Empty if not stated")
    assumptions: List[str] = Field(description="0 to 3 things the work takes for granted without testing")
    unusual_detail: str = Field(description="A surprising or side result that the paper itself does not stress. Empty if none")


class Paper(BaseModel):
    title: str
    year: Optional[int] = None
    authors: List[str] = []
    venue: str = ""
    abstract: str = ""
    citations: Optional[int] = None
    url: str = ""
    pdf_urls: List[str] = []
    full_text: bool = False
    notes: Optional[PaperNotes] = None

    @property
    def author_label(self) -> str:
        if not self.authors:
            return "Unknown authors"
        return self.authors[0] + (" et al." if len(self.authors) > 1 else "")

    def evidence(self) -> str:
        """What claims about this paper are checked against: its abstract, quotes and method."""
        parts = [f"Title: {self.title} ({self.year or 'no date'})", f"Abstract: {self.abstract[:2500]}"]
        if self.notes:
            parts.append(f"Method (reader's summary): {self.notes.method}")
            for label, items in (("Result", self.notes.findings), ("Stated limitation", self.notes.limitations),
                                 ("Stated future work", self.notes.future_work)):
                parts += [f'{label}, quoted: "{f.quote}"' for f in items]
        return "\n".join(parts)

    def summary(self) -> str:
        """The notes that the analyst and writer agents work from."""
        n = self.notes
        lines = [f"{self.title} ({self.author_label}, {self.year or 'no date'}; "
                 f"{'unknown' if self.citations is None else self.citations} citations; "
                 f"{'full text read' if self.full_text else 'ABSTRACT ONLY'})"]
        if n:
            lines += [f"Question: {n.question}", f"Method: {n.method}"]
            lines += [f"Finding: {f.statement}" for f in n.findings]
            lines += [f"Limitation: {f.statement}" for f in n.limitations]
            lines += [f"Still open: {f.statement}" for f in n.future_work]
            lines += [f"Untested assumption: {a}" for a in n.assumptions]
            if n.unusual_detail:
                lines.append(f"Side detail: {n.unusual_detail}")
        return "\n".join(lines)


def numbered(papers: List[Paper]) -> str:
    return "\n\n".join(f"[{i}] {p.summary()}" for i, p in enumerate(papers, 1))

import logging
from typing import List

from .base_agent import BaseAgent
from citations import quote_in_text
from models.analysis import ResearchRequest
from models.paper import Finding, Paper, PaperNotes
from tools.pdf_reader import read_pdf

logger = logging.getLogger(__name__)

MAX_DOWNLOADS = 3


class ReaderAgent(BaseAgent):
    """Reads one paper, in full when a free PDF exists, and keeps only notes backed by a real quote."""

    def __init__(self):
        super().__init__(temperature=0.1)

    def read(self, request: ResearchRequest, paper: Paper) -> bool:
        """Fills in paper.notes. Returns False if nothing usable was found."""
        text = next((t for t in map(read_pdf, paper.pdf_urls[:MAX_DOWNLOADS]) if t), "")
        paper.full_text = bool(text)
        source = f"{paper.abstract}\n\n{text}"
        label = "FULL TEXT" if text else "ABSTRACT ONLY (the full paper was not available)"
        notes = self.ask("reader", f"{request.as_prompt()}\n\nPAPER: {paper.title}\n\n{label}:\n{source}", PaperNotes)
        if not notes:
            return False

        def verified(items: List[Finding]) -> List[Finding]:
            kept = [f for f in items if quote_in_text(f.quote, source)]
            if len(kept) < len(items):
                logger.info(f"Dropped {len(items) - len(kept)} note(s) with an unmatched quote: {paper.title}")
            return kept

        notes.findings = verified(notes.findings)
        notes.limitations = verified(notes.limitations)
        notes.future_work = verified(notes.future_work)
        paper.notes = notes
        return bool(notes.findings)

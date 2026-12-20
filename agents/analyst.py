from typing import List, Optional

from .base_agent import BaseAgent
from models.analysis import FieldMap, GapReview, HiddenClue, HiddenClues, NoveltyVerdict, ResearchRequest
from models.paper import Paper, numbered
from tools.paper_search import search_openalex


class AnalystAgent(BaseAgent):
    """Compares all the papers: what is settled, what is pending, and what nobody has joined up."""

    def __init__(self):
        super().__init__(temperature=0.4)

    def _compare(self, prompt_name, request: ResearchRequest, papers: List[Paper], schema):
        return self.ask(prompt_name, f"{request.as_prompt()}\n\nPAPER NOTES:\n{numbered(papers)}", schema)

    def map_field(self, request: ResearchRequest, papers: List[Paper]) -> Optional[FieldMap]:
        return self._compare("field_map", request, papers, FieldMap)

    def find_gaps(self, request: ResearchRequest, papers: List[Paper]) -> Optional[GapReview]:
        return self._compare("gaps", request, papers, GapReview)

    def find_clues(self, request: ResearchRequest, papers: List[Paper]) -> List[HiddenClue]:
        result = self._compare("hidden_clues", request, papers, HiddenClues)
        return result.clues if result else []

    def check_novelty(self, clue: HiddenClue) -> None:
        """Search for papers that already cover the clue, so an old idea is not presented as new."""
        nearby = search_openalex(clue.search_query, 8)
        verdict = None
        if nearby:
            listed = "\n\n".join(f"{p.title} ({p.year})\n{p.abstract[:1200]}" for p in nearby)
            verdict = self.ask("novelty", f"IDEA: {clue.title}\n{clue.inference}\n\nCLOSEST PAPERS:\n{listed}", NoveltyVerdict)
        clue.novelty = verdict.status if verdict else "not checked"
        clue.novelty_note = verdict.note if verdict else "The novelty search gave no result, so check this yourself."

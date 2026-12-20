import logging
from datetime import date
from typing import Dict, List, Tuple

from .base_agent import BaseAgent
from config import RECENT_YEARS
from models.analysis import ResearchRequest, ScreeningResult, SearchPlan
from models.paper import Paper
from tools.paper_search import merge, search_arxiv, search_openalex

logger = logging.getLogger(__name__)

BATCH = 25


class FinderAgent(BaseAgent):
    """Searches the databases, screens the results and picks which papers to read."""

    def __init__(self):
        super().__init__(temperature=0.2)

    def find(self, request: ResearchRequest) -> Tuple[List[Paper], int, List[str]]:
        """Returns the chosen papers, how many different papers were found, and the queries used."""
        plan = self.ask("planner", request.as_prompt(), SearchPlan)
        queries = [q.strip() for q in plan.queries if q.strip()][:5] if plan else []
        queries = queries or [request.topic]

        found = search_openalex(queries[0], 10, reviews_only=True)
        for query in queries:
            found += search_openalex(query, 20)
            found += search_openalex(query, 10, recent_only=True)
            found += search_arxiv(query, 10)
        papers = merge(found)
        relevance = self._screen(request, papers)
        return choose(papers, relevance, request.max_papers), len(papers), queries

    def _screen(self, request: ResearchRequest, papers: List[Paper]) -> Dict[int, int]:
        relevance: Dict[int, int] = {}
        for start in range(0, len(papers), BATCH):
            batch = range(start, min(start + BATCH, len(papers)))
            listed = "\n\n".join(f"{i}. {papers[i].title}\n{papers[i].abstract[:700]}" for i in batch)
            result = self.ask("screener", f"{request.as_prompt()}\n\nPAPERS:\n{listed}", ScreeningResult)
            if not result:
                logger.warning("One batch of papers could not be screened and was skipped.")
                continue
            relevance.update({r.number: r.relevance for r in result.papers if r.number in batch})
        return relevance


def choose(papers: List[Paper], relevance: Dict[int, int], limit: int) -> List[Paper]:
    """The most relevant papers first, then the most cited per year. A third of the places go to recent work."""
    this_year = date.today().year

    def rank(i):
        paper = papers[i]
        age = max(1, this_year - (paper.year or this_year - 10) + 1)
        return -relevance[i], not paper.pdf_urls, -(paper.citations or 0) / age

    ranked = sorted((i for i in relevance if relevance[i] >= 2), key=rank)
    recent = [i for i in ranked if (papers[i].year or 0) > this_year - RECENT_YEARS]
    picked = recent[:limit // 3]
    picked += [i for i in ranked if i not in picked][:limit - len(picked)]
    return [papers[i] for i in sorted(picked, key=rank)]

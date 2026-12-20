from typing import Dict, List, Optional

from .base_agent import BaseAgent
from models.analysis import Narrative, ResearchRequest
from models.paper import Paper, numbered


class WriterAgent(BaseAgent):
    """Writes the explanations, from simple to deep."""

    def __init__(self):
        super().__init__(temperature=0.5)

    def write(self, request: ResearchRequest, papers: List[Paper], analysis: str,
              previous: Optional[Narrative] = None, problems: Optional[Dict[str, str]] = None) -> Optional[Narrative]:
        prompt = f"{request.as_prompt()}\n\nPAPER NOTES:\n{numbered(papers)}\n\nANALYSIS:\n{analysis}"
        if previous and problems:
            listed = "\n".join(f'- "{sentence}": {reason}' for sentence, reason in problems.items())
            prompt += f"\n\nYOUR PREVIOUS DRAFT:\n{previous.model_dump_json()}\n\nPROBLEMS TO FIX:\n{listed}"
        return self.ask("writer", prompt, Narrative)

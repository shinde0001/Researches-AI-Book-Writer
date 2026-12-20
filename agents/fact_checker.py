from typing import Dict, List, Tuple

from .base_agent import BaseAgent
from models.analysis import ClaimVerdicts
from models.paper import Paper

BATCH = 8


class FactCheckerAgent(BaseAgent):
    """Checks claims against the abstracts and word-for-word quotes of the papers they cite."""

    def __init__(self):
        super().__init__(temperature=0.0)
        self._verdicts: Dict[Tuple[str, Tuple[int, ...]], Tuple[bool, str]] = {}

    def check(self, claims: List[Tuple[str, List[int]]], papers: List[Paper]) -> List[Tuple[bool, str]]:
        """One (supported, reason) per (text, paper numbers) claim. Numbers must already be valid."""
        keys = [(text, tuple(sorted(set(ids)))) for text, ids in claims]
        new = [k for k in dict.fromkeys(keys) if k not in self._verdicts]
        for start in range(0, len(new), BATCH):
            batch = new[start:start + BATCH]
            cited = sorted({i for _, ids in batch for i in ids})
            evidence = "\n\n".join(f"PAPER [{i}]\n{papers[i - 1].evidence()}" for i in cited)
            listed = "\n".join(f"{n}. {text} (cites {list(ids)})" for n, (text, ids) in enumerate(batch, 1))
            result = self.ask("fact_checker", f"EVIDENCE:\n{evidence}\n\nCLAIMS:\n{listed}", ClaimVerdicts)
            if not result:
                raise RuntimeError("The fact-checker got no answer from the model. Stopping instead of publishing unchecked claims.")
            verdicts = {v.claim_number: (v.supported, v.notes) for v in result.verdicts}
            for n, key in enumerate(batch, 1):
                self._verdicts[key] = verdicts.get(n, (False, "no verdict was returned"))
        return [self._verdicts[k] for k in keys]

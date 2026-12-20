import json
import logging
import pathlib
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Dict, List, Optional

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel

import report
from agents import AnalystAgent, FactCheckerAgent, FinderAgent, ReaderAgent, WriterAgent
from citations import all_sentences, cited_ids, find_problems, remove_sentences
from config import MIN_PAPERS, READERS
from models.analysis import FieldMap, GapReview, HiddenClue, Narrative, Point, ResearchRequest
from models.paper import Paper

console = Console()
logger = logging.getLogger(__name__)

HERE = pathlib.Path(__file__).resolve().parent
TEXT_PARTS = ("short_answer", "simple_explanation", "deeper_explanation")


class Orchestrator:
    def __init__(self, request: ResearchRequest):
        self.request = request
        self.finder = FinderAgent()
        self.reader = ReaderAgent()
        self.analyst = AnalystAgent()
        self.writer = WriterAgent()
        self.fact_checker = FactCheckerAgent()
        self.papers: List[Paper] = []
        self.removed = 0

    def run(self) -> Optional[pathlib.Path]:
        """Returns the folder holding the report, or None if no report was written."""
        console.print(Panel(f"[bold cyan]PaperSleuth[/]\n[yellow]{escape(self.request.topic)}[/]", border_style="cyan"))

        with console.status("[cyan]1/5 Searching for papers and screening them...[/]"):
            chosen, found, queries = self.finder.find(self.request)
        console.print(f"[green]✓[/] Found {found} papers, chose {len(chosen)} to read.")
        if len(chosen) < MIN_PAPERS:
            return self._stop(f"Only {len(chosen)} relevant papers were found, and at least {MIN_PAPERS} are needed. Try a broader topic.")

        self._read_all(chosen)
        if len(self.papers) < MIN_PAPERS:
            return self._stop(f"Only {len(self.papers)} papers could be read, and at least {MIN_PAPERS} are needed.")
        folder = self._make_folder()
        self._save_notes(folder)

        with console.status("[cyan]3/5 Comparing the papers...[/]"):
            field = self.analyst.map_field(self.request, self.papers)
            gaps = self.analyst.find_gaps(self.request, self.papers)
            clues = self.analyst.find_clues(self.request, self.papers)
        if not field or not gaps:
            return self._stop(f"The analysis failed. The paper notes are saved in {folder}")

        with console.status("[cyan]4/5 Checking every point against the papers...[/]"):
            clues = self._check_analysis(field, gaps, clues)
            for clue in clues:
                self.analyst.check_novelty(clue)
        console.print(f"[green]✓[/] {len(gaps.pending)} open questions and {len(clues)} hidden clues passed the check. "
                      f"{self.removed} unsupported points removed.")

        with console.status("[cyan]5/5 Writing and checking the explanation...[/]"):
            story = self._write_story(field, gaps, clues)
        if not story:
            return self._stop(f"The writer failed. The paper notes are saved in {folder}")

        markdown = report.build(self.request, self.papers, found, queries, field, gaps, clues, story, self.removed)
        try:
            report.save(markdown, folder, HERE / "style.css")
        except Exception as e:
            console.print(f"[yellow]The PDF could not be made: {escape(str(e))}[/]")
        console.print(f"[bold green]✓ Report saved in {escape(str(folder))}[/]")
        return folder

    def _stop(self, reason: str) -> None:
        console.print(f"[red]✗ {escape(reason)}[/]")

    def _read_all(self, chosen: List[Paper]) -> None:
        def read(paper):
            try:
                return self.reader.read(self.request, paper)
            except Exception as e:
                logger.warning(f"Could not read '{paper.title}': {e}")
                return False

        usable = []
        with console.status("[cyan]2/5 Reading papers...[/]") as status, ThreadPoolExecutor(READERS) as pool:
            for n, (paper, ok) in enumerate(zip(chosen, pool.map(read, chosen)), 1):
                status.update(f"[cyan]2/5 Reading papers... {n} of {len(chosen)}[/]")
                if ok:
                    usable.append(paper)
        self.papers = usable
        full = sum(p.full_text for p in usable)
        console.print(f"[green]✓[/] Read {len(usable)} papers: {full} in full, {len(usable) - full} from the abstract only.")

    def _make_folder(self) -> pathlib.Path:
        slug = re.sub(r"[\W_]+", "-", self.request.topic.lower()).strip("-")[:50] or "topic"
        folder = HERE / "output" / f"{slug}-{datetime.now():%Y%m%d-%H%M%S}"
        folder.mkdir(parents=True)
        return folder

    def _save_notes(self, folder: pathlib.Path) -> None:
        notes = [{"number": i, **p.model_dump()} for i, p in enumerate(self.papers, 1)]
        (folder / "paper_notes.json").write_text(json.dumps(notes, indent=2, ensure_ascii=False), encoding="utf-8")

    def _supported(self, points: List[Point]) -> List[Point]:
        """The points whose papers exist and back them up."""
        valid = [p for p in points if p.papers and all(1 <= i <= len(self.papers) for i in p.papers)]
        verdicts = self.fact_checker.check([(p.text, p.papers) for p in valid], self.papers)
        kept = [p for p, (ok, _) in zip(valid, verdicts) if ok]
        self.removed += len(points) - len(kept)
        return kept

    def _check_analysis(self, field: FieldMap, gaps: GapReview, clues: List[HiddenClue]) -> List[HiddenClue]:
        """Drops unsupported points in place and returns the clues that still have enough evidence."""
        for theme in field.themes:
            theme.papers = sorted({i for i in theme.papers if 1 <= i <= len(self.papers)})
        good = self._supported([t.focus for t in field.themes] + field.settled + field.disagreements
                               + [q.gap for q in gaps.pending] + gaps.strengths + gaps.weaknesses
                               + [e for c in clues for e in c.evidence])
        ok = {id(p) for p in good}
        field.themes = [t for t in field.themes if id(t.focus) in ok and t.papers]
        # One paper alone does not settle anything, and cannot disagree with itself.
        field.settled = [p for p in field.settled if id(p) in ok and len(set(p.papers)) > 1]
        field.disagreements = [p for p in field.disagreements if id(p) in ok and len(set(p.papers)) > 1]
        gaps.pending = [q for q in gaps.pending if id(q.gap) in ok]
        gaps.strengths = [p for p in gaps.strengths if id(p) in ok]
        gaps.weaknesses = [p for p in gaps.weaknesses if id(p) in ok]
        for clue in clues:
            clue.evidence = [e for e in clue.evidence if id(e) in ok]
        return [c for c in clues if len(c.evidence) > 1 and len({i for e in c.evidence for i in e.papers}) > 1]

    def _write_story(self, field: FieldMap, gaps: GapReview, clues: List[HiddenClue]) -> Optional[Narrative]:
        """Write, check, revise once, then remove whatever still fails."""
        analysis = json.dumps({"field": field.model_dump(), "gaps": gaps.model_dump(),
                               "hidden_clues_unproven": [c.title for c in clues]}, ensure_ascii=False)
        story = self.writer.write(self.request, self.papers, analysis)
        if not story:
            return None
        problems = self._story_problems(story)
        if problems:
            revised = self.writer.write(self.request, self.papers, analysis, story, problems)
            if revised:
                story, problems = revised, self._story_problems(revised)
        self.removed += len(problems)
        for part in TEXT_PARTS:
            setattr(story, part, remove_sentences(getattr(story, part), set(problems)))
        if not all(getattr(story, part) for part in TEXT_PARTS):
            logger.warning("A written section lost all its sentences in the source check.")
        seen = set()
        story.reading_path = [s for s in story.reading_path
                              if 1 <= s.paper <= len(self.papers) and not (s.paper in seen or seen.add(s.paper))]
        return story

    def _story_problems(self, story: Narrative) -> Dict[str, str]:
        text = "\n".join(getattr(story, part) for part in TEXT_PARTS)
        problems = find_problems(text, len(self.papers))
        claims = [(s, sorted(cited_ids(s))) for s in all_sentences(text) if cited_ids(s) and s not in problems]
        for (sentence, _), (ok, reason) in zip(claims, self.fact_checker.check(claims, self.papers)):
            if not ok:
                problems[sentence] = reason
        return problems

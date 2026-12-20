import os
import pathlib
import sys
import tempfile
import unittest
from datetime import date
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import report
from agents.finder import choose
from citations import find_problems, quote_in_text, remove_sentences, split_sentences
from models.analysis import (FieldMap, GapReview, HiddenClue, Narrative, OpenQuestion, Point, ReadingStep,
                             ResearchRequest, Theme)
from models.paper import Paper
from orchestrator import Orchestrator
from tools.paper_search import _abstract, merge, parse_arxiv


def point(text, *papers):
    return Point(text=text, papers=list(papers))


class EvidenceRules(unittest.TestCase):
    def test_quote_survives_pdf_line_breaks_but_not_changes(self):
        page = "We show that retrieval re-\nduces hallu-\ncination by 12% on the test set."
        self.assertTrue(quote_in_text("retrieval reduces hallucination by 12% on the test set", page))
        self.assertFalse(quote_in_text("retrieval reduces hallucination by 21% on the test set", page))
        self.assertFalse(quote_in_text("the test set", page))

    def test_sentences_keep_citations_and_abbreviations(self):
        self.assertEqual(split_sentences("Smith et al. found 4.5% [1]. It grew. [2] Done!"),
                         ["Smith et al. found 4.5% [1].", "It grew. [2]", "Done!"])

    def test_bad_sentences_found_and_removed(self):
        text = "It began in 2016. It works [9]. Follow 3 steps. Error fell 12% [1]."
        bad = find_problems(text, 2)
        self.assertEqual(set(bad), {"It began in 2016.", "It works [9]."})
        self.assertEqual(remove_sentences(text, set(bad)), "Follow 3 steps. Error fell 12% [1].")


class PaperSearch(unittest.TestCase):
    def test_abstract_rebuilt_in_order(self):
        self.assertEqual(_abstract({"world": [1], "hello": [0, 2]}), "hello world hello")

    def test_copies_merged(self):
        a = Paper(title="Deep Nets!", abstract="short", pdf_urls=["https://pub.org/x.pdf"], citations=5)
        b = Paper(title="Deep nets", abstract="much longer", pdf_urls=["https://arxiv.org/pdf/1"])
        merged = merge([a, b])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0].pdf_urls[0], "https://arxiv.org/pdf/1")
        self.assertEqual((merged[0].citations, merged[0].abstract), (5, "much longer"))

    def test_arxiv_parsed(self):
        papers = parse_arxiv(b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2401.1v2</id>
            <published>2024-01-02T00:00:00Z</published><title>A
            title</title><summary>S</summary><author><name>Ann</name></author></entry></feed>""")
        self.assertEqual((papers[0].title, papers[0].year, papers[0].pdf_urls), ("A title", 2024, ["https://arxiv.org/pdf/2401.1"]))

    def test_choice_drops_irrelevant_and_keeps_room_for_recent(self):
        year = date.today().year
        papers = [Paper(title=f"old{i}", year=2015, citations=1000) for i in range(6)]
        papers += [Paper(title="new", year=year, citations=0), Paper(title="off", year=year, citations=9999)]
        chosen = choose(papers, {**{i: 2 for i in range(7)}, 7: 0}, 3)
        self.assertEqual(len(chosen), 3)
        self.assertIn("new", [p.title for p in chosen])
        self.assertNotIn("off", [p.title for p in chosen])


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.o = Orchestrator.__new__(Orchestrator)
        self.o.papers = [Paper(title="One {{ 7*7 }} {% endraw %}", year=2020, url="https://a.org"),
                         Paper(title="Two <img src=x>", year=2024, url="https://b.org")]
        self.o.removed = 0
        self.o.fact_checker = MagicMock()
        self.o.fact_checker.check.side_effect = lambda claims, papers: [("FALSE" not in t, "") for t, _ in claims]

    def test_unsupported_points_dropped_and_report_renders(self):
        field = FieldMap(themes=[Theme(name="T", papers=[1, 2, 9], stage="active", focus=point("F", 1), reason="R")],
                         settled=[point("Both agree", 1, 2), point("Only one", 1), point("FALSE", 1, 2), point("Bad id", 7)],
                         disagreements=[])
        gaps = GapReview(pending=[OpenQuestion(gap=point("Gap", 2), why_open="w", next_step="n")], strengths=[], weaknesses=[])

        def clue(title, *evidence):
            return HiddenClue(title=title, evidence=list(evidence), inference="i", why_it_matters="m", how_to_test="t", search_query="q")
        clues = self.o._check_analysis(field, gaps, [clue("Good", point("a", 1), point("b", 2)),
                                                     clue("One paper", point("a", 1), point("b", 1)),
                                                     clue("Unsupported", point("a", 1), point("FALSE b", 2))])
        self.assertEqual([p.text for p in field.settled], ["Both agree"])
        self.assertEqual([c.title for c in clues], ["Good"])
        self.assertEqual(field.themes[0].papers, [1, 2])
        self.assertEqual(self.o.removed, 3)

        story = Narrative(short_answer="S [1].", simple_explanation="E", deeper_explanation="D",
                          reading_path=[ReadingStep(paper=1, why="w")])
        text = report.build(ResearchRequest(topic="T"), self.o.papers, 9, ["q"], field, gaps, clues, story, 3)
        self.assertNotIn("<img", text)
        with tempfile.TemporaryDirectory() as folder:
            report.save(text, pathlib.Path(folder), pathlib.Path(report.__file__).parent / "style.css")
            self.assertTrue((pathlib.Path(folder) / "report.pdf").read_bytes().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()

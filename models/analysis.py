from typing import List, Literal

from pydantic import BaseModel, Field


class ResearchRequest(BaseModel):
    topic: str
    level: Literal["new", "some", "expert"] = "expert"
    known: str = ""
    max_papers: int = 25

    def as_prompt(self) -> str:
        reader = {"new": "new to this topic", "some": "knows the basics of this topic",
                  "expert": "already an expert in this topic, so wants depth, not basics"}[self.level]
        text = f"Topic: {self.topic}\nReader: a researcher who is {reader}."
        return text + (f"\nWhat the reader already knows or wants: {self.known}" if self.known else "")


class SearchPlan(BaseModel):
    queries: List[str] = Field(description="5 short keyword searches, each on a different side of the topic")


class Screening(BaseModel):
    number: int
    relevance: int = Field(description="0 off topic, 1 loosely related, 2 relevant, 3 central to the topic")


class ScreeningResult(BaseModel):
    papers: List[Screening]


class Point(BaseModel):
    text: str = Field(description="One or two plain sentences. Do not put paper numbers in the text")
    papers: List[int] = Field(description="Numbers of the papers that directly support this")


class Theme(BaseModel):
    name: str
    papers: List[int] = Field(description="Numbers of all papers that work on this")
    stage: Literal["well studied", "active", "early"]
    focus: Point = Field(description="What researchers are doing here")
    reason: str = Field(description="Why attention goes here: what makes it important, easy, fundable or urgent")


class FieldMap(BaseModel):
    themes: List[Theme] = Field(description="3 to 6 themes")
    settled: List[Point] = Field(description="3 to 6 things several papers agree on")
    disagreements: List[Point] = Field(description="Conflicts between papers, with the likely reason for each. Empty if there are none")


class OpenQuestion(BaseModel):
    gap: Point = Field(description="What is not yet known or done, and the sign of it in the papers")
    why_open: str = Field(description="Why it is still open")
    next_step: str = Field(description="A concrete study or experiment that would make progress")


class GapReview(BaseModel):
    pending: List[OpenQuestion] = Field(description="4 to 7 open questions, most important first")
    strengths: List[Point] = Field(description="2 to 5 things this body of work does well")
    weaknesses: List[Point] = Field(description="3 to 5 weak points across this body of work")


class HiddenClue(BaseModel):
    title: str
    evidence: List[Point] = Field(description="2 to 4 facts from at least two different papers")
    inference: str = Field(description="What these facts suggest when put together, and the reasoning")
    why_it_matters: str
    how_to_test: str = Field(description="A concrete test, including the result that would prove the idea wrong")
    search_query: str = Field(description="4 to 7 keywords to find out whether someone has already studied this")
    # Filled in by the novelty check, not by the analyst.
    novelty: str = ""
    novelty_note: str = ""


class HiddenClues(BaseModel):
    clues: List[HiddenClue] = Field(description="3 to 5 clues, strongest first")


class NoveltyVerdict(BaseModel):
    status: Literal["already studied", "partly studied", "not found"]
    note: str = Field(description="One or two sentences naming the closest paper found and what it leaves open")


class ReadingStep(BaseModel):
    paper: int
    why: str = Field(description="One sentence: what the reader gets from it")


class Narrative(BaseModel):
    short_answer: str = Field(description="3 to 5 sentences: the state of the topic and the most important thing to know")
    simple_explanation: str = Field(description="200 to 350 words for someone new to the topic")
    deeper_explanation: str = Field(description="400 to 700 words for the reader described, at their level")
    reading_path: List[ReadingStep] = Field(description="5 to 7 papers, in the order to read them")


class ClaimVerdict(BaseModel):
    claim_number: int
    supported: bool
    notes: str


class ClaimVerdicts(BaseModel):
    verdicts: List[ClaimVerdict] = Field(description="Exactly one verdict per claim")

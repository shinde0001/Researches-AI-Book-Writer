"""Evidence rules enforced in code, so they do not depend on an LLM following a prompt."""
import re
import unicodedata
from typing import Dict, List, Set

_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])(?:[\"'”’)]*)((?:\s*\[\d+(?:\s*,\s*\d+)*\])*)\s+(?=[^\s\[])")
_ABBREVIATION = re.compile(r"(?:\b(?:Dr|Mr|Mrs|Ms|No|vs|approx|etc|Fig|Eq|al|cf)|\b(?:[A-Za-z]\.)+[A-Za-z])\.$")
# Years, percentages, decimals, large numbers. Small counts like "3 steps" are left alone.
_FIGURE = re.compile(r"\d+(?:\.\d+)?\s*(?:%|per\s?cent|thousand|million|billion|trillion)|\d+\.\d+|\d[\d,]*\d{2}", re.IGNORECASE)
_MIN_QUOTE_CHARS = 25


def quote_in_text(quote: str, text: str) -> bool:
    """True if the quote really is in the text. Ignores case, punctuation and PDF line breaks inside words."""
    def letters(s):
        return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).lower())
    quote = letters(quote)
    return len(quote) >= _MIN_QUOTE_CHARS and quote in letters(text)


def cited_ids(text: str) -> Set[int]:
    return {int(n) for group in _CITATION.findall(text) for n in group.split(",")}


def split_sentences(paragraph: str) -> List[str]:
    """Split into sentences, keeping a citation placed after the full stop with its sentence."""
    sentences, start = [], 0
    for match in _SENTENCE_BREAK.finditer(paragraph):
        if not match.group(1) and _ABBREVIATION.search(paragraph[start:match.start()]):
            continue
        sentences.append(paragraph[start:match.end()].strip())
        start = match.end()
    sentences.append(paragraph[start:].strip())
    return [s for s in sentences if s]


def all_sentences(content: str) -> List[str]:
    return [s for line in content.splitlines() for s in split_sentences(line)]


def find_problems(content: str, paper_count: int) -> Dict[str, str]:
    """Map each sentence that breaks a citation rule to the reason."""
    problems = {}
    for sentence in all_sentences(content):
        ids = cited_ids(sentence)
        unknown = sorted(i for i in ids if not 1 <= i <= paper_count)
        if unknown:
            problems[sentence] = f"cites {unknown}, which does not exist"
        elif not ids and _FIGURE.search(sentence):
            problems[sentence] = "states a figure or date without a citation"
    return problems


def remove_sentences(content: str, bad: Set[str]) -> str:
    """Drop the given sentences and any paragraph left empty."""
    lines = []
    for line in content.splitlines():
        sentences = split_sentences(line)
        kept = [s for s in sentences if s not in bad]
        if sentences and not kept:
            continue
        lines.append(" ".join(kept) if len(kept) != len(sentences) else line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()

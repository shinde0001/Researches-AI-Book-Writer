"""Finds papers in OpenAlex and arXiv. Both are free and need no key."""
import logging
import re
import time
import xml.etree.ElementTree as ET
from datetime import date
from typing import Dict, List

import requests

from config import OPENALEX_API_KEY, RECENT_YEARS
from models.paper import Paper

logger = logging.getLogger(__name__)

_HEADERS = {"User-Agent": "research-assistant/1.0"}
_FIELDS = ("doi,id,title,publication_year,cited_by_count,abstract_inverted_index,"
           "authorships,primary_location,locations,is_retracted")
_ATOM = {"a": "http://www.w3.org/2005/Atom"}
_STOPWORDS = set("a an and are as at by for from how in is of on or the to what which with".split())
_last_arxiv_call = 0.0


def _get(url: str, params: dict, attempts: int = 3) -> requests.Response:
    for attempt in range(attempts):
        try:
            response = requests.get(url, params=params, headers=_HEADERS, timeout=40)
            if response.status_code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                response.raise_for_status()
                return response
        except (requests.ConnectionError, requests.Timeout):
            if attempt == attempts - 1:
                raise
        time.sleep(3 * 2 ** attempt)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text or "")).strip()


def _abstract(inverted_index: dict) -> str:
    """OpenAlex stores abstracts as {word: [positions]}."""
    words = sorted((position, word) for word, positions in (inverted_index or {}).items() for position in positions)
    return _clean(" ".join(word for _, word in words))


def search_openalex(query: str, limit: int, recent_only: bool = False, reviews_only: bool = False) -> List[Paper]:
    filters = ["has_abstract:true"]
    if recent_only:
        filters.append(f"from_publication_date:{date.today().year - RECENT_YEARS + 1}-01-01")
    if reviews_only:
        filters.append("type:review")
    params = {"search": query, "per-page": limit, "select": _FIELDS, "filter": ",".join(filters)}
    if OPENALEX_API_KEY:
        params["api_key"] = OPENALEX_API_KEY
    try:
        works = _get("https://api.openalex.org/works", params).json().get("results", [])
    except (requests.RequestException, ValueError) as e:
        # The exception text can hold the request URL, and with it the key.
        status = getattr(getattr(e, "response", None), "status_code", type(e).__name__)
        logger.warning(f"OpenAlex search failed ({status}). 429 means too many searches, either just now or today.")
        return []
    return [_from_openalex(w) for w in works if w.get("title") and not w.get("is_retracted")]


def _from_openalex(work: dict) -> Paper:
    primary = work.get("primary_location") or {}
    pdfs = [l["pdf_url"] for l in work.get("locations") or [] if l.get("pdf_url")]
    return Paper(
        title=_clean(work["title"]),
        year=work.get("publication_year"),
        authors=[a["author"]["display_name"] for a in work.get("authorships") or [] if (a.get("author") or {}).get("display_name")],
        venue=(primary.get("source") or {}).get("display_name") or "",
        abstract=_abstract(work.get("abstract_inverted_index")),
        citations=work.get("cited_by_count"),
        url=work.get("doi") or primary.get("landing_page_url") or work["id"],
        # arXiv copies first: they always download, publishers often refuse.
        pdf_urls=sorted(dict.fromkeys(pdfs), key=lambda u: "arxiv.org" not in u),
    )


def search_arxiv(query: str, limit: int) -> List[Paper]:
    global _last_arxiv_call
    words = [w for w in re.findall(r"\w+", query.lower()) if w not in _STOPWORDS][:4]
    if not words:
        return []
    time.sleep(max(0.0, _last_arxiv_call + 3 - time.monotonic()))  # arXiv asks for 3 seconds between calls
    try:
        response = _get("https://export.arxiv.org/api/query", {
            "search_query": " AND ".join(f"all:{w}" for w in words), "max_results": limit, "sortBy": "relevance"})
        return parse_arxiv(response.content)
    except (requests.RequestException, ET.ParseError) as e:
        logger.warning(f"arXiv search failed: {e}")
        return []
    finally:
        _last_arxiv_call = time.monotonic()


def parse_arxiv(xml: bytes) -> List[Paper]:
    papers = []
    for entry in ET.fromstring(xml).findall("a:entry", _ATOM):
        link = re.sub(r"v\d+$", "", entry.findtext("a:id", "", _ATOM)).replace("http://", "https://")
        if "/abs/" not in link:
            continue
        papers.append(Paper(
            title=_clean(entry.findtext("a:title", "", _ATOM)),
            year=int(entry.findtext("a:published", "0", _ATOM)[:4]) or None,
            authors=[_clean(n.text) for n in entry.findall("a:author/a:name", _ATOM)],
            venue="arXiv",
            abstract=_clean(entry.findtext("a:summary", "", _ATOM)),
            url=link,
            pdf_urls=[link.replace("/abs/", "/pdf/")],
        ))
    return papers


def merge(papers: List[Paper]) -> List[Paper]:
    """Combine copies of the same paper, matched by title."""
    merged: Dict[str, Paper] = {}
    for paper in papers:
        key = re.sub(r"\W+", "", paper.title.lower())
        if not key or not paper.abstract:
            continue
        if key not in merged:
            merged[key] = paper.model_copy(deep=True)
            continue
        kept = merged[key]
        urls = dict.fromkeys(kept.pdf_urls + paper.pdf_urls)
        kept.pdf_urls = sorted(urls, key=lambda u: "arxiv.org" not in u)
        if paper.citations is not None:
            kept.citations = max(kept.citations or 0, paper.citations)
        if len(paper.abstract) > len(kept.abstract):
            kept.abstract = paper.abstract
    return list(merged.values())

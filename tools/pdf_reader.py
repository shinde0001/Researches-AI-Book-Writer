import io
import logging
import time

import requests
from pypdf import PdfReader

from config import MAX_PAPER_CHARS, MAX_PDF_PAGES

logger = logging.getLogger(__name__)
logging.getLogger("pypdf").setLevel(logging.ERROR)

_MAX_BYTES = 30_000_000
_MAX_SECONDS = 90
_MIN_CHARS = 3000  # less than this is a cover page or a scan, not a paper


def read_pdf(url: str) -> str:
    """Download a PDF and return its text, or an empty string if that is not possible."""
    try:
        deadline = time.monotonic() + _MAX_SECONDS
        with requests.get(url, headers={"User-Agent": "research-assistant/1.0"}, timeout=30, stream=True) as response:
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_content(65536):
                data += chunk
                if len(data) > _MAX_BYTES or time.monotonic() > deadline:
                    raise ValueError("file too large or too slow")
        if b"%PDF-" not in data[:1024]:
            raise ValueError("not a PDF")
        pages = PdfReader(io.BytesIO(bytes(data))).pages[:MAX_PDF_PAGES]
        text = "\n".join(page.extract_text() or "" for page in pages)
        # Broken characters from some PDFs cannot be sent to the API.
        text = text.encode("utf-8", "ignore").decode("utf-8").replace("\x00", "")
        if len(text) < _MIN_CHARS:
            raise ValueError("no readable text")
        return text[:MAX_PAPER_CHARS]
    except Exception as e:
        logger.info(f"Could not read {url}: {e}")
        return ""

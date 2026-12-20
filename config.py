import os

import dotenv

dotenv.load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
# Smallest gap between Gemini calls. Raise it if you see 429 errors.
MIN_DELAY_SECONDS = float(os.environ.get("GEMINI_MIN_DELAY_SECONDS", "4"))
# Optional. OpenAlex works without a key, with a smaller daily allowance.
OPENALEX_API_KEY = os.environ.get("OPENALEX_API_KEY", "")

DEFAULT_PAPERS = 25       # papers read per report
MIN_PAPERS = 5            # with fewer relevant papers than this, no report is written
RECENT_YEARS = 2          # what counts as recent
MAX_PAPER_CHARS = 120000  # text read per paper
MAX_PDF_PAGES = 50
READERS = 4               # papers read at the same time

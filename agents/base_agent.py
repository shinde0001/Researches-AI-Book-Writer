import logging
import os
import threading
import time
from typing import Optional, Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from config import MIN_DELAY_SECONDS, MODEL_NAME

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=BaseModel)

_PROMPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'prompts')
_rate_lock = threading.Lock()
_next_call_time = 0.0


def _wait_for_turn():
    """Keep calls from all agents and threads at least MIN_DELAY_SECONDS apart."""
    global _next_call_time
    with _rate_lock:
        turn = max(time.monotonic(), _next_call_time)
        _next_call_time = turn + MIN_DELAY_SECONDS
    time.sleep(max(0.0, turn - time.monotonic()))


class BaseAgent:
    """Handles Gemini calls. Every answer is forced into a Pydantic schema."""

    def __init__(self, temperature: float):
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set. Add it to the .env file.")
        self.client = genai.Client(api_key=api_key)
        self.temperature = temperature

    def ask(self, prompt_name: str, prompt: str, schema: Type[T], max_retries: int = 4) -> Optional[T]:
        """Returns None if the model gives no valid answer after all retries."""
        with open(os.path.join(_PROMPTS, f"{prompt_name}.txt"), encoding="utf-8") as f:
            system_instruction = f.read()
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            system_instruction=system_instruction,
            temperature=self.temperature,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        for attempt in range(max_retries):
            try:
                _wait_for_turn()
                response = self.client.models.generate_content(model=MODEL_NAME, contents=prompt, config=config)
                return schema.model_validate_json(response.text)
            except Exception as e:
                logger.warning(f"{prompt_name}: call failed (attempt {attempt + 1}/{max_retries}): {str(e)[:300]}")
                if attempt < max_retries - 1:
                    time.sleep(10 * 2 ** attempt)
        return None

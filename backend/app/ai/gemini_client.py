import json
import logging
from typing import Any, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class GeminiClient:
    """
    Wrapper around the Google Gemini API (google-genai).
    When GEMINI_API_KEY is not configured, returns None so callers explicitly
    use and label their development-mode fallback (`ai_provider: "dev_fallback"`).
    """

    def __init__(self):
        self.settings = get_settings()
        self._client = None
        if self.settings.has_gemini:
            try:
                from google import genai

                self._client = genai.Client(api_key=self.settings.GEMINI_API_KEY)
            except Exception as exc:
                logger.warning("Failed to initialize Gemini client: %s", exc)
                self._client = None

    @property
    def is_available(self) -> bool:
        return self._client is not None

    def generate_json(self, prompt: str, image_bytes: Optional[bytes] = None) -> Optional[dict[str, Any]]:
        if not self._client:
            return None
        try:
            from google.genai import types

            contents: list[Any] = [prompt]
            if image_bytes:
                contents.append(
                    types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
                )
            response = self._client.models.generate_content(
                model=self.settings.GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            text = (response.text or "").strip()
            if not text:
                return None
            return json.loads(text)
        except Exception as exc:
            logger.warning("Gemini API call failed, falling back to local engine: %s", exc)
            return None

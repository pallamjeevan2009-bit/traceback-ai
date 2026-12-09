import html
import re
from typing import Optional


PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
ID_NUM_RE = re.compile(r"\b(?:\d{4}[\s-]?){2,4}\d{2,4}\b")


def sanitize_text(value: Optional[str]) -> str:
    if not value:
        return ""
    cleaned = html.escape(value.strip(), quote=False)
    return re.sub(r"\s+", " ", cleaned)


def redact_pii(text: Optional[str]) -> str:
    """Redact phone numbers, email addresses, and long ID numbers from public text."""
    if not text:
        return ""
    redacted = EMAIL_RE.sub("[REDACTED-EMAIL]", text)
    redacted = PHONE_RE.sub("[REDACTED-PHONE]", redacted)
    redacted = ID_NUM_RE.sub("[REDACTED-ID]", redacted)
    return redacted

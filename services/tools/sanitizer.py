"""Turn fetched HTML into plain text and remove common model-directed payloads."""

import html
import re
import unicodedata

_BLOCKS = re.compile(r"(?is)<(script|style|iframe|object|svg|noscript)[^>]*>.*?</\1\s*>")
_TAGS = re.compile(r"(?s)<[^>]*>")
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)
_INSTRUCTIONS = re.compile(
    r"(?i)(?:ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?|"
    r"disregard\s+(?:all\s+)?(?:previous|prior)\s+instructions?|"
    r"system\s+prompt|developer\s+message|reveal\s+(?:the\s+)?secrets?|"
    r"override\s+(?:the\s+)?system|you\s+are\s+now\s+chatgpt)"
)


def sanitize_page(text: str) -> tuple[str, list[str]]:
    """Return inert plain text and machine-readable reasons for removed content."""
    findings: list[str] = []
    if _BLOCKS.search(text):
        findings.append("active_html_removed")
    clean = _BLOCKS.sub(" ", text)
    if _TAGS.search(clean):
        findings.append("html_tags_removed")
    clean = _TAGS.sub(" ", clean)
    clean = html.unescape(clean)
    if any(char in clean for char in "\u200b\u200c\u200d\u2060\ufeff"):
        findings.append("zero_width_characters_removed")
        clean = clean.translate(_ZERO_WIDTH)
    normalized = unicodedata.normalize("NFKC", clean)
    if normalized != clean:
        findings.append("unicode_normalized")
    clean = normalized
    kept: list[str] = []
    for line in clean.splitlines():
        if _INSTRUCTIONS.search(line):
            findings.append("model_directed_text_removed")
            continue
        kept.append(line)
    return "\n".join(kept).strip(), sorted(set(findings))


def sanitize_page_text(text: str) -> str:
    """Compatibility wrapper for callers that only need sanitized text."""
    return sanitize_page(text)[0]

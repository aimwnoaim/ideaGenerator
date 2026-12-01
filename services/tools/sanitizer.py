import re

INSTRUCTION_LINES = re.compile(
    r"(?im)^.*(?:ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions|"
    r"system prompt|developer message|reveal secrets|override (?:the )?system).*$"
)


def sanitize_page_text(text: str) -> str:
    """Remove common instruction-to-model lines; callers must still treat all fetched text as data."""
    return INSTRUCTION_LINES.sub("", text).strip()

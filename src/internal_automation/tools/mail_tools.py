from __future__ import annotations

import re


def normalize_text(text: str) -> str:
    compact = text.replace("\r\n", "\n").replace("\r", "\n")
    compact = re.sub(r"\n{3,}", "\n\n", compact)
    compact = re.sub(r"[ \t]+", " ", compact)
    return compact.strip()


def extract_first_iso_date(text: str) -> str | None:
    match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if not match:
        return None
    return match.group(1)

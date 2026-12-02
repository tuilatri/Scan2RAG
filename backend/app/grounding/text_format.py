"""Force grounded answers into clean plain text.

The local 1.5B model emits Markdown (`**Kết luận:**`, `- bullet`) even when
the prompt asks otherwise; this is the hard post-processing guard.
"""

from __future__ import annotations

import re

_PLACEHOLDER_RE = re.compile(
    r"\[\s*(?:Tên văn bản|Ten van ban)[^\]]*\]", re.IGNORECASE
)

_MARKDOWN_ARTIFACTS = (
    (re.compile(r"\*\*(.*?)\*\*", re.DOTALL), r"\1"),
    (re.compile(r"__(.*?)__", re.DOTALL), r"\1"),
    (re.compile(r"\*(.*?)\*", re.DOTALL), r"\1"),
    (re.compile(r"`([^`]*)`"), r"\1"),
    (re.compile(r"^\s{0,3}#{1,6}\s*", re.MULTILINE), ""),
    (re.compile(r"^\s{0,3}>\s?", re.MULTILINE), ""),
    (re.compile(r"^\s{0,3}[-*+]\s+", re.MULTILINE), ""),
    (re.compile(r"^\s{0,3}\d+[.)]\s+", re.MULTILINE), ""),
    (re.compile(r"\|\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+"), " "),
    (re.compile(r"[ \t]{2,}"), " "),
)


def to_plain_text(answer: str) -> str:
    text = str(answer or "")
    text = _PLACEHOLDER_RE.sub("không đủ dữ liệu trong corpus", text)
    for pattern, replacement in _MARKDOWN_ARTIFACTS:
        text = pattern.sub(replacement, text)

    lines = []
    for line in text.splitlines():
        cleaned = line.replace("|", " ").strip()
        cleaned = re.sub(r"\s{2,}", " ", cleaned)
        cleaned = re.sub(r"\.{4,}", "...", cleaned)
        cleaned = re.sub(r"\u2026", "...", cleaned)
        lines.append(cleaned)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text

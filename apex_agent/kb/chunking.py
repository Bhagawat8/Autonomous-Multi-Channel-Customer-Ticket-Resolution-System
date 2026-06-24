from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class KBChunk:
    chunk_id: str
    title: str
    text: str


_HEADER_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)


def chunk_markdown(md: str, source: str = "knowledge-base.md") -> list[KBChunk]:
    """Split Apex KB on level-2 headings for stable citations."""
    parts = _HEADER_RE.split(md)
    # parts[0] is preamble before first ##; rest: title, body, title, body...
    chunks: list[KBChunk] = []
    preamble = parts[0].strip()
    if preamble:
        chunks.append(
            KBChunk(chunk_id=f"{source}#preamble", title="Overview", text=preamble)
        )
    rest = parts[1:]
    for i in range(0, len(rest), 2):
        title = rest[i].strip()
        body = rest[i + 1].strip() if i + 1 < len(rest) else ""
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        chunk_id = f"{source}#{slug or 'section'}-{i // 2 + 1}"
        chunks.append(KBChunk(chunk_id=chunk_id, title=title, text=f"## {title}\n\n{body}".strip()))
    return chunks

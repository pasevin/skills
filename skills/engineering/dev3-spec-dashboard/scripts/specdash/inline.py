"""A minimal, escaping markdown-to-HTML converter for short spec text.

Only what specs use in prose: code spans, bold, italics, links (kept as text,
since their targets are repo paths the page can't open), paragraphs and
bullet lists. Everything else is shown as escaped text.
"""

from __future__ import annotations

import html
import re
from typing import List

_CODE_SPAN = re.compile(r"(`[^`]+`)")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_STAR = re.compile(r"(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])")
_ITALIC_UNDERSCORE = re.compile(r"(?<![\w_])_(?![\s_])(.+?)(?<![\s_])_(?![\w_])")
_BULLET = re.compile(r"^\s*[-*]\s+")


def escape(text: str) -> str:
    return html.escape(text, quote=True)


def inline_html(text: str) -> str:
    """Escape `text` and apply inline formatting outside code spans."""
    parts = []
    for part in _CODE_SPAN.split(text):
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            parts.append(f"<code>{escape(part[1:-1])}</code>")
            continue
        formatted = escape(part)
        formatted = _LINK.sub(r"\1", formatted)
        formatted = _BOLD.sub(r"<strong>\1</strong>", formatted)
        formatted = _ITALIC_STAR.sub(r"<em>\1</em>", formatted)
        formatted = _ITALIC_UNDERSCORE.sub(r"<em>\1</em>", formatted)
        parts.append(formatted)
    return "".join(parts)


def blocks_html(text: str) -> str:
    """Paragraphs and flat bullet lists. Indented lines continue the item above."""
    output: List[str] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [line for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        if _BULLET.match(lines[0]):
            items: List[str] = []
            for line in lines:
                if _BULLET.match(line) and not line.startswith(("    ", "\t\t")):
                    items.append(_BULLET.sub("", line))
                elif items:
                    items[-1] += " " + line.strip()
            output.append("<ul>" + "".join(f"<li>{inline_html(item)}</li>" for item in items) + "</ul>")
        else:
            output.append(f"<p>{inline_html(' '.join(line.strip() for line in lines))}</p>")
    return "\n".join(output)

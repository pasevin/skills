"""Small, tolerant readers for the markdown shapes a spec uses.

Specs are written by people and agents, so every reader here returns an empty
value instead of raising when a shape is missing or malformed.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

_SECTION_MARKER = re.compile(r"\s*_\((mandatory|optional)\)_\s*$", re.IGNORECASE)
_FIELD_LINE = re.compile(r"^\s*[-*]\s+\*\*(.+?):?\*\*:?\s*(.*)$")


def collapse(text: str) -> str:
    """Join wrapped lines into one line with single spaces."""
    return re.sub(r"\s+", " ", text).strip()


def split_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    """Return the YAML frontmatter's top-level scalar keys and the body after it."""
    if not text.startswith("---"):
        return {}, text
    lines = text.split("\n")
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            break
    else:
        return {}, text
    values: Dict[str, str] = {}
    for line in lines[1:end]:
        match = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if match and match.group(2).strip():
            values[match.group(1)] = match.group(2).strip().strip("'\"")
    return values, "\n".join(lines[end + 1:])


def split_sections(text: str, level: int) -> List[Tuple[str, str]]:
    """Split text at headings of exactly `level` hashes, ignoring fenced code.

    Returns (heading, content) pairs in document order. Text before the first
    heading is returned under an empty heading.
    """
    marker = "#" * level + " "
    sections: List[Tuple[str, List[str]]] = [("", [])]
    in_fence = False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        if not in_fence and line.startswith(marker):
            heading = _SECTION_MARKER.sub("", line[len(marker):]).strip()
            sections.append((heading, []))
        else:
            sections[-1][1].append(line)
    return [(heading, "\n".join(body)) for heading, body in sections]


def find_section(sections: List[Tuple[str, str]], prefix: str) -> str:
    """Content of the first section whose heading starts with `prefix` (case-insensitive)."""
    wanted = prefix.lower()
    for heading, content in sections:
        if heading.lower().startswith(wanted):
            return content
    return ""


def bold_fields(text: str) -> Dict[str, str]:
    """Read `- **Label:** value` list items, joining indented continuation lines."""
    fields: Dict[str, str] = {}
    current = None
    for line in text.split("\n"):
        match = _FIELD_LINE.match(line)
        if match:
            current = match.group(1).strip()
            fields[current] = match.group(2).strip()
        elif current and line.startswith(("  ", "\t")) and line.strip():
            fields[current] += " " + line.strip()
        else:
            current = None
    return {label: collapse(value) for label, value in fields.items()}


def bold_block(text: str, label: str) -> str:
    """Text from `**Label:**` to the next blank line, with line breaks kept."""
    pattern = re.compile(r"^\*\*" + re.escape(label) + r":?\*\*:?[ \t]*", re.IGNORECASE | re.MULTILINE)
    match = pattern.search(text)
    if not match:
        return ""
    rest = text[match.end():]
    block = re.split(r"\n\s*\n", rest, maxsplit=1)[0]
    return block.strip()


def first_paragraph(text: str) -> str:
    """The first non-empty paragraph that is not a heading, rule or bold label."""
    for paragraph in re.split(r"\n\s*\n", text):
        stripped = paragraph.strip()
        if not stripped or stripped.startswith(("#", "---", "**", "|", "```")):
            continue
        return collapse(stripped)
    return ""


def unwrap_emphasis(text: str) -> str:
    """Drop one pair of `*…*` or `_…_` wrapping the whole text."""
    text = text.strip()
    for mark in ("*", "_"):
        if len(text) > 1 and text.startswith(mark) and text.endswith(mark):
            return text[1:-1].strip()
    return text


def first_table(text: str) -> Tuple[List[str], List[List[str]]]:
    """Header and body rows of the first pipe table in `text`."""
    rows: List[List[str]] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("|"):
            rows.append([cell.strip() for cell in stripped.strip("|").split("|")])
        elif rows:
            break
    if len(rows) < 2:
        return [], []
    body = [row for row in rows[1:] if not all(re.fullmatch(r":?-+:?", cell) for cell in row if cell)]
    return rows[0], body


def strip_parentheses(text: str) -> str:
    """Remove parenthesised asides, including nested ones."""
    result = []
    depth = 0
    for char in text:
        if char == "(":
            depth += 1
        elif char == ")" and depth:
            depth -= 1
        elif depth == 0:
            result.append(char)
    return "".join(result)


def first_sentence(text: str) -> str:
    """Text up to the first full stop outside parentheses, or `;`, or the end."""
    depth = 0
    for index, char in enumerate(text):
        if char == "(":
            depth += 1
        elif char == ")" and depth:
            depth -= 1
        elif depth == 0 and char == ";":
            return text[:index].strip()
        elif depth == 0 and char == "." and (index + 1 == len(text) or text[index + 1].isspace()):
            return text[:index].strip()
    return text.strip()

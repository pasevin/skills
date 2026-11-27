"""Turn a Dev3-style `00-specify.md` into a `Spec`.

The reader is tolerant: a section that is missing or shaped differently yields
an empty value, so a half-written or older spec still renders.
"""

from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Optional, Tuple

from . import markdown as md
from .model import (
    DONE,
    IN_PROGRESS,
    KNOWN_STATUSES,
    NOT_STARTED,
    OTHER,
    SKIPPED,
    UNKNOWN,
    Cell,
    Matrix,
    MatrixRow,
    Spec,
    Story,
    SubFeature,
    Wave,
)

_SF_ID = re.compile(r"\bSF-\d+\b")
_SF_MEMBER = re.compile(r"\bSF-\d+\b(?![’']s)")
_US_ID = re.compile(r"\bUS-\d+\b")
_WAVE_START = re.compile(r"\bWave\s+(\d+)\b([^:\n]{0,40}):")
_NOTE_SEPARATOR = re.compile(r"\s+[—–]\s+")


def parse_spec(text: str, source_name: str) -> Spec:
    """Parse spec markdown. `source_name` is only shown on the page."""
    text = text.replace("\r\n", "\n")
    frontmatter, body = md.split_frontmatter(text)
    sections = md.split_sections(body, 2)
    build_status = md.find_section(sections, "Build Status")
    return Spec(
        title=_title(body, frontmatter, source_name),
        source_name=source_name,
        frontmatter=frontmatter,
        summary=md.find_section(sections, "Summary").strip(),
        stories=_stories(md.find_section(sections, "User Stories")),
        subfeatures=_subfeatures(md.find_section(sections, "Sub-Features")),
        waves=parse_waves(md.bold_block(md.find_section(sections, "Recommended Build Order"), "Waves")),
        matrix=_matrix(build_status),
        last_update=_status_line(build_status, body, "Last update"),
        currently=_status_line(build_status, body, "Currently"),
        revision_count=_revision_count(md.find_section(sections, "Plan Revisions")),
        content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
    )


def _title(body: str, frontmatter: Dict[str, str], source_name: str) -> str:
    for line in body.split("\n"):
        if line.startswith("# "):
            parts = _NOTE_SEPARATOR.split(line[2:].strip())
            if len(parts) > 1 and "specification" in parts[-1].lower():
                parts = parts[:-1]
            return " — ".join(parts)
    return frontmatter.get("project") or source_name


def _split_note(heading: str) -> Tuple[str, str]:
    """`Name — added in Plan Revision 2` → (`Name`, `added in Plan Revision 2`)."""
    parts = _NOTE_SEPARATOR.split(heading, maxsplit=1)
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


def _italic_note(content: str) -> str:
    """A standalone italic line such as `*Added by Plan revision 1.*`."""
    for line in content.split("\n"):
        stripped = line.strip()
        if stripped.startswith("**"):
            break
        if len(stripped) > 2 and stripped[0] in "*_" and stripped[-1] == stripped[0]:
            return md.unwrap_emphasis(stripped)
    return ""


def _stories(section: str) -> List[Story]:
    stories = []
    for heading, content in md.split_sections(section, 3):
        match = re.match(r"^(US-\d+)\s*:\s*(.*)$", heading)
        if not match:
            continue
        rest = match.group(2)
        priority_match = re.search(r"\(Priority:\s*([^)]+)\)", rest)
        if priority_match:
            title = rest[:priority_match.start()].strip()
            note = rest[priority_match.end():].strip(" —–")
        else:
            title, note = _split_note(rest)
        stories.append(Story(
            id=match.group(1),
            title=title,
            priority=priority_match.group(1).strip() if priority_match else "",
            narrative=md.first_paragraph(content),
            note=note,
            subfeatures=list(dict.fromkeys(_SF_ID.findall(md.strip_parentheses(md.bold_block(content, "Sub-features needed"))))),
        ))
    return stories


def _ids_in_first_clause(value: str, pattern: re.Pattern) -> List[str]:
    """IDs named before the first sentence ends, ignoring parenthesised asides."""
    clause = md.strip_parentheses(md.first_sentence(value))
    return list(dict.fromkeys(pattern.findall(clause)))


def _subfeatures(section: str) -> List[SubFeature]:
    subfeatures = []
    for heading, content in md.split_sections(section, 3):
        match = re.match(r"^(SF-\d+)\s*:?\s*(.*)$", heading)
        if not match:
            continue
        name, note = _split_note(match.group(2))
        fields = {label.lower(): value for label, value in md.bold_fields(content).items()}
        stakes_match = re.match(r"^(Low|Medium|High)\b[\s—–:-]*(.*)$", fields.get("stakes", ""), re.IGNORECASE)
        depends_text = fields.get("depends on", "")
        depends = [] if re.match(r"^`?none\b", depends_text, re.IGNORECASE) else _ids_in_first_clause(depends_text, _SF_ID)
        subfeatures.append(SubFeature(
            id=match.group(1),
            name=name,
            purpose=md.collapse(md.bold_block(content, "Purpose")),
            language=fields.get("language", ""),
            work_type=fields.get("work-type", ""),
            stakes=stakes_match.group(1).capitalize() if stakes_match else "",
            stakes_note=stakes_match.group(2) if stakes_match else "",
            delivers=_ids_in_first_clause(fields.get("delivers user story", ""), _US_ID),
            depends_on=[sf for sf in depends if sf != match.group(1)],
            depends_text=depends_text,
            note=note or _italic_note(content),
        ))
    return subfeatures


def parse_waves(block: str) -> List[Wave]:
    """Read `Wave N: SF-1, SF-2 (aside). Wave N+1: …` in inline or list form.

    A wave's text ends at its first sentence; its members are the SF IDs in
    that text outside parentheses and not possessive (`SF-4's Research` is a
    stage of SF-4, not SF-4 itself).
    """
    starts = list(_WAVE_START.finditer(block))
    waves = []
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(block)
        segment = md.collapse(block[match.end():end]).rstrip("-* ").strip()
        text = md.first_sentence(segment)
        qualifier = md.collapse(match.group(2))
        label = f"Wave {match.group(1)}" + (f" {qualifier}" if qualifier else "")
        members = list(dict.fromkeys(_SF_MEMBER.findall(md.strip_parentheses(text))))
        waves.append(Wave(label=label, members=members, text=text))
    return waves


_STANDARD_MARK = re.compile(r"^(✅|⏳|⏸\ufe0f?|n/?a)$", re.IGNORECASE)


def parse_legend(block: str) -> Dict[str, str]:
    """Extra markers a spec defines in its own legend, e.g. `🚫 withdrawn`.

    The standard four (✅ ⏳ ⏸️ n/a) are left out: the page names them itself.
    """
    markers: Dict[str, str] = {}
    for entry in re.split(r"\s+·\s+", md.collapse(block)):
        parts = entry.strip().split(None, 1)
        if len(parts) < 2:
            continue
        marker = parts[0].strip("`*")
        if not marker or _STANDARD_MARK.match(marker):
            continue
        label = re.split(r"\s+[—–]\s+", parts[1], maxsplit=1)[0]
        markers[marker] = md.collapse(label.replace("**", "").replace("`", ""))
    return markers


def classify_cell(raw: str, legend: Optional[Dict[str, str]] = None) -> Cell:
    """Map a matrix cell's text to a status, keeping any extra marks as `extra`."""
    text = raw.strip()
    if "✅" in text:
        status = DONE
    elif "⏳" in text:
        status = IN_PROGRESS
    elif "⏸" in text:
        status = NOT_STARTED
    elif re.match(r"^`?n/?a\b`?", text, re.IGNORECASE):
        status = SKIPPED
    else:
        for marker, label in (legend or {}).items():
            if marker in text:
                extra = md.collapse(text.replace(marker, "").replace("`", ""))
                return Cell(status=OTHER, raw=text, extra=extra, label=label)
        return Cell(status=UNKNOWN, raw=text, extra=text)
    extra = re.sub(r"[✅⏳⏸\ufe0f]|`?n/?a`?", "", text, flags=re.IGNORECASE)
    return Cell(status=status, raw=text, extra=md.collapse(extra.replace("`", "")))


def _matrix(section: str) -> Optional[Matrix]:
    """The first table under Build Status, split into stage and note columns.

    A column counts as a stage when at least one of its cells carries a
    status mark; any other column (an owner, free-text notes) is a note.
    """
    header, body = md.first_table(section)
    if len(header) < 2:
        return None
    legend = parse_legend(md.bold_block(section, "Legend"))
    columns = [md.collapse(cell.replace("`", "")) for cell in header[1:]]
    parsed = []
    for cells in body:
        match = re.match(r"^\**(SF-\d+)\**\s*(.*)$", cells[0])
        if match:
            values = (cells[1:] + [""] * len(columns))[:len(columns)]
            parsed.append((match.group(1), match.group(2).strip(), [classify_cell(v, legend) for v in values]))
    if not parsed:
        return None
    is_stage = [any(row[2][i].status in KNOWN_STATUSES for row in parsed) for i in range(len(columns))]
    rows = [
        MatrixRow(
            sf_id=sf_id,
            label=label,
            cells=[cell for cell, stage in zip(cells, is_stage) if stage],
            notes=[cell.raw for cell, stage in zip(cells, is_stage) if not stage],
        )
        for sf_id, label, cells in parsed
    ]
    return Matrix(
        stages=[name for name, stage in zip(columns, is_stage) if stage],
        rows=rows,
        note_columns=[name for name, stage in zip(columns, is_stage) if not stage],
    )


def _status_line(section: str, body: str, label: str) -> str:
    block = md.bold_block(section, label) or md.bold_block(body, label)
    return md.unwrap_emphasis(md.collapse(block))


def _revision_count(section: str) -> int:
    return sum(1 for heading, _ in md.split_sections(section, 3) if heading.lower().startswith("revision"))

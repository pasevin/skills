"""Render a `Spec` as one self-contained HTML page.

Output depends only on the `Spec`: no clock, no randomness, document order
everywhere, so the same spec always gives the same bytes.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Dict, List, Optional

from . import progress
from .inline import blocks_html, escape, inline_html
from .model import DONE, IN_PROGRESS, NOT_STARTED, OTHER, SKIPPED, UNKNOWN, Cell, MatrixRow, Spec, Story, SubFeature

_ASSETS = Path(__file__).parent / "assets"
_HASH_PLACEHOLDER = "0000000000000000"
_PAGE_HASH = re.compile(r'<meta name="page-hash" content="([0-9a-f]+)">')

CELL_LABELS = {
    DONE: ("✓", "Done"),
    IN_PROGRESS: ("◐", "In progress"),
    NOT_STARTED: ("○", "Not started"),
    SKIPPED: ("–", "Skipped per stakes"),
    OTHER: ("•", "Other"),
    UNKNOWN: ("?", "Unrecognised"),
}
STATE_LABELS = {
    DONE: "Done",
    IN_PROGRESS: "In progress",
    progress.PART_DONE: "Part done",
    NOT_STARTED: "Not started",
    SKIPPED: "Skipped",
    OTHER: "Other",
    UNKNOWN: "No status",
}


def render_page(spec: Spec) -> str:
    """The full HTML document for `spec`, carrying a hash of its own content.

    The hash covers the whole page, not only the spec, so a change to this
    script also makes open pages reload. It is computed over the page with a
    placeholder in its place, which keeps the output deterministic.
    """
    draft = _document(spec)
    page_hash = hashlib.sha256(draft.encode("utf-8")).hexdigest()[:16]
    return draft.replace(_meta_hash(_HASH_PLACEHOLDER), _meta_hash(page_hash), 1)


def _meta_hash(value: str) -> str:
    return f'<meta name="page-hash" content="{value}">'


def _document(spec: Spec) -> str:
    css = (_ASSETS / "dashboard.css").read_text(encoding="utf-8")
    script = (_ASSETS / "dashboard.js").read_text(encoding="utf-8")
    body = "\n".join(part for part in (
        _header(spec),
        _features(spec),
        _build_status(spec),
        _now(spec),
        _footer(spec),
    ) if part)
    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta name="color-scheme" content="light dark">\n'
        '<meta name="generator" content="dev3-spec-dashboard">\n'
        f"{_meta_hash(_HASH_PLACEHOLDER)}\n"
        f"<title>{escape(spec.title)} · Spec dashboard</title>\n"
        f"<style>\n{css}</style>\n</head>\n<body>\n<main>\n{body}\n</main>\n"
        f"<script>\n{script}</script>\n</body>\n</html>\n"
    )


def render_stamp(page: str) -> str:
    """The sibling script an open page loads to see whether it is out of date.

    A script tag can read a local file where `fetch` can't, so this works for
    pages opened from disk as well as served ones.
    """
    match = _PAGE_HASH.search(page)
    page_hash = match.group(1) if match else ""
    return f'window.specDashboardStamp && window.specDashboardStamp("{page_hash}");\n'


# Header -------------------------------------------------------------------


def _header(spec: Spec) -> str:
    facts = [escape(spec.source_name)]
    for key in ("status", "mode", "repo"):
        if spec.frontmatter.get(key):
            facts.append(f'<span class="fact fact-{escape(key)}">{escape(spec.frontmatter[key])}</span>')
    if spec.revision_count:
        plural = "s" if spec.revision_count != 1 else ""
        facts.append(f"{spec.revision_count} plan revision{plural}")
    return (
        '<header class="top">\n'
        f'<p class="eyebrow">{" · ".join(facts)}</p>\n'
        f"<h1>{escape(spec.title)}</h1>\n"
        f"{_summary(spec.summary)}\n"
        f"{_overall(spec)}\n"
        "</header>"
    )


def _summary(summary: str) -> str:
    if not summary:
        return ""
    return f'<div class="summary clamp" data-expand tabindex="0">{blocks_html(summary)}</div>'


def _overall(spec: Spec) -> str:
    if not spec.matrix:
        return '<p class="notice">No Build Status matrix found in the spec yet.</p>'
    cells = [cell for row in spec.matrix.rows for cell in row.cells]
    counts = progress.tally(cells)
    states = [progress.row_state(row.cells) for row in spec.matrix.rows]
    done_rows = states.count(DONE)
    active_rows = states.count(IN_PROGRESS)
    summary = f"{done_rows} of {len(states)} sub-features done"
    if active_rows:
        summary += f" · {active_rows} in progress"
    return (
        '<div class="overall">\n'
        f'<div class="overall-figure"><span class="big">{progress.percent_done(counts)}%</span>'
        f"<span>of stages done</span></div>\n"
        f'<div class="overall-detail">{_stacked_bar(counts)}\n'
        f'<p class="overall-line">{summary}</p>\n{_count_legend(counts)}</div>\n'
        "</div>"
    )


def _stacked_bar(counts: Dict[str, int]) -> str:
    total = progress.applicable(counts)
    segments = []
    for status in (DONE, IN_PROGRESS, NOT_STARTED, UNKNOWN):
        if counts[status] and total:
            width = f"{100 * counts[status] / total:.4f}".rstrip("0").rstrip(".")
            segments.append(f'<span class="seg s-{status}" style="width:{width}%"></span>')
    return f'<div class="bar" role="img" aria-label="{_counts_text(counts)}">{"".join(segments)}</div>'


def _counts_text(counts: Dict[str, int]) -> str:
    return ", ".join(f"{counts[s]} {CELL_LABELS[s][1].lower()}" for s in counts if counts[s])


def _count_legend(counts: Dict[str, int]) -> str:
    items = [
        f'<li><span class="dot s-{status}"></span>{counts[status]} {CELL_LABELS[status][1].lower()}</li>'
        for status in (DONE, IN_PROGRESS, NOT_STARTED, SKIPPED, OTHER, UNKNOWN)
        if counts[status]
    ]
    return f'<ul class="counts">{"".join(items)}</ul>'


# Sub-feature cards --------------------------------------------------------


def _features(spec: Spec) -> str:
    if not spec.subfeatures:
        return ""
    primary = {sf.id: _primary_story(sf, spec.stories) for sf in spec.subfeatures}
    waves = _wave_of(spec)
    groups = []
    for story in spec.stories:
        own = [sf for sf in spec.subfeatures if primary[sf.id] == story.id]
        shared = [sf.id for sf in spec.subfeatures
                  if (story.id in sf.delivers or sf.id in story.subfeatures) and primary[sf.id] != story.id]
        groups.append(_story_group(story, own, shared, spec, waves))
    loose = [sf for sf in spec.subfeatures if not primary[sf.id]]
    if loose:
        heading = "Other sub-features" if spec.stories else "Sub-features"
        groups.append(_plain_group(heading, loose, spec, waves))
    return '<section class="features">\n<h2>What it builds</h2>\n' + "\n".join(groups) + "\n</section>"


def _primary_story(sf: SubFeature, stories: List[Story]) -> str:
    """The first story the sub-feature says it delivers, else the first story that lists it."""
    story_ids = [story.id for story in stories]
    for story_id in sf.delivers:
        if story_id in story_ids:
            return story_id
    return next((story.id for story in stories if sf.id in story.subfeatures), "")


def _wave_of(spec: Spec) -> Dict[str, str]:
    waves: Dict[str, str] = {}
    for wave in spec.waves:
        for sf_id in wave.members:
            waves.setdefault(sf_id, wave.label.split(" (")[0])
    return waves


def _story_group(story: Story, own: List[SubFeature], shared: List[str], spec: Spec, waves: Dict[str, str]) -> str:
    priority = f'<span class="prio prio-{escape(story.priority.lower())}">{escape(story.priority)}</span>' if story.priority else ""
    note = f'<span class="note">{inline_html(story.note)}</span>' if story.note else ""
    also = ""
    if shared:
        also = f'<p class="also">Also built by {_sf_chips(shared, spec)}</p>'
    narrative = f'<p class="narrative clamp" data-expand tabindex="0">{inline_html(story.narrative)}</p>' if story.narrative else ""
    cards = "\n".join(_card(sf, spec, waves) for sf in own)
    return (
        f'<div class="group" id="{escape(story.id)}">\n'
        f'<h3><span class="id">{escape(story.id)}</span>{priority}<span class="title">{inline_html(story.title)}</span>{note}</h3>\n'
        f"{narrative}{also}\n<div class=\"cards\">\n{cards}\n</div>\n</div>"
    )


def _plain_group(heading: str, subfeatures: List[SubFeature], spec: Spec, waves: Dict[str, str]) -> str:
    cards = "\n".join(_card(sf, spec, waves) for sf in subfeatures)
    return f'<div class="group">\n<h3><span class="title">{escape(heading)}</span></h3>\n<div class="cards">\n{cards}\n</div>\n</div>'


def _card(sf: SubFeature, spec: Spec, waves: Dict[str, str]) -> str:
    row = spec.matrix.row_for(sf.id) if spec.matrix else None
    state = progress.row_state(row.cells) if row else UNKNOWN
    chips = []
    if sf.stakes:
        chips.append(f'<span class="chip stakes-{escape(sf.stakes.lower())}" title="{escape(sf.stakes_note)}">{escape(sf.stakes)} stakes</span>')
    if sf.work_type:
        chips.append(f'<span class="chip">{escape(sf.work_type)}</span>')
    if sf.id in waves:
        chips.append(f'<span class="chip wave">{escape(waves[sf.id])}</span>')
    needs = f'<p class="needs" title="{escape(sf.depends_text)}">Needs {_sf_chips(sf.depends_on, spec)}</p>' if sf.depends_on else ""
    note = f'<p class="card-note">{inline_html(sf.note)}</p>' if sf.note else ""
    purpose = f'<p class="purpose clamp" data-expand tabindex="0">{inline_html(sf.purpose)}</p>' if sf.purpose else ""
    return (
        f'<article class="card state-{state}" id="card-{escape(sf.id)}">\n'
        f'<div class="card-top"><span class="id">{escape(sf.id)}</span>{_state_pill(state, row)}</div>\n'
        f'<h4>{inline_html(sf.name)}</h4>\n'
        f'<div class="chips">{"".join(chips)}</div>\n'
        f"{note}{purpose}{needs}\n"
        f"{_stage_strip(row, spec.matrix.stages if spec.matrix else [])}\n"
        "</article>"
    )


def _state_label(state: str, row: Optional[MatrixRow]) -> str:
    """The spec's own word for an `OTHER` state (e.g. withdrawn), else ours."""
    if state == OTHER and row:
        return next((cell.label for cell in row.cells if cell.status == OTHER), STATE_LABELS[OTHER]).capitalize()
    return STATE_LABELS[state]


def _state_pill(state: str, row: Optional[MatrixRow]) -> str:
    return f'<span class="pill state-{state}">{escape(_state_label(state, row))}</span>'


def _sf_chips(sf_ids: List[str], spec: Spec) -> str:
    chips = []
    for sf_id in sf_ids:
        row = spec.matrix.row_for(sf_id) if spec.matrix else None
        state = progress.row_state(row.cells) if row else UNKNOWN
        chips.append(f'<a class="sf-chip state-{state}" href="#card-{escape(sf_id)}" title="{escape(_state_label(state, row))}">{escape(sf_id)}</a>')
    return " ".join(chips)


def _stage_strip(row: Optional[MatrixRow], stages: List[str]) -> str:
    if not row:
        return '<p class="stage-line muted">Not in the Build Status matrix</p>'
    segments = "".join(
        f'<span class="seg s-{cell.status}" title="{escape(stage)}: {escape(_cell_label(cell))}"></span>'
        for stage, cell in zip(stages, row.cells)
    )
    return f'<div class="strip">{segments}</div>\n<p class="stage-line">{_stage_line(row, stages)}</p>'


def _stage_line(row: MatrixRow, stages: List[str]) -> str:
    """`Now: Tests` while a stage runs, else `Next: Code`, plus a done count."""
    counts = progress.tally(row.cells)
    running = [stage for stage, cell in zip(stages, row.cells) if cell.status == IN_PROGRESS]
    waiting = [stage for stage, cell in zip(stages, row.cells) if cell.status == NOT_STARTED]
    parts = []
    if running:
        parts.append(f"<strong>Now:</strong> {escape(', '.join(running))}")
    elif waiting:
        parts.append(f"<strong>Next:</strong> {escape(waiting[0])}")
    parts.append(f"{counts[DONE]} of {progress.applicable(counts)} stages done")
    return " · ".join(parts)


# Build status -------------------------------------------------------------


def _build_status(spec: Spec) -> str:
    if not spec.matrix:
        return ""
    return (
        '<section class="status">\n<h2>Build status</h2>\n'
        f"{_waves(spec)}\n{_legend(spec)}\n{_matrix_table(spec)}\n</section>"
    )


def _waves(spec: Spec) -> str:
    if not spec.waves:
        return ""
    columns = []
    for wave in spec.waves:
        chips = _sf_chips(wave.members, spec) if wave.members else '<span class="muted">—</span>'
        columns.append(
            f'<li class="wave-col" title="{escape(wave.text)}"><span class="wave-label">{escape(wave.label)}</span>'
            f'<span class="wave-chips">{chips}</span></li>'
        )
    return f'<ol class="waves" aria-label="Build order">{"".join(columns)}</ol>'


def _legend(spec: Spec) -> str:
    entries = [(status, glyph, label) for status, (glyph, label) in CELL_LABELS.items() if status not in (OTHER, UNKNOWN)]
    seen = set()
    for row in spec.matrix.rows:
        for cell in row.cells:
            if cell.status == OTHER and cell.label not in seen:
                seen.add(cell.label)
                entries.append((OTHER, _cell_glyph(cell), cell.label))
    items = "".join(
        f'<li><span class="cell-glyph s-{status}">{escape(glyph)}</span>{escape(label)}</li>'
        for status, glyph, label in entries
    )
    return f'<ul class="legend">{items}</ul>'


def _matrix_table(spec: Spec) -> str:
    matrix = spec.matrix
    names = {sf.id: sf.name for sf in spec.subfeatures}
    head = "".join(f'<th scope="col">{escape(stage)}</th>' for stage in matrix.stages)
    head += "".join(f'<th scope="col" class="note-col">{escape(name)}</th>' for name in matrix.note_columns)
    rows = []
    for row in matrix.rows:
        state = progress.row_state(row.cells)
        name = names.get(row.sf_id) or row.label
        counts = progress.tally(row.cells)
        cells = "".join(_matrix_cell(cell, stage) for stage, cell in zip(matrix.stages, row.cells))
        notes = "".join(f'<td class="note-cell">{inline_html(note)}</td>' for note in row.notes)
        rows.append(
            f'<tr class="state-{state}"><th scope="row"><a href="#card-{escape(row.sf_id)}" class="id">{escape(row.sf_id)}</a>'
            f'<span class="row-name">{inline_html(name)}</span></th>{cells}{notes}'
            f'<td class="row-progress">{_stacked_bar(counts)}<span>{counts[DONE]}/{progress.applicable(counts)}</span></td></tr>'
        )
    return (
        '<div class="table-wrap"><table class="matrix">\n'
        f'<thead><tr><th scope="col">Sub-feature</th>{head}<th scope="col">Done</th></tr></thead>\n'
        f'<tbody>\n{chr(10).join(rows)}\n</tbody>\n</table></div>'
    )


def _cell_glyph(cell: Cell) -> str:
    """Our glyph for a standard status; the spec's own marker for a legend-defined one."""
    if cell.status == OTHER:
        return _other_marker(cell)
    return CELL_LABELS[cell.status][0]


def _other_marker(cell: Cell) -> str:
    marker = cell.raw.replace(cell.extra, "").strip() if cell.extra else cell.raw
    return marker or CELL_LABELS[OTHER][0]


def _cell_label(cell: Cell) -> str:
    return cell.label if cell.status == OTHER else CELL_LABELS[cell.status][1]


def _matrix_cell(cell: Cell, stage: str) -> str:
    label = _cell_label(cell)
    show_extra = cell.extra and cell.extra.lower() != label.lower()
    extra = f'<span class="extra">{escape(cell.extra)}</span>' if show_extra else ""
    title = f"{stage}: {label}" + (f" ({cell.raw})" if cell.status == UNKNOWN and cell.raw else "")
    return (
        f'<td class="cell s-{cell.status}" title="{escape(title)}"><span class="cell-glyph">{escape(_cell_glyph(cell))}</span>'
        f'<span class="cell-label">{escape(label)}</span>{extra}</td>'
    )


# Now and footer -----------------------------------------------------------


def _now(spec: Spec) -> str:
    blocks = []
    if spec.currently:
        blocks.append(f'<div class="callout now-currently"><h2>Currently</h2><p>{inline_html(spec.currently)}</p></div>')
    if spec.last_update:
        blocks.append(f'<div class="callout now-last"><h2>Last update</h2><p>{inline_html(spec.last_update)}</p></div>')
    if not blocks:
        return ""
    return '<section class="now">\n' + "\n".join(blocks) + "\n</section>"


def _footer(spec: Spec) -> str:
    return (
        f'<footer><span>Generated from {escape(spec.source_name)}</span>'
        f'<span class="live" id="live-state">Refreshes when the spec changes</span>'
        f"<span>spec {escape(spec.content_hash)}</span></footer>"
    )

"""A text digest of what the parser read, so an agent can check the page against the spec."""

from __future__ import annotations

from typing import List

from . import progress
from .model import UNKNOWN, Spec


def digest(spec: Spec) -> List[str]:
    """One summary line, then one line per warning worth a look."""
    lines = [_summary(spec)]
    lines.extend(f"warning: {warning}" for warning in warnings(spec))
    return lines


def _summary(spec: Spec) -> str:
    parts = [
        f"{len(spec.stories)} stories",
        f"{len(spec.subfeatures)} sub-features",
        f"{len(spec.waves)} waves",
    ]
    if spec.matrix:
        counts = progress.tally([cell for row in spec.matrix.rows for cell in row.cells])
        shown = ", ".join(f"{count} {status.replace('_', ' ')}" for status, count in counts.items() if count)
        parts.append(f"matrix {len(spec.matrix.rows)}×{len(spec.matrix.stages)} ({shown})")
    return f"{spec.title}: " + ", ".join(parts)


def warnings(spec: Spec) -> List[str]:
    found = []
    if not spec.matrix:
        found.append("no Build Status table with SF-N rows")
        return found
    sf_ids = [sf.id for sf in spec.subfeatures]
    row_ids = [row.sf_id for row in spec.matrix.rows]
    missing = [sf_id for sf_id in sf_ids if sf_id not in row_ids]
    extra = [row_id for row_id in row_ids if row_id not in sf_ids]
    if missing:
        found.append(f"sub-features without a matrix row: {', '.join(missing)}")
    if extra:
        found.append(f"matrix rows without a sub-feature section: {', '.join(extra)}")
    for row in spec.matrix.rows:
        for stage, cell in zip(spec.matrix.stages, row.cells):
            if cell.status == UNKNOWN:
                found.append(f"{row.sf_id} {stage}: unrecognised cell {cell.raw!r}")
    if spec.matrix.note_columns:
        found.append(f"shown as text, not counted: {', '.join(spec.matrix.note_columns)}")
    if not spec.last_update:
        found.append("no **Last update:** line")
    if not spec.currently:
        found.append("no **Currently:** line")
    return found

"""Progress figures derived from Build Status cells."""

from __future__ import annotations

from typing import Dict, List

from .model import CELL_STATUSES, DONE, IN_PROGRESS, NOT_STARTED, OTHER, SKIPPED, UNKNOWN, Cell

PART_DONE = "part_done"


def tally(cells: List[Cell]) -> Dict[str, int]:
    """Count cells per status, in the fixed order of `CELL_STATUSES`."""
    counts = {status: 0 for status in CELL_STATUSES}
    for cell in cells:
        counts[cell.status] += 1
    return counts


def applicable(counts: Dict[str, int]) -> int:
    """Stages that count toward progress.

    Skipped stages don't run. A state the spec defines in its own legend
    (such as withdrawn) is shown but is neither work done nor work pending.
    """
    return sum(counts.values()) - counts[SKIPPED] - counts[OTHER]


def percent_done(counts: Dict[str, int]) -> int:
    total = applicable(counts)
    return (100 * counts[DONE]) // total if total else 0


def row_state(cells: List[Cell]) -> str:
    """One word for a sub-feature: done, in progress, part done, not started,
    or a legend-defined state such as withdrawn.

    "Part done" means some stages finished and none is running now, which is
    usually a sub-feature waiting for its next stage.
    """
    counts = tally(cells)
    if counts[IN_PROGRESS]:
        return IN_PROGRESS
    if applicable(counts) == 0:
        return OTHER if counts[OTHER] else SKIPPED
    if counts[DONE] == applicable(counts):
        return DONE
    if counts[DONE]:
        return PART_DONE
    if counts[NOT_STARTED]:
        return NOT_STARTED
    return UNKNOWN

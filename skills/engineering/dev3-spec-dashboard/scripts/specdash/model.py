"""Plain data types for a parsed spec. Parsing fills them; rendering reads them."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

DONE = "done"
IN_PROGRESS = "in_progress"
NOT_STARTED = "not_started"
SKIPPED = "skipped"
OTHER = "other"
UNKNOWN = "unknown"

CELL_STATUSES = (DONE, IN_PROGRESS, NOT_STARTED, SKIPPED, OTHER, UNKNOWN)
KNOWN_STATUSES = (DONE, IN_PROGRESS, NOT_STARTED, SKIPPED, OTHER)


@dataclass
class Story:
    id: str
    title: str
    priority: str
    narrative: str
    note: str = ""
    subfeatures: List[str] = field(default_factory=list)


@dataclass
class SubFeature:
    id: str
    name: str
    purpose: str = ""
    language: str = ""
    work_type: str = ""
    stakes: str = ""
    stakes_note: str = ""
    delivers: List[str] = field(default_factory=list)
    depends_on: List[str] = field(default_factory=list)
    depends_text: str = ""
    note: str = ""


@dataclass
class Wave:
    label: str
    members: List[str]
    text: str


@dataclass
class Cell:
    """One stage of one sub-feature. `label` names an `OTHER` status from the spec's legend."""

    status: str
    raw: str
    extra: str = ""
    label: str = ""


@dataclass
class MatrixRow:
    sf_id: str
    label: str
    cells: List[Cell]
    notes: List[str] = field(default_factory=list)


@dataclass
class Matrix:
    """Stage columns hold status marks; note columns hold free text and don't count as progress."""

    stages: List[str]
    rows: List[MatrixRow]
    note_columns: List[str] = field(default_factory=list)

    def row_for(self, sf_id: str) -> Optional[MatrixRow]:
        for row in self.rows:
            if row.sf_id == sf_id:
                return row
        return None


@dataclass
class Spec:
    title: str
    source_name: str
    frontmatter: Dict[str, str]
    summary: str
    stories: List[Story]
    subfeatures: List[SubFeature]
    waves: List[Wave]
    matrix: Optional[Matrix]
    last_update: str
    currently: str
    revision_count: int
    content_hash: str

---
stage: specify
project: sample-widgets
repo: sample-repo
mode: extension
status: approved
timestamp: 2026-01-15
author: Sample Author
previous_stage: null
tags: [sample]
---

# Sample Widgets — Repo Specification

## Summary _(mandatory)_

The service stores widgets and the console lists them. P1 is storing widgets;
P2 is listing them with a `<script>` tag in the name shown as text.

## User Stories _(mandatory)_

### US-1: Store a widget (Priority: P1)

As an operator, I save a widget and read it back.

**Why this priority:** nothing else works without it.

**Sub-features needed:** SF-1, SF-2

---

### US-2: List widgets (Priority: P2) — added in Plan Revision 1

As an operator, I see every widget in a table.

**Sub-features needed:** SF-2, SF-3, SF-4 (the export)

## Sub-Features _(mandatory)_

### SF-1: widget-store

**Purpose:** Persists widgets. It owns the table and its migration.

- **Language:** typescript
- **Work-type:** service
- **Stakes:** High — a lost widget cannot be recovered.
- **Delivers user story:** US-1
- **Depends on:** none (its Code stage runs after SF-9's merge; see Parallel plan)
- **Parallel plan:** none

---

### SF-2: widget-route

**Purpose:** Serves widgets over HTTP.

- **Language:** typescript
- **Work-type:** service
- **Stakes:** Medium
- **Delivers user story:** US-1 (and the error copy for US-2)
- **Depends on:** SF-1. Its docs also mention SF-3; that is copy only.

---

### SF-3: widget-table — added in Plan Revision 1

**Purpose:** The console's widget table.

- **Language:** typescript
- **Work-type:** ui
- **Stakes:** Low
- **Depends on:** SF-2 (it reads the route), SF-1

---

### SF-4: widget-export

*Added by Plan revision 1.*

**Purpose:** CSV export of the table.

- **Language:** typescript
- **Work-type:** ui
- **Stakes:** Low
- **Delivers user story:** US-2
- **Depends on:** SF-3

## Recommended Build Order _(mandatory)_

1. SF-1, then SF-2.

**Waves:**
- Wave 1: SF-1 (and SF-3's Design).
- Wave 2: SF-2, SF-3 (needs SF-1). Then SF-4 follows.
- Wave 3 (later): SF-4.

## Build Status _(mandatory)_

|       | Research | Design | Invariants | Code     | Tests | Docs | Owner |
|-------|----------|--------|------------|----------|-------|------|-------|
| SF-1  | ✅       | ✅     | ✅         | ✅ (pre) | ✅    | ✅   | team  |
| SF-2  | n/a      | ✅     | ✅         | ⏳       | ⏸️    | n/a  |       |
| SF-3  | n/a      | n/a    | n/a        | ⏸️       | ⏸️    | n/a  |       |
| SF-4  | 🚫       | 🚫     | 🚫         | 🚫       | 🚫    | 🚫   |       |

**Legend:** ✅ done · ⏳ in progress · ⏸️ not started · `n/a` stage skipped per stakes · 🚫 **withdrawn** — removed after review.

**Last update:** *2026-01-15 — SF-2 code draft started*

**Currently:** *SF-2 code draft in progress; SF-3 waits on SF-2.*

## Plan Revisions

### Revision 1 — 2026-01-14
- **Change:** Added SF-3 and SF-4.

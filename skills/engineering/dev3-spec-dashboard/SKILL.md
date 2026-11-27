---
name: dev3-spec-dashboard
description: Turns a Dev3 spec (artifacts/NNN-<slug>/00-specify.md) into one self-contained HTML page that shows at a glance what the initiative builds and the live progress of its Build Status matrix, and keeps it current while later stages update the spec. Use after a Specify stage writes or extends a spec, or when someone asks for a dashboard, overview or progress page of a spec.
---

# Dev3 spec dashboard

`scripts/spec_dashboard.py` (in this skill's folder) reads a spec and writes one HTML page: the initiative and its summary, overall progress, sub-feature cards grouped by user story (stakes, work-type, wave, dependencies, which stage runs now or comes next), the build order by wave, the Build Status matrix as a coloured grid with a legend, and the spec's **Currently** and **Last update** lines.

The page is self-contained: inline CSS and JS, no network, light and dark from the system setting. Python 3.9+ standard library only.

## Generate

```bash
python3 <skill>/scripts/spec_dashboard.py artifacts/NNN-<slug>/00-specify.md -o <out>.html
```

Keep `<out>` outside the working tree, so the page never shows up in a diff or a commit. In a git repo, the repo's own git directory works and is per worktree:

```bash
OUT="$(git rev-parse --absolute-git-dir)/dev3-spec-dashboard/NNN-<slug>.html"
```

Each run prints a digest of what it parsed and any warnings:

```
wrote /…/dev3-spec-dashboard/NNN-<slug>.html
Widget store: 3 stories, 6 sub-features, 3 waves, matrix 6×6 (13 done, 2 in progress, 7 not started, 14 skipped)
warning: sub-features without a matrix row: SF-7
```

**Same input, same bytes.** The page holds no clock time, no randomness, and lists everything in the spec's order. Dates on the page come from the spec.

## Keep it live

```bash
nohup python3 <skill>/scripts/spec_dashboard.py <spec> -o "$OUT" --watch >/dev/null 2>&1 &
```

- `--watch` regenerates whenever the spec changes (it checks once a second) and writes `<out>.stamp.js` beside the page, holding the page's own hash. The open page loads that stamp every 3 seconds and reloads itself only when the hash changes (so an upgrade of this script reaches open pages too), keeping its scroll position. A script tag can read a local file where `fetch` can't, so this works for `file://` pages in any browser or embedded portal.
- One watcher per output: starting a second one exits at once, so re-running is safe. `--status` prints the running watcher's PID (exit 1 when there is none). Stop it with `kill "$(cat "$OUT.watch.pid")"`.
- The watcher stops on its own once the spec has been gone for 5 minutes (`--give-up-after` seconds), for example after the branch or worktree is removed. After a reboot, start it again.
- A page copied away from its stamp says "Not live" in its footer and never reloads.

## Review the page

After generating, check the page against the spec before handing it to anyone:

1. Read the digest. Its counts should match the spec: stories, sub-features, waves, and a matrix row for every sub-feature. Act on every warning.
2. Open the page (or take a headless screenshot) and compare the matrix and the cards' "Now / Next" lines with the spec's Build Status, and the header's figures with the matrix.
3. Fix a mismatch in the script's parsing (`scripts/specdash/parse.py`) or rendering (`render.py`), or fix the spec when the spec is the one that's malformed. Never hand-edit the generated HTML: the next regeneration overwrites it.
4. Run the tests after changing the script: `python3 -m unittest discover -s <skill>/tests`.

## What it reads

The Specify template's headings, matched by name (an `_(mandatory)_` suffix is ignored):

| Section | Used for |
|---|---|
| frontmatter `status`, `mode`, `repo` | header facts |
| `# <Name> — Repo Specification` | title |
| `## Summary` | summary (click to expand) |
| `### US-N: Title (Priority: Pn)` and its `**Sub-features needed:**` | story groups |
| `### SF-N: name`, `**Purpose:**`, `- **Stakes:**`, `- **Work-type:**`, `- **Delivers user story:**`, `- **Depends on:**` | cards |
| `**Waves:**` under Recommended Build Order, inline or as a list | build order and each card's wave |
| first table under `## Build Status`, with its `**Legend:**`, `**Last update:**`, `**Currently:**` | matrix, progress, status lines |
| `### Revision N` under `## Plan Revisions` | revision count |

Parsing rules worth knowing:

- A card sits under the first story its `Delivers user story` names, or else the first story whose `Sub-features needed` lists it. Other stories it serves show it under "Also built by".
- `Depends on` and `Delivers user story` read IDs from their first sentence, outside parentheses: `none (runs after SF-3 merges)` is no dependency.
- A wave's members are the SF IDs in its first sentence, outside parentheses and not possessive: in `Wave 1: SF-1, SF-3 (and SF-4's Design)`, SF-4 is not a member.
- Matrix cells: ✅ done, ⏳ in progress, ⏸️ not started, `n/a` skipped. Extra marks stay visible (`✅ (pre)`). A marker the spec defines in its own legend, such as `🚫 withdrawn`, is shown with the spec's word and left out of the progress figures. Anything else is shown as unrecognised and reported in the digest.
- A table column with no status marks at all (an owner, notes) is shown as text and not counted.
- Progress is ✅ over all stages that run (skipped and legend-defined stages excluded). A sub-feature is "Part done" when some stages are done and none is running, which usually means it waits for its next stage.

## Files

```
scripts/spec_dashboard.py      CLI: generate, --watch, --status
scripts/specdash/parse.py      spec markdown → model (markdown.py holds the generic readers)
scripts/specdash/render.py     model → HTML; assets/ holds the inline CSS and JS
scripts/specdash/progress.py   status counts and per-sub-feature state
scripts/specdash/review.py     the digest and warnings
scripts/specdash/build.py      atomic writes, stamp file, watch loop
tests/                         unit tests and a sample spec
```

"""Unit tests for dev3-spec-dashboard. Run: python3 -m unittest discover -s tests"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

from specdash import progress  # noqa: E402
from specdash.build import generate, pid_file_for, running_watcher, write_if_changed  # noqa: E402
from specdash.inline import inline_html  # noqa: E402
from specdash.model import DONE, IN_PROGRESS, NOT_STARTED, OTHER, SKIPPED, UNKNOWN  # noqa: E402
from specdash.parse import classify_cell, parse_legend, parse_spec, parse_waves  # noqa: E402
from specdash.render import render_page  # noqa: E402
from specdash.review import digest  # noqa: E402

FIXTURE = SKILL / "tests" / "fixtures" / "sample-spec.md"
SCRIPT = SKILL / "scripts" / "spec_dashboard.py"


def sample():
    return parse_spec(FIXTURE.read_text(encoding="utf-8"), "001-sample/00-specify.md")


class ParseTest(unittest.TestCase):
    def test_header_fields(self):
        spec = sample()
        self.assertEqual(spec.title, "Sample Widgets")
        self.assertEqual(spec.frontmatter["status"], "approved")
        self.assertEqual(spec.revision_count, 1)
        self.assertTrue(spec.summary.startswith("The service stores widgets"))
        self.assertEqual(spec.last_update, "2026-01-15 — SF-2 code draft started")
        self.assertEqual(spec.currently, "SF-2 code draft in progress; SF-3 waits on SF-2.")

    def test_stories(self):
        stories = sample().stories
        self.assertEqual([(s.id, s.priority, s.title) for s in stories],
                         [("US-1", "P1", "Store a widget"), ("US-2", "P2", "List widgets")])
        self.assertEqual(stories[1].note, "added in Plan Revision 1")
        self.assertEqual(stories[1].subfeatures, ["SF-2", "SF-3", "SF-4"])
        self.assertEqual(stories[0].narrative, "As an operator, I save a widget and read it back.")

    def test_subfeature_fields(self):
        sf1, sf2, sf3, sf4 = sample().subfeatures
        self.assertEqual((sf1.stakes, sf1.stakes_note), ("High", "a lost widget cannot be recovered."))
        self.assertEqual(sf1.depends_on, [], "`none (… SF-9 …)` means no dependency")
        self.assertEqual(sf2.delivers, ["US-1"], "IDs in parentheses are asides")
        self.assertEqual(sf2.depends_on, ["SF-1"], "only the first sentence names dependencies")
        self.assertEqual(sf3.depends_on, ["SF-2", "SF-1"])
        self.assertEqual((sf3.name, sf3.note), ("widget-table", "added in Plan Revision 1"))
        self.assertEqual(sf4.note, "Added by Plan revision 1.")
        self.assertEqual(sf4.purpose, "CSV export of the table.")

    def test_matrix_splits_stage_and_note_columns(self):
        matrix = sample().matrix
        self.assertEqual(matrix.stages, ["Research", "Design", "Invariants", "Code", "Tests", "Docs"])
        self.assertEqual(matrix.note_columns, ["Owner"])
        self.assertEqual(matrix.rows[0].notes, ["team"])
        self.assertEqual([c.status for c in matrix.rows[1].cells],
                         [SKIPPED, DONE, DONE, IN_PROGRESS, NOT_STARTED, SKIPPED])
        self.assertEqual(matrix.rows[0].cells[3].extra, "(pre)")
        self.assertEqual({c.label for c in matrix.rows[3].cells}, {"withdrawn"})

    def test_waves_list_form(self):
        waves = sample().waves
        self.assertEqual([w.label for w in waves], ["Wave 1", "Wave 2", "Wave 3 (later)"])
        self.assertEqual(waves[0].members, ["SF-1"], "parenthesised and possessive IDs are not members")
        self.assertEqual(waves[1].members, ["SF-2", "SF-3"], "the wave ends at its first sentence")
        self.assertEqual(waves[2].members, ["SF-4"])

    def test_waves_inline_form(self):
        waves = parse_waves("Wave 1: SF-1, SF-8's Research. Wave 2: SF-2 (after SF-1). No wave holds SF-9.")
        self.assertEqual([w.members for w in waves], [["SF-1"], ["SF-2"]])

    def test_classify_cell(self):
        self.assertEqual(classify_cell("✅ ᴿ").status, DONE)
        self.assertEqual(classify_cell("✅ ᴿ").extra, "ᴿ")
        self.assertEqual(classify_cell("⏸️").status, NOT_STARTED)
        self.assertEqual(classify_cell("`n/a`").status, SKIPPED)
        self.assertEqual(classify_cell("Someone").status, UNKNOWN)
        self.assertEqual(classify_cell("🚫", {"🚫": "withdrawn"}).status, OTHER)

    def test_legend_keeps_only_extra_markers(self):
        legend = parse_legend("✅ done · ⏳ in progress · ⏸️ not started · `n/a` skipped · 🚫 **blocked** — waiting")
        self.assertEqual(legend, {"🚫": "blocked"})

    def test_tolerates_a_spec_without_sections(self):
        spec = parse_spec("# Just a title\n\nSome text.\n", "x/00-specify.md")
        self.assertEqual((spec.title, spec.matrix, spec.subfeatures), ("Just a title", None, []))
        self.assertIn("No Build Status matrix", render_page(spec))


class ProgressTest(unittest.TestCase):
    def test_row_states(self):
        rows = sample().matrix.rows
        self.assertEqual([progress.row_state(r.cells) for r in rows],
                         [DONE, IN_PROGRESS, NOT_STARTED, OTHER])
        self.assertEqual(progress.row_state([classify_cell("✅"), classify_cell("⏸️")]), progress.PART_DONE)

    def test_percent_ignores_skipped_and_legend_states(self):
        cells = [c for r in sample().matrix.rows for c in r.cells]
        counts = progress.tally(cells)
        self.assertEqual(progress.applicable(counts), 6 + 4 + 2)
        self.assertEqual(progress.percent_done(counts), (100 * 8) // 12)

    def test_bar_segments_fill_at_most_the_bar(self):
        page = render_page(sample())
        self.assertIn('aria-label="6 other"></div>', page, "legend-defined states draw no segment")


class RenderTest(unittest.TestCase):
    def test_same_input_same_bytes(self):
        self.assertEqual(render_page(sample()), render_page(sample()))

    def test_page_hash_follows_the_page_not_only_the_spec(self):
        page = render_page(sample())
        self.assertNotIn('content="0000000000000000"', page)
        spec = sample()
        spec.title = "Renamed"
        self.assertNotEqual(re.search(r'page-hash" content="(\w+)', page).group(1),
                            re.search(r'page-hash" content="(\w+)', render_page(spec)).group(1))

    def test_escapes_spec_text(self):
        self.assertEqual(inline_html("<script>x</script> **b** `<i>`"),
                         "&lt;script&gt;x&lt;/script&gt; <strong>b</strong> <code>&lt;i&gt;</code>")
        page = render_page(sample())
        self.assertNotIn("<script>` tag", page)
        self.assertEqual(page.count("<script>"), 1, "only the page's own script")

    def test_page_shows_the_essentials(self):
        page = render_page(sample())
        for expected in ("Sample Widgets", "widget-store", "High stakes", "Wave 2",
                         "Now:</strong> Code", "withdrawn", "SF-2 code draft started",
                         'name="page-hash"', "Also built by"):
            self.assertTrue(expected in page, f"missing {expected!r}")
        self.assertNotIn("http://", page.replace("http://www.w3.org", ""), "no external resources")


class ReviewTest(unittest.TestCase):
    def test_digest_flags_what_needs_a_look(self):
        lines = digest(sample())
        self.assertTrue(lines[0].startswith("Sample Widgets: 2 stories, 4 sub-features, 3 waves, matrix 4×6"))
        self.assertIn("warning: shown as text, not counted: Owner", lines)

    def test_digest_flags_a_missing_row(self):
        text = FIXTURE.read_text(encoding="utf-8").replace("| SF-3  | n/a      | n/a    | n/a        | ⏸️       | ⏸️    | n/a  |       |\n", "")
        lines = digest(parse_spec(text, "x"))
        self.assertIn("warning: sub-features without a matrix row: SF-3", lines)


class BuildTest(unittest.TestCase):
    def test_write_if_changed(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "page.html"
            self.assertTrue(write_if_changed(target, "a"))
            self.assertFalse(write_if_changed(target, "a"))
            self.assertTrue(write_if_changed(target, "b"))
            self.assertEqual(target.read_text(), "b")

    def test_running_watcher_ignores_dead_pid(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "page.html"
            self.assertIsNone(running_watcher(out))
            pid_file_for(out).write_text("999999\n")
            self.assertIsNone(running_watcher(out))
            pid_file_for(out).write_text("not a pid\n")
            self.assertIsNone(running_watcher(out))

    def test_cli_twice_gives_identical_files(self):
        with tempfile.TemporaryDirectory() as folder:
            first, second = Path(folder) / "a.html", Path(folder) / "b.html"
            for out in (first, second):
                subprocess.run([sys.executable, str(SCRIPT), str(FIXTURE), "-o", str(out)], check=True, capture_output=True)
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_generate_reports_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "page.html"
            self.assertTrue(generate(FIXTURE, out)[0])
            self.assertFalse(generate(FIXTURE, out)[0])
            stamp = (Path(folder) / "page.html.stamp.js").read_text()
            page_hash = re.search(r'name="page-hash" content="([0-9a-f]{16})"', out.read_text()).group(1)
            self.assertIn(f'"{page_hash}"', stamp)

    def test_cli_rejects_missing_spec(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "/nonexistent/00-specify.md", "-o", "/tmp/x.html"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("spec not found", result.stderr)


if __name__ == "__main__":
    unittest.main()

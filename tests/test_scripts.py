"""The Python scripts of this repository: updating the bundled docs and the weekly limit example.

Run with: python3 -m unittest discover -s tests
No network: `git clone` is replaced by a folder with a few made-up pages.
"""
import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / ".claude/skills/hass-dev-docs/scripts"


def load(path, **env):
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(os.environ, env):
        spec.loader.exec_module(module)
    return module


class DocsUpdate(unittest.TestCase):
    """Runs a whole update (clone, clean, index, changelog, deploy) into a temporary folder."""

    script: str
    source: str
    suffix: str

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = Path(folder.name) / "docs"
        self.module = load(SCRIPTS / self.script)

    def update(self, pages):
        real = subprocess.run

        def run(command, **options):
            if command[:2] != ["git", "clone"]:
                return real(command, **options)
            for name, text in pages.items():
                page = Path(command[-1]) / self.source / name
                page.parent.mkdir(parents=True, exist_ok=True)
                page.write_text(text, encoding="utf-8")
            return subprocess.CompletedProcess(command, 0)

        with mock.patch.object(subprocess, "run", run), mock.patch("sys.argv", [self.script, str(self.target)]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.module.main()

    def text(self, name):
        return (self.target / name).read_text(encoding="utf-8")


class CommonChecks:
    def test_clean_markdown(self):
        self.update({"page" + self.suffix: (
            '---\ntitle: "Turn: on"\nsidebar: x\n---\n\nimport A from \'@site/static/a\';\n\n# Head\n\n'
            ':::note\nKeep <b>this</b> <span class="x">text</span>.\n:::\n\n\n\n'
            '<RelatedRules rules={x} />\n\n```yaml\nlight:\n  - platform: demo\n---\nx: 1\n```\n')})
        self.assertEqual(self.text("page.md"), (
            "# Head\n\nKeep <b>this</b> text.\n\n```yaml\nlight:\n  - platform: demo\n---\nx: 1\n```\n"))

    def test_page_without_frontmatter_stays(self):
        self.update({"page" + self.suffix: "# Head\n\n---\n\ntext\n\n---\n"})
        self.assertEqual(self.text("page.md"), "# Head\n\n---\n\ntext\n\n---\n")

    def test_deleted_pages_go_new_ones_come(self):
        self.update({"old" + self.suffix: "old\n", "gone/old" + self.suffix: "old\n", "sub/keep" + self.suffix: "keep\n"})
        self.update({"new" + self.suffix: "new\n", "sub/keep" + self.suffix: "keep\n"})
        pages = {str(p.relative_to(self.target)) for p in self.target.rglob("*.md")} - {"CLAUDE.md", "CHANGELOG.md"}
        self.assertEqual(pages, {"new.md", "sub/keep.md"})

    def test_unexpected_repository_keeps_the_docs(self):
        self.update({"page" + self.suffix: "text\n"})
        with self.assertRaises(SystemExit):
            self.update({})
        self.assertEqual(self.text("page.md"), "text\n")


class DeveloperDocs(CommonChecks, DocsUpdate):
    script = "update-docs.py"
    source = "docs"
    suffix = ".md"

    def test_index_lists_every_page_with_its_title(self):
        self.update({"a.md": "---\ntitle: First\n---\ntext\n", "core/b.mdx": "text\n"})
        index = self.text("CLAUDE.md")
        self.assertIn("- `a.md` — First\n", index)
        self.assertIn("### core\n\n- `core/b.md` — b\n", index)

    def test_changelog_grows_only_with_changes(self):
        self.update({"a.md": "one\n", "b.md": "one\n"})
        self.update({"a.md": "two\n", "c.md": "one\n"})
        changelog = self.text("CHANGELOG.md")
        for line in ("Added (1): c.md", "Removed (1): b.md", "Updated (1): a.md", "Initial import"):
            self.assertIn(line, changelog)
        self.assertTrue(changelog.startswith("# Docs Changelog\n\n## "))
        self.assertLess(changelog.index("Updated"), changelog.index("Initial import"), "newest first")
        self.update({"a.md": "two\n", "c.md": "one\n"})
        self.assertEqual(self.text("CHANGELOG.md"), changelog)


class UserDocs(CommonChecks, DocsUpdate):
    script = "update-user-docs.py"
    source = "source/_docs"
    suffix = ".markdown"

    def test_index_lists_every_page_with_its_title(self):
        self.update({"a.markdown": "---\ntitle: First – ä\n---\ntext\n", "sub/b.markdown": "text\n"})
        self.assertTrue(self.text("CLAUDE.md").endswith("## Files\n\n- `a.md` - First – ä\n- `sub/b.md`\n"))

    def test_changelog_names_every_page_with_its_folder(self):
        self.update({"a.markdown": "one\n", "sub/same.markdown": "one\n", "sub/b and c.markdown": "one\n",
                     "sub/old.markdown": "one\n", "gone/x.markdown": "one\n"})
        self.assertIn("## Initial import\n\nImported 5 files.\n", self.text("CHANGELOG.md"))
        self.update({"a.markdown": "two\n", "sub/same.markdown": "one\n", "sub/b and c.markdown": "two\n",
                     "sub/new.markdown": "one\n", "fresh/y.markdown": "one\n", "fresh/z.markdown": "one\n"})
        self.assertEqual(self.text("CHANGELOG.md"), (
            "# Changelog\n\n## Latest update\n\n"
            "### Added (3 files)\n- fresh/y.md\n- fresh/z.md\n- sub/new.md\n\n"
            "### Modified (2 files)\n- a.md\n- sub/b and c.md\n\n"
            "### Removed (2 files)\n- gone/x.md\n- sub/old.md\n"))

    def test_changelog_without_changes(self):
        self.update({"a.markdown": "one\n"})
        self.update({"a.markdown": "one\n"})
        self.assertEqual(self.text("CHANGELOG.md"), "# Changelog\n\n## No changes\n")


class BundledDocs(unittest.TestCase):
    def test_developer_index_matches_the_files(self):
        folder = REPO / "docs/hass-developer"
        index = (folder / "CLAUDE.md").read_text(encoding="utf-8")
        pages = {str(p.relative_to(folder)) for p in folder.rglob("*.md")} - {"CLAUDE.md", "CHANGELOG.md"}
        self.assertEqual({line.split("`")[1] for line in index.splitlines() if line.startswith("- `")}, pages)


class WeeklyLimit(unittest.TestCase):
    """examples/usage-tracker/weekly_limit.py without the endpoint, Claude Code or tmux."""

    NOW = dt.datetime(2026, 1, 7, 12, 0)
    END = dt.datetime(2026, 1, 11, 0, 0)  # window from Sunday 4 January, half of it passed

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.module = load(REPO / "examples/usage-tracker/weekly_limit.py", CLAUDE_USAGE_DIR=str(self.home), HOME=str(self.home))
        self.module.user_agent = lambda: "claude-code/0.0.0"

    def daily(self, first, costs):
        rows = [f"{first + dt.timedelta(days=i)},{cost}" for i, cost in enumerate(costs)]
        self.module.DAILY_CSV.write_text("\n".join(["date,cost_usd", *rows]) + "\n")

    def test_linear_projection(self):
        row = self.module.calc(self.NOW, self.END, 30.0, 80.0)
        self.assertEqual((row["window_start"], row["week_passed_pct"], row["projection_linear_pct"]), ("2026-01-04 00:00", "50.0", "60.0"))
        self.assertEqual((row["claude_code_points"], row["other_points"]), ("24.0", "6.0"))
        self.assertEqual(row["projection_pattern_pct"], "", "no daily costs, no pattern")

    def test_no_projection_in_the_first_hours(self):
        self.assertEqual(self.module.calc(self.END - dt.timedelta(days=7, hours=-3), self.END, 1.0, None)["projection_linear_pct"], "")

    def test_pattern_projection_and_cost_of_the_window(self):
        # Two weeks from Sunday 21 December: 10 a day, nothing on Saturday and Sunday; then the days of this window
        self.daily(dt.date(2025, 12, 21), [0, 10, 10, 10, 10, 10, 0] * 2 + [0, 10, 10, 10])
        row = self.module.calc(self.NOW, self.END, 30.0, None)
        # Monday, Tuesday and half of Wednesday of five equal days = 50 %
        self.assertEqual(row["projection_pattern_pct"], "60.0")
        self.assertEqual(row["cost_window_usd"], "20.00", "Sunday to yesterday")

    def test_window_from_an_earlier_reading(self):
        rows = [{"window_end": "2025-12-28 00:00"}, {"window_end": ""}]
        self.assertEqual(self.module.window_end(self.NOW, rows), self.END)
        self.assertEqual(self.module.window_end(self.END, rows), self.END + dt.timedelta(days=7))
        self.assertIsNone(self.module.window_end(self.NOW, []))

    def test_usage_screen(self):
        screen = ("Current session\n ███ 12% used\n Resets 3:59pm\n\n"
                  "Current week (all models)\n █ 41.5% used\n Resets {}\n")
        parse = self.module.parse_screen
        self.assertEqual(parse(screen.format("Jan 10, 11:59pm (UTC)"), self.NOW), (41.5, 12.0, self.END))
        self.assertEqual(parse(screen.format("Jan 2 at 12am"), dt.datetime(2025, 12, 30))[2], None, "unknown layout")
        self.assertEqual(parse(screen.format("Jan 2, 12am"), dt.datetime(2025, 12, 30))[2], dt.datetime(2026, 1, 2))
        self.assertEqual(parse("Loading", self.NOW), (None, None, None))

    def test_nothing_readable_gives_a_row_without_numbers_and_without_the_token(self):
        login = self.home / ".claude/.credentials.json"
        login.parent.mkdir()
        login.write_text(json.dumps({"claudeAiOauth": {"accessToken": "made-up-token"}}))
        offline = mock.patch("urllib.request.urlopen", side_effect=OSError("offline"))
        no_tmux = mock.patch.object(self.module, "read_screen", side_effect=RuntimeError("no tmux"))
        with offline as request, no_tmux:
            row = self.module.read_once("test")
        sent = request.call_args.args[0]
        self.assertEqual((sent.full_url, sent.get_header("Authorization")), (self.module.USAGE_URL, "Bearer made-up-token"))
        self.assertNotIn("limit_used_pct", row)
        self.assertIn("API ERROR: offline", row["raw"])
        self.module.write_row(row)
        written = "".join(p.read_text() for p in self.home.iterdir() if p.is_file())
        self.assertNotIn("made-up-token", written + self.module.summary(row))


# The base class has no script of its own
del DocsUpdate

if __name__ == "__main__":
    unittest.main()

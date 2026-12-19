import copy
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
import zipfile

from jimmy import common, intermediate_format as imf
from jimmy.filters import apply_filters

TEST_NOTE_TREE = [
    imf.Notebook(
        "Default root folder - imported always",
        child_notebooks=[
            imf.Notebook(
                "Nested notebook 1",
                child_notes=[
                    imf.Note(
                        "Nested note 1",
                        tags=[imf.Tag("test tag 1"), imf.Tag("test tag 2")],
                    ),
                    imf.Note("Nested note 2"),
                ],
            ),
            imf.Notebook(
                "Nested notebook 2",
                child_notebooks=[imf.Notebook("Nested notebook - level 2")],
                child_notes=[imf.Note("Nested note 3")],
            ),
        ],
        child_notes=[imf.Note("root note 1", tags=[imf.Tag("test tag 1")])],
    )
]


class Base(unittest.TestCase):
    def setUp(self):
        self.test_tree = copy.deepcopy(TEST_NOTE_TREE)

        # mock a argparse namespace
        # https://stackoverflow.com/a/51197422/7410886
        self.config = SimpleNamespace(
            exclude_notes=None,
            include_notes=None,
            exclude_notes_with_tags=None,
            include_notes_with_tags=None,
            exclude_tags=None,
            include_tags=None,
        )

    def assert_tree_stats(self, expected_stats):
        actual_stats = common.get_import_stats(self.test_tree)
        self.assertEqual(actual_stats, expected_stats)


class Notes(Base):
    def test_exclude_single(self):
        self.config.exclude_notes = ["Nested note 2"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=3, tags=3))

    def test_exclude_multiple(self):
        self.config.exclude_notes = ["Nested note 2", "root note 1"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=2, tags=2))

    def test_include_single(self):
        self.config.include_notes = ["Nested note 2"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=2, notes=1))

    def test_include_multiple(self):
        self.config.include_notes = ["Nested note 2", "root note 1"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=2, notes=2, tags=1))

    def test_exclude_single_by_tag(self):
        self.config.exclude_notes_with_tags = ["test tag 2"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=3, tags=1))

    def test_exclude_multiple_by_tag(self):
        self.config.exclude_notes_with_tags = ["test tag 2", "test tag 1"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=2))

    def test_exclude_all_by_tag_wildcard(self):
        self.config.exclude_notes_with_tags = ["*"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=2))

    def test_include_single_by_tag(self):
        self.config.include_notes_with_tags = ["test tag 2"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=2, notes=1, tags=2))

    def test_include_multiple_by_tag(self):
        self.config.include_notes_with_tags = ["test tag 1", "test tag 2"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=2, notes=2, tags=3))

    def test_include_all_by_tag_wildcard(self):
        self.config.include_notes_with_tags = ["*"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=2, notes=2, tags=3))

    def test_empty_notebooks_removed(self):
        self.config.include_notes = ["nonexistent note"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats())


class Tags(Base):
    def test_exclude_single(self):
        self.config.exclude_tags = ["test tag 1"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=4, tags=1))

    def test_exclude_multiple(self):
        self.config.exclude_tags = ["test tag 1", "test tag 2"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=4, tags=0))

    def test_exclude_all_wildcard(self):
        self.config.exclude_tags = ["*"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=4, tags=0))

    def test_include_single(self):
        self.config.include_tags = ["test tag 1"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=4, tags=2))

    def test_include_multiple(self):
        self.config.include_tags = ["test tag 1", "test tag 2"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=4, tags=3))

    def test_include_all_wildcard(self):
        self.config.include_tags = ["test tag *"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=4, tags=3))

        self.config.include_tags = ["*"]
        apply_filters(self.test_tree, self.config)
        self.assert_tree_stats(common.Stats(notebooks=3, notes=4, tags=3))


class CreationDateCLI(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.input = self.directory / "notes.zip"
        self.output = self.directory / "output"
        edited = dt.datetime(2026, 6, 3, tzinfo=dt.UTC)
        with zipfile.ZipFile(self.input, "w") as export:
            for title, day in (("Old", 1), ("Boundary", 2), ("New", 3), ("Undated", None)):
                note = {
                    "title": title,
                    "textContent": "Synthetic note",
                    "userEditedTimestampUsec": int(edited.timestamp()) * 10**6,
                }
                if day is not None:
                    created = dt.datetime(2026, 6, day, tzinfo=dt.UTC)
                    note["createdTimestampUsec"] = int(created.timestamp()) * 10**6
                export.writestr(f"{title}.json", json.dumps(note))

    def convert(self, *options):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "jimmy.jimmy_cli",
                "cli",
                str(self.input),
                "--format",
                "google_keep",
                "--output-folder",
                str(self.output),
                *options,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    def note_titles(self):
        return {path.stem for path in self.output.rglob("*.md")}

    def test_exclude_older_notes(self):
        result = self.convert("--exclude-notes-older-than", "2026-06-02")
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertEqual(self.note_titles(), {"Boundary", "New", "Undated"})

    def test_without_date_filter(self):
        result = self.convert()
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertEqual(self.note_titles(), {"Old", "Boundary", "New", "Undated"})

    def test_reject_invalid_dates(self):
        for date in ("2026-02-30", "20260602", "2026-W23-2", "2026-6-2"):
            with self.subTest(date=date):
                result = self.convert("--exclude-notes-older-than", date)
                self.assertEqual(result.returncode, 2)
                self.assertIn("Please specify a date in YYYY-MM-DD format.", result.stderr)
                self.assertFalse(self.output.exists())

    def test_date_filter_is_mutually_exclusive(self):
        for option in ("--include-notes", "--exclude-tags"):
            with self.subTest(option=option):
                result = self.convert("--exclude-notes-older-than", "2026-06-02", option, "*")
                self.assertEqual(result.returncode, 2)
                self.assertIn("not allowed with argument", result.stderr)
                self.assertFalse(self.output.exists())

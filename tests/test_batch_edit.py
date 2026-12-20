"""Unit tests for aas_batch_edit core editing and preview logic."""

from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_DIR = ROOT / "addons" / "aas_batch_edit"


def _load_logic() -> types.ModuleType:
    pkg_name = "_test_batch"
    if pkg_name not in sys.modules:
        pkg = types.ModuleType(pkg_name)
        pkg.__path__ = [str(ADDON_DIR)]
        sys.modules[pkg_name] = pkg
    full_name = f"{pkg_name}.logic"
    spec = importlib.util.spec_from_file_location(full_name, ADDON_DIR / "logic.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = mod
    spec.loader.exec_module(mod)
    return mod


logic = _load_logic()
EditMode = logic.EditMode
BatchEditSpec = logic.BatchEditSpec


class BatchEditLogicTests(unittest.TestCase):
    def test_replace_chapter_field_example(self) -> None:
        notes = [
            {"Front": "Q1", "Chapter": "1-A"},
            {"Front": "Q2", "Chapter": "2-B"},
            {"Front": "Q3", "Chapter": "3-A"},  # already matches
        ]
        spec = BatchEditSpec(field_name="Chapter", mode=EditMode.REPLACE, value="3-A")
        preview = logic.compute_preview(notes, spec)

        self.assertIsNone(preview.error)
        self.assertEqual(preview.total_notes, 3)
        self.assertEqual(preview.matching_field_notes, 3)
        self.assertEqual(preview.will_change_notes, 2)
        self.assertEqual(preview.unchanged_notes, 1)
        self.assertEqual(preview.skipped_missing_field, 0)
        self.assertEqual(preview.sample_before, "1-A")
        self.assertEqual(preview.sample_after, "3-A")

    def test_plain_text_html_escaping_vs_raw_html(self) -> None:
        plain_spec = BatchEditSpec(
            field_name="Front",
            mode=EditMode.REPLACE,
            value='a < b & "c"\nline 2',
            raw_html=False,
        )
        self.assertEqual(
            logic.apply_edit_to_value("old", plain_spec),
            'a &lt; b &amp; "c"<br>line 2',
        )

        raw_spec = BatchEditSpec(
            field_name="Front",
            mode=EditMode.REPLACE,
            value="<b>3-A</b>",
            raw_html=True,
        )
        self.assertEqual(logic.apply_edit_to_value("old", raw_spec), "<b>3-A</b>")

    def test_prepend_append_clear(self) -> None:
        self.assertEqual(
            logic.apply_edit_to_value(
                "Mitochondria",
                BatchEditSpec(field_name="Front", mode=EditMode.PREPEND, value="[Bio] "),
            ),
            "[Bio] Mitochondria",
        )
        self.assertEqual(
            logic.apply_edit_to_value(
                "Mitochondria",
                BatchEditSpec(field_name="Front", mode=EditMode.APPEND, value=" (Ch. 3)"),
            ),
            "Mitochondria (Ch. 3)",
        )
        self.assertEqual(
            logic.apply_edit_to_value(
                "anything",
                BatchEditSpec(field_name="Front", mode=EditMode.CLEAR),
            ),
            "",
        )

    def test_find_and_replace_plain_and_regex(self) -> None:
        # Case-insensitive plain text with literal backslash in replacement
        ci_spec = BatchEditSpec(
            field_name="Chapter",
            mode=EditMode.FIND_REPLACE,
            find_text="ch.",
            value=r"Unit \1",
            case_sensitive=False,
            use_regex=False,
        )
        self.assertEqual(logic.apply_edit_to_value("CH. 4", ci_spec), r"Unit \1 4")

        # Case-sensitive plain text
        cs_spec = BatchEditSpec(
            field_name="Chapter",
            mode=EditMode.FIND_REPLACE,
            find_text="Ch.",
            value="Unit",
            case_sensitive=True,
            use_regex=False,
        )
        self.assertEqual(logic.apply_edit_to_value("ch. 4 / Ch. 5", cs_spec), "ch. 4 / Unit 5")

        # Regex with capture group backreference
        rx_spec = BatchEditSpec(
            field_name="Chapter",
            mode=EditMode.FIND_REPLACE,
            find_text=r"Chapter\s+(\d+)",
            value=r"\1-A",
            use_regex=True,
            case_sensitive=False,
        )
        self.assertEqual(logic.apply_edit_to_value("chapter 3", rx_spec), "3-A")

    def test_validation_errors(self) -> None:
        empty_find = BatchEditSpec(field_name="Chapter", mode=EditMode.FIND_REPLACE, find_text="")
        p1 = logic.compute_preview([{"Chapter": "1"}], empty_find)
        self.assertIsNotNone(p1.error)

        bad_regex = BatchEditSpec(
            field_name="Chapter",
            mode=EditMode.FIND_REPLACE,
            find_text="[unclosed",
            use_regex=True,
        )
        p2 = logic.compute_preview([{"Chapter": "1"}], bad_regex)
        self.assertIsNotNone(p2.error)
        self.assertIn("regular expression", p2.error or "")

    def test_mixed_note_types_summary_and_skip(self) -> None:
        notes = [
            {"Front": "A", "Back": "B", "Chapter": "1"},
            {"Text": "Cloze {{c1::X}}", "Extra": "Y"},
            {"Front": "C", "Back": "D", "Chapter": "2"},
        ]
        summaries = logic.collect_field_summaries(notes)
        by_name = {s.name: s for s in summaries}
        self.assertEqual(by_name["Chapter"].display_label(), "Chapter (2 / 3 notes)")
        self.assertEqual(by_name["Text"].display_label(), "Text (1 / 3 notes)")

        spec = BatchEditSpec(field_name="Chapter", mode=EditMode.REPLACE, value="3-A")
        preview = logic.compute_preview(notes, spec)
        self.assertEqual(preview.matching_field_notes, 2)
        self.assertEqual(preview.will_change_notes, 2)
        self.assertEqual(preview.skipped_missing_field, 1)


if __name__ == "__main__":
    unittest.main()

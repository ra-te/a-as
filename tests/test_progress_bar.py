"""Unit tests for progress_bar (config, color gradients, overall daily progress math)."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_DIR = ROOT / "addons" / "progress_bar"


def _load_mod(module_name: str, path: Path) -> types.ModuleType:
    pkg_name = "_test_progress_bar"
    if pkg_name not in sys.modules:
        pkg = types.ModuleType(pkg_name)
        pkg.__path__ = [str(ADDON_DIR)]
        sys.modules[pkg_name] = pkg
    full_name = f"{pkg_name}.{module_name}"
    spec = importlib.util.spec_from_file_location(full_name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = mod
    spec.loader.exec_module(mod)
    return mod


config_mod = _load_mod("config", ADDON_DIR / "config.py")
progress_mod = _load_mod("progress", ADDON_DIR / "progress.py")


class _FakeDB:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def scalar(self, sql: str, *args: object):
        row = self._conn.execute(sql, args).fetchone()
        return row[0] if row else None


class _FakeSched:
    def __init__(
        self,
        new_count: int,
        learn_count: int,
        review_count: int,
        day_cutoff: int,
        today: int,
    ) -> None:
        self._tree = types.SimpleNamespace(
            new_count=new_count,
            learn_count=learn_count,
            review_count=review_count,
        )
        self.day_cutoff = day_cutoff
        self.today = today

    def deck_due_tree(self):
        return self._tree


class ProgressBarConfigTests(unittest.TestCase):
    def test_defaults_and_color_validation(self) -> None:
        cfg = config_mod.parse_config(None)
        self.assertEqual(cfg.colors, ("#ff4b4b", "#ffd43b", "#58cc02"))
        self.assertEqual(cfg.gradient_mode, "reveal")
        self.assertEqual(cfg.height, 16)
        self.assertTrue(cfg.show_text)

        custom = config_mod.parse_config(
            {
                "colors": ["#F00", "not-a-color", " #00FF00 ", "#00f"],
                "gradient_mode": "SOLID",
                "height": 999,
                "background_color": "#111",
                "text_color": "invalid",
            }
        )
        self.assertEqual(custom.colors, ("#ff0000", "#00ff00", "#0000ff"))
        self.assertEqual(custom.gradient_mode, "solid")
        self.assertEqual(custom.height, 36)
        self.assertEqual(custom.background_color, "#111111")
        self.assertEqual(custom.text_color, "")

        # All invalid colors fall back to red-yellow-green default
        fallback = config_mod.parse_config({"colors": ["bad", 123]})
        self.assertEqual(fallback.colors, ("#ff4b4b", "#ffd43b", "#58cc02"))


class GradientMathTests(unittest.TestCase):
    def test_gradient_stops_and_interpolation(self) -> None:
        colors = ("#ff0000", "#ffff00", "#00ff00")
        self.assertEqual(
            progress_mod.build_gradient_stops(colors),
            ((0.0, "#ff0000"), (0.5, "#ffff00"), (1.0, "#00ff00")),
        )
        self.assertEqual(progress_mod.interpolate_gradient_color(colors, 0.0), "#ff0000")
        self.assertEqual(progress_mod.interpolate_gradient_color(colors, 0.5), "#ffff00")
        self.assertEqual(progress_mod.interpolate_gradient_color(colors, 1.0), "#00ff00")
        self.assertEqual(progress_mod.interpolate_gradient_color(colors, 0.25), "#ff8000")

        # Single color returns flat endpoints
        self.assertEqual(
            progress_mod.build_gradient_stops(("#123456",)),
            ((0.0, "#123456"), (1.0, "#123456")),
        )
        self.assertEqual(progress_mod.interpolate_gradient_color(("#123456",), 0.7), "#123456")


class OverallDailyProgressTests(unittest.TestCase):
    def test_fetch_overall_daily_progress_handles_learning_and_graduated(self) -> None:
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute("CREATE TABLE cards (id INTEGER PRIMARY KEY, queue INTEGER, due INTEGER)")
            conn.execute("CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER)")

            day_cutoff = 1_800_086_400
            day_start_ms = (day_cutoff - 86400) * 1000
            sched_today = 500

            # Card 1: graduated to tomorrow (queue=2, due=501) -> DONE
            # Card 2: reviewed twice today (Again then Good -> due=502) -> DONE once
            # Card 3: still in intraday learning (queue=1) -> NOT DONE yet
            # Card 4: reviewed today then suspended (queue=-1) -> DONE
            # Card 5: reviewed yesterday (before day_start_ms) -> NOT counted today
            # Card 6: manual reschedule today (ease=0) -> NOT counted
            # Card 7: deleted card reviewed today -> DONE
            conn.executemany(
                "INSERT INTO cards (id, queue, due) VALUES (?, ?, ?)",
                [
                    (1, 2, 501),
                    (2, 2, 502),
                    (3, 1, 9999999),
                    (4, -1, 500),
                    (5, 2, 505),
                    (6, 2, 505),
                ],
            )
            conn.executemany(
                "INSERT INTO revlog (id, cid, ease) VALUES (?, ?, ?)",
                [
                    (day_start_ms + 1000, 1, 3),
                    (day_start_ms + 2000, 2, 1),
                    (day_start_ms + 3000, 2, 3),
                    (day_start_ms + 4000, 3, 3),
                    (day_start_ms + 5000, 4, 3),
                    (day_start_ms - 5000, 5, 3),
                    (day_start_ms + 6000, 6, 0),
                    (day_start_ms + 7000, 7, 3),
                ],
            )

            col = types.SimpleNamespace(
                db=_FakeDB(conn),
                sched=_FakeSched(
                    new_count=5,
                    learn_count=1,
                    review_count=10,
                    day_cutoff=day_cutoff,
                    today=sched_today,
                ),
            )
            prog = progress_mod.fetch_overall_daily_progress(col)
            # Cards 1, 2, 4, 7 completed = 4; remaining = 5 + 1 + 10 = 16; total = 20 -> 20%
            self.assertEqual(prog.done, 4)
            self.assertEqual(prog.remaining, 16)
            self.assertEqual(prog.total, 20)
            self.assertEqual(prog.percent, 20)
            self.assertAlmostEqual(prog.ratio, 0.2)
            self.assertEqual(prog.format_label("{done} / {total} ({percent}%)"), "4 / 20 (20%)")
            self.assertEqual(prog.format_label("{invalid_key}"), "4 / 20 (20%)")
            self.assertIn("5 new", prog.format_tooltip())
            self.assertIn("1 learning", prog.format_tooltip())
            self.assertIn("10 review", prog.format_tooltip())
        finally:
            conn.close()

    def test_empty_day_is_100_percent(self) -> None:
        prog = progress_mod.DailyProgress(0, 0, 0, 0)
        self.assertEqual(prog.total, 0)
        self.assertEqual(prog.ratio, 1.0)
        self.assertEqual(prog.percent, 100)
        self.assertIn("All caught up", prog.format_tooltip())


if __name__ == "__main__":
    unittest.main()

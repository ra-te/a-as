"""Unit tests for gamification (config, stats, heatmap, sound resolution)."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
import tempfile
import types
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_DIR = ROOT / "addons" / "gamification"


def _load_pkg_module(pkg_name: str, module_name: str, path: Path) -> types.ModuleType:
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


config_mod = _load_pkg_module("_test_gamif", "config", ADDON_DIR / "config.py")
stats_mod = _load_pkg_module("_test_gamif", "stats", ADDON_DIR / "stats.py")
heatmap_mod = _load_pkg_module("_test_gamif", "heatmap", ADDON_DIR / "heatmap.py")
reviewer_mod = _load_pkg_module("_test_gamif", "reviewer", ADDON_DIR / "reviewer.py")


class _FakeDB:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def all(self, sql: str, *args: object) -> list[tuple]:
        return self._conn.execute(sql, args).fetchall()


class _FakeCol:
    def __init__(self, conn: sqlite3.Connection, rollover: int = 4) -> None:
        self.db = _FakeDB(conn)
        self._rollover = rollover

    def get_preferences(self):
        return types.SimpleNamespace(
            scheduling=types.SimpleNamespace(rollover=self._rollover)
        )


class ConfigTests(unittest.TestCase):
    def test_defaults_and_clamping(self) -> None:
        cfg = config_mod.parse_config(None)
        self.assertTrue(cfg.enable_duolingo_buttons)
        self.assertTrue(cfg.enable_deck_complete_jingle)
        self.assertTrue(cfg.enable_deck_complete_sparkle)
        self.assertEqual(cfg.sound_volume, 0.6)
        self.assertEqual(cfg.heatmap_theme, "duolingo")
        self.assertEqual(cfg.heatmap_weeks, 52)
        self.assertIn("deck_complete", cfg.custom_sounds)

        clamped = config_mod.parse_config(
            {
                "sound_volume": 2.5,
                "heatmap_weeks": 999,
                "streak_min_reviews": -5,
                "heatmap_theme": "INVALID",
                "deck_browser_position": "TOP",
                "custom_sounds": {"good": "  chime.wav  "},
            }
        )
        self.assertEqual(clamped.sound_volume, 1.0)
        self.assertEqual(clamped.heatmap_weeks, 53)
        self.assertEqual(clamped.streak_min_reviews, 1)
        self.assertEqual(clamped.heatmap_theme, "duolingo")
        self.assertEqual(clamped.deck_browser_position, "top")
        self.assertEqual(clamped.custom_sounds["good"], "chime.wav")


class StatsTests(unittest.TestCase):
    def test_anki_today_respects_rollover(self) -> None:
        before_rollover = datetime(2026, 12, 20, 3, 45, 0)
        after_rollover = datetime(2026, 12, 20, 4, 5, 0)
        self.assertEqual(stats_mod.get_anki_today(4, before_rollover), date(2026, 12, 19))
        self.assertEqual(stats_mod.get_anki_today(4, after_rollover), date(2026, 12, 20))

    def test_fetch_daily_review_counts_filters_manual_entries(self) -> None:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE revlog (id INTEGER PRIMARY KEY, ease INTEGER)")

        # Local timestamps: 2026-12-19 14:00 (2 real + 1 manual), 2026-12-20 02:30 (before 4 AM -> Dec 19),
        # and 2026-12-20 10:00 (Dec 20).
        ts_dec19_a = int(datetime(2026, 12, 19, 14, 0, 0).timestamp() * 1000)
        ts_dec19_b = int(datetime(2026, 12, 19, 14, 1, 0).timestamp() * 1000)
        ts_dec19_manual = int(datetime(2026, 12, 19, 14, 2, 0).timestamp() * 1000)
        ts_dec20_early = int(datetime(2026, 12, 20, 2, 30, 0).timestamp() * 1000)
        ts_dec20_day = int(datetime(2026, 12, 20, 10, 0, 0).timestamp() * 1000)

        conn.executemany(
            "INSERT INTO revlog (id, ease) VALUES (?, ?)",
            [
                (ts_dec19_a, 3),
                (ts_dec19_b, 4),
                (ts_dec19_manual, 0),  # manual reschedule -> excluded
                (ts_dec20_early, 2),  # before 4 AM -> counts toward Dec 19
                (ts_dec20_day, 3),
            ],
        )
        col = _FakeCol(conn, rollover=4)
        try:
            self.assertEqual(stats_mod.get_rollover_hour(col), 4)
            counts = stats_mod.fetch_daily_review_counts(col, rollover_hour=4)
            self.assertEqual(counts, {date(2026, 12, 19): 3, date(2026, 12, 20): 1})
        finally:
            conn.close()

    def test_streak_active_today(self) -> None:
        today = date(2026, 12, 20)
        counts = {
            today - timedelta(days=5): 10,
            today - timedelta(days=2): 5,
            today - timedelta(days=1): 8,
            today: 12,
        }
        st = stats_mod.compute_streak_stats(counts, today)
        self.assertEqual(st.current_streak, 3)
        self.assertEqual(st.longest_streak, 3)
        self.assertTrue(st.studied_today)
        self.assertEqual(st.today_reviews, 12)
        self.assertEqual(st.total_days_studied, 4)

    def test_streak_preserved_before_today_review(self) -> None:
        today = date(2026, 12, 20)
        counts = {
            today - timedelta(days=3): 4,
            today - timedelta(days=2): 6,
            today - timedelta(days=1): 9,
        }
        st = stats_mod.compute_streak_stats(counts, today)
        self.assertEqual(st.current_streak, 3)
        self.assertEqual(st.longest_streak, 3)
        self.assertFalse(st.studied_today)
        self.assertEqual(st.today_reviews, 0)

    def test_streak_broken_and_min_reviews(self) -> None:
        today = date(2026, 12, 20)
        counts = {
            date(2026, 12, 1): 10,
            date(2026, 12, 2): 10,
            date(2026, 12, 3): 10,
            date(2026, 12, 4): 10,
            today: 2,  # below min_reviews=5
        }
        st = stats_mod.compute_streak_stats(counts, today, min_reviews=5)
        self.assertEqual(st.current_streak, 0)
        self.assertEqual(st.longest_streak, 4)
        self.assertFalse(st.studied_today)
        self.assertEqual(st.today_reviews, 2)

    def test_heatmap_grid_structure_and_levels(self) -> None:
        # 2026-12-20 is a Sunday (weekday == 6) -> no future cells in final week
        today = date(2026, 12, 20)
        counts = {
            today: 40,
            today - timedelta(days=1): 20,
            today - timedelta(days=2): 10,
            today - timedelta(days=3): 2,
        }
        hm = stats_mod.build_heatmap_data(counts, today, weeks=12)
        self.assertEqual(len(hm.weeks), 12)
        self.assertTrue(all(len(w) == 7 for w in hm.weeks))
        self.assertEqual(hm.total_reviews, 72)
        self.assertEqual(hm.active_days, 4)
        self.assertTrue(hm.weeks[-1][6].is_today)
        self.assertEqual(hm.weeks[-1][6].level, 4)

        # Mid-week day (Wednesday 2026-12-16) should mark Thu-Sun as future
        wed = date(2026, 12, 16)
        hm_mid = stats_mod.build_heatmap_data({wed: 5}, wed, weeks=8)
        self.assertTrue(hm_mid.weeks[-1][2].is_today)
        self.assertFalse(hm_mid.weeks[-1][2].is_future)
        self.assertTrue(all(cell.is_future for cell in hm_mid.weeks[-1][3:]))


class HeatmapRenderTests(unittest.TestCase):
    def test_render_widget_html_and_toggles(self) -> None:
        today = date(2026, 12, 20)
        counts = {today: 15, today - timedelta(days=1): 10}
        streak = stats_mod.compute_streak_stats(counts, today)
        hm = stats_mod.build_heatmap_data(counts, today, weeks=12)

        cfg = config_mod.AddonConfig(heatmap_theme="ocean", heatmap_weeks=12)
        html_out = heatmap_mod.render_deck_browser_widget(streak, hm, cfg)
        self.assertIn("aas-theme-ocean", html_out)
        self.assertIn("2 day streak", html_out)
        self.assertIn("Done today", html_out)
        self.assertIn("<svg class=\"aas-heatmap-svg\"", html_out)
        self.assertIn("15 reviews on Sun, Dec 20, 2026", html_out)

        hidden_cfg = config_mod.AddonConfig(show_streak=False, show_heatmap=False)
        self.assertEqual(heatmap_mod.render_deck_browser_widget(streak, hm, hidden_cfg), "")


class ReviewerTests(unittest.TestCase):
    def test_ease_mapping_for_button_counts(self) -> None:
        self.assertEqual(reviewer_mod.map_ease_to_rating(1, 4), "again")
        self.assertEqual(reviewer_mod.map_ease_to_rating(2, 4), "hard")
        self.assertEqual(reviewer_mod.map_ease_to_rating(3, 4), "good")
        self.assertEqual(reviewer_mod.map_ease_to_rating(4, 4), "easy")

        self.assertEqual(reviewer_mod.map_ease_to_rating(2, 3), "good")
        self.assertEqual(reviewer_mod.map_ease_to_rating(3, 3), "easy")
        self.assertEqual(reviewer_mod.map_ease_to_rating(2, 2), "good")

    def test_custom_sound_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sounds_dir = root / "user_files" / "sounds"
            sounds_dir.mkdir(parents=True)

            # No files -> None (use synth)
            cfg = config_mod.AddonConfig()
            self.assertIsNone(
                reviewer_mod.resolve_custom_sound_src("good", cfg, root, "gamification")
            )

            # Auto-detected file inside user_files/sounds
            (sounds_dir / "good.wav").write_bytes(b"RIFFdemo")
            url = reviewer_mod.resolve_custom_sound_src("good", cfg, root, "gamification")
            self.assertEqual(url, "/_addons/gamification/user_files/sounds/good.wav")

            (sounds_dir / "deck_complete.mp3").write_bytes(b"ID3jingle")
            jingle_url = reviewer_mod.resolve_custom_sound_src(
                "deck_complete", cfg, root, "gamification"
            )
            self.assertEqual(
                jingle_url, "/_addons/gamification/user_files/sounds/deck_complete.mp3"
            )

            # Path traversal attempt rejected
            bad_cfg = config_mod.parse_config({"custom_sounds": {"again": "../../secret.wav"}})
            self.assertIsNone(
                reviewer_mod.resolve_custom_sound_src("again", bad_cfg, root, "gamification")
            )

            # External absolute path -> data URI
            ext_file = root / "custom_ding.mp3"
            ext_file.write_bytes(b"ID3fakeaudio")
            ext_cfg = config_mod.parse_config({"custom_sounds": {"easy": str(ext_file)}})
            data_uri = reviewer_mod.resolve_custom_sound_src(
                "easy", ext_cfg, root, "gamification"
            )
            self.assertIsNotNone(data_uri)
            assert data_uri is not None
            self.assertTrue(data_uri.startswith("data:audio/"))
            self.assertIn(";base64,", data_uri)


if __name__ == "__main__":
    unittest.main()

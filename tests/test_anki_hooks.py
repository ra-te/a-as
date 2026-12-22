"""Mocked-Anki integration tests verifying add-on entry points, hooks, and undo wiring."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
import types
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class _HookList(list):
    pass


def _install_fake_anki() -> dict[str, object]:
    """Install lightweight mock `aqt` and `anki` modules into sys.modules."""
    saved = {
        name: sys.modules.get(name)
        for name in list(sys.modules)
        if name == "aqt" or name.startswith("aqt.") or name == "anki" or name.startswith("anki.")
    }

    class DeckBrowser:
        pass

    class DeckBrowserContent:
        def __init__(self, tree: str = "", stats: str = "") -> None:
            self.tree = tree
            self.stats = stats

    class Reviewer:
        pass

    class ReviewerBottomBar:
        pass

    class Overview:
        pass

    class TopToolbar:
        pass

    class WebContent:
        def __init__(self) -> None:
            self.css: list[str] = []
            self.js: list[str] = []
            self.head: str = ""
            self.body: str = ""

    class Browser:
        pass

    class OpChanges:
        pass

    class Collection:
        pass

    class _FakeWeb:
        def __init__(self) -> None:
            self.evals: list[str] = []
            self.gesture_required: bool | None = None
            self.adjusted = 0

        def eval(self, js: str) -> None:
            self.evals.append(js)

        def setPlaybackRequiresGesture(self, val: bool) -> None:
            self.gesture_required = val

        def adjustHeightToFit(self) -> None:
            self.adjusted += 1

        def isVisible(self) -> bool:
            return True

    class _FakeAddonManager:
        def __init__(self) -> None:
            self.web_exports: list[tuple[str, str]] = []
            self.configs: dict[str, dict] = {}

        def setWebExports(self, module_name: str, regex: str) -> None:
            self.web_exports.append((module_name, regex))

        def addonFromModule(self, module_name: str) -> str:
            return module_name.split(".")[0]

        def getConfig(self, module_name: str) -> dict:
            return self.configs.get(module_name, {})

    class _FakeMainLayout:
        def __init__(self) -> None:
            self.inserted: list[tuple[int, object]] = []

        def insertWidget(self, index: int, widget: object) -> None:
            self.inserted.append((index, widget))

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE cards (id INTEGER PRIMARY KEY, queue INTEGER, due INTEGER)")
    conn.execute("CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER)")
    now_s = int(datetime.now().timestamp())
    now_ms = now_s * 1000
    conn.execute("INSERT INTO cards (id, queue, due) VALUES (1, 2, 101)")
    conn.execute("INSERT INTO revlog (id, cid, ease) VALUES (?, 1, 3)", (now_ms,))

    toolbar_web = _FakeWeb()
    bottom_web = _FakeWeb()
    main_web = _FakeWeb()
    main_layout = _FakeMainLayout()

    due_counts = {"new": 3, "learn": 1, "review": 5}

    mw = types.SimpleNamespace(
        state="deckBrowser",
        mainLayout=main_layout,
        web=main_web,
        addonManager=_FakeAddonManager(),
        toolbar=types.SimpleNamespace(web=toolbar_web),
        reviewer=types.SimpleNamespace(bottom=types.SimpleNamespace(web=bottom_web)),
        col=types.SimpleNamespace(
            db=types.SimpleNamespace(
                all=lambda sql, *args: conn.execute(sql, args).fetchall(),
                scalar=lambda sql, *args: (
                    row[0] if (row := conn.execute(sql, args).fetchone()) else None
                ),
            ),
            get_preferences=lambda: types.SimpleNamespace(
                scheduling=types.SimpleNamespace(rollover=4)
            ),
            sched=types.SimpleNamespace(
                answerButtons=lambda _card: 4,
                day_cutoff=now_s + 3600,
                today=100,
                deck_due_tree=lambda: types.SimpleNamespace(
                    new_count=due_counts["new"],
                    learn_count=due_counts["learn"],
                    review_count=due_counts["review"],
                ),
            ),
        ),
    )

    gui_hooks = types.SimpleNamespace(
        webview_will_set_content=_HookList(),
        webview_did_inject_style_into_page=_HookList(),
        deck_browser_will_render_content=_HookList(),
        reviewer_did_show_question=_HookList(),
        reviewer_did_show_answer=_HookList(),
        reviewer_did_answer_card=_HookList(),
        browser_menus_did_init=_HookList(),
        browser_will_show_context_menu=_HookList(),
        profile_did_open=_HookList(),
        profile_will_close=_HookList(),
        state_did_change=_HookList(),
        operation_did_execute=_HookList(),
        sync_did_finish=_HookList(),
        day_did_change=_HookList(),
        theme_did_change=_HookList(),
        addon_config_editor_will_update_json=_HookList(),
    )

    ran_ops: list[object] = []

    class CollectionOp:
        def __init__(self, parent, op) -> None:
            self.parent = parent
            self.op = op
            self._success_cb = None

        def success(self, cb):
            self._success_cb = cb
            return self

        def run_in_background(self) -> None:
            ran_ops.append(self)

    tooltips: list[str] = []

    aqt_mod = types.ModuleType("aqt")
    aqt_mod.gui_hooks = gui_hooks
    aqt_mod.mw = mw

    aqt_deckbrowser = types.ModuleType("aqt.deckbrowser")
    aqt_deckbrowser.DeckBrowser = DeckBrowser
    aqt_deckbrowser.DeckBrowserContent = DeckBrowserContent

    aqt_reviewer = types.ModuleType("aqt.reviewer")
    aqt_reviewer.Reviewer = Reviewer
    aqt_reviewer.ReviewerBottomBar = ReviewerBottomBar

    aqt_overview = types.ModuleType("aqt.overview")
    aqt_overview.Overview = Overview

    aqt_toolbar = types.ModuleType("aqt.toolbar")
    aqt_toolbar.TopToolbar = TopToolbar

    aqt_webview = types.ModuleType("aqt.webview")
    aqt_webview.WebContent = WebContent

    aqt_browser = types.ModuleType("aqt.browser")
    aqt_browser.Browser = Browser

    aqt_operations = types.ModuleType("aqt.operations")
    aqt_operations.CollectionOp = CollectionOp

    aqt_utils = types.ModuleType("aqt.utils")
    aqt_utils.tooltip = lambda msg, parent=None: tooltips.append(msg)

    aqt_theme = types.ModuleType("aqt.theme")
    aqt_theme.theme_manager = types.SimpleNamespace(night_mode=True)

    aqt_qt = types.ModuleType("aqt.qt")

    class _DummyQtWidget:
        def __init__(self, *args, **kwargs) -> None:
            self._args = args
            self.shortcut = None
            self.visible = True
            self._height = 16
            self._tooltip = ""
            self.updates = 0
            self.triggered = types.SimpleNamespace(connect=lambda cb: None)
            self.valueChanged = types.SimpleNamespace(connect=lambda cb: None)

        def setShortcut(self, sc) -> None:
            self.shortcut = sc

        def setSizePolicy(self, *_args) -> None:
            pass

        def setFixedHeight(self, h: int) -> None:
            self._height = h

        def height(self) -> int:
            return self._height

        def setAttribute(self, *_args) -> None:
            pass

        def setToolTip(self, tip: str) -> None:
            self._tooltip = tip

        def setVisible(self, vis: bool) -> None:
            self.visible = vis

        def hide(self) -> None:
            self.visible = False

        def update(self) -> None:
            self.updates += 1

        def setDuration(self, _ms: int) -> None:
            pass

        def setEasingCurve(self, _curve: object) -> None:
            pass

        def setStartValue(self, _val: object) -> None:
            pass

        def setEndValue(self, _val: object) -> None:
            pass

        def stop(self) -> None:
            pass

        def start(self) -> None:
            pass

    for name in (
        "QAction",
        "QCheckBox",
        "QColor",
        "QComboBox",
        "QDialog",
        "QDialogButtonBox",
        "QFont",
        "QFontMetrics",
        "QFormLayout",
        "QFrame",
        "QHBoxLayout",
        "QKeySequence",
        "QLabel",
        "QLinearGradient",
        "QLineEdit",
        "QMenu",
        "QPainter",
        "QPlainTextEdit",
        "QPushButton",
        "QRectF",
        "QShortcut",
        "QVariantAnimation",
        "QVBoxLayout",
        "QWidget",
    ):
        setattr(aqt_qt, name, _DummyQtWidget)

    aqt_qt.QSizePolicy = types.SimpleNamespace(
        Policy=types.SimpleNamespace(Expanding=1, Fixed=2)
    )
    aqt_qt.QEasingCurve = types.SimpleNamespace(
        Type=types.SimpleNamespace(OutCubic=1)
    )
    aqt_qt.Qt = types.SimpleNamespace(
        WidgetAttribute=types.SimpleNamespace(WA_OpaquePaintEvent=1),
        PenStyle=types.SimpleNamespace(NoPen=0),
        AlignmentFlag=types.SimpleNamespace(AlignCenter=1),
        TextFormat=types.SimpleNamespace(PlainText=0),
    )
    pending_timers: list[object] = []

    def _schedule_timer(_ms: int, fn: object) -> None:
        pending_timers.append(fn)

    def _flush_timers() -> None:
        while pending_timers:
            fn = pending_timers.pop(0)
            fn()  # type: ignore[operator]

    aqt_qt.QTimer = types.SimpleNamespace(singleShot=_schedule_timer)

    anki_mod = types.ModuleType("anki")
    anki_collection = types.ModuleType("anki.collection")
    anki_collection.Collection = Collection
    anki_collection.OpChanges = OpChanges
    anki_notes = types.ModuleType("anki.notes")
    anki_notes.NoteId = int

    modules = {
        "aqt": aqt_mod,
        "aqt.deckbrowser": aqt_deckbrowser,
        "aqt.overview": aqt_overview,
        "aqt.reviewer": aqt_reviewer,
        "aqt.toolbar": aqt_toolbar,
        "aqt.webview": aqt_webview,
        "aqt.browser": aqt_browser,
        "aqt.operations": aqt_operations,
        "aqt.utils": aqt_utils,
        "aqt.theme": aqt_theme,
        "aqt.qt": aqt_qt,
        "anki": anki_mod,
        "anki.collection": anki_collection,
        "anki.notes": anki_notes,
    }
    sys.modules.update(modules)

    return {
        "saved": saved,
        "injected": list(modules.keys()),
        "conn": conn,
        "mw": mw,
        "gui_hooks": gui_hooks,
        "toolbar_web": toolbar_web,
        "bottom_web": bottom_web,
        "main_web": main_web,
        "main_layout": main_layout,
        "due_counts": due_counts,
        "DeckBrowser": DeckBrowser,
        "DeckBrowserContent": DeckBrowserContent,
        "Overview": Overview,
        "Reviewer": Reviewer,
        "ReviewerBottomBar": ReviewerBottomBar,
        "TopToolbar": TopToolbar,
        "WebContent": WebContent,
        "OpChanges": OpChanges,
        "ran_ops": ran_ops,
        "tooltips": tooltips,
        "flush_timers": _flush_timers,
    }


def _restore_sys_modules(env: dict[str, object], extra_prefixes: tuple[str, ...]) -> None:
    env["conn"].close()  # type: ignore[union-attr]
    for key in list(sys.modules):
        if any(key == p or key.startswith(p + ".") for p in extra_prefixes):
            sys.modules.pop(key, None)
    for key in env["injected"]:  # type: ignore[index]
        sys.modules.pop(key, None)
    for key, val in env["saved"].items():  # type: ignore[union-attr]
        if val is not None:
            sys.modules[key] = val


def _load_addon_package(pkg_name: str, addon_dir: Path) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        addon_dir / "__init__.py",
        submodule_search_locations=[str(addon_dir)],
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = mod
    spec.loader.exec_module(mod)
    return mod


class AnkiHookIntegrationTests(unittest.TestCase):
    def test_gamification_hooks_end_to_end(self) -> None:
        env = _install_fake_anki()
        try:
            _load_addon_package("gamification", ROOT / "addons" / "gamification")
            hooks = env["gui_hooks"]
            mw = env["mw"]

            self.assertEqual(len(mw.addonManager.web_exports), 1)
            self.assertEqual(len(hooks.webview_will_set_content), 1)
            self.assertEqual(len(hooks.deck_browser_will_render_content), 1)
            self.assertEqual(len(hooks.reviewer_did_answer_card), 1)

            # TopToolbar injects audio.js and unlocks autoplay before load
            wc_toolbar = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_toolbar, env["TopToolbar"]())
            self.assertIn("/_addons/gamification/web/audio.js", wc_toolbar.js)
            self.assertFalse(env["toolbar_web"].gesture_required)

            # ReviewerBottomBar injects buttons.css + Show Answer class + audio.js
            wc_bottom = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_bottom, env["ReviewerBottomBar"]())
            self.assertIn("/_addons/gamification/web/buttons.css", wc_bottom.css)
            self.assertIn("/_addons/gamification/web/audio.js", wc_bottom.js)
            self.assertIn("aas-style-show-answer", wc_bottom.head)

            # DeckBrowser injects deckbrowser.css + streak & heatmap HTML
            wc_db = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_db, env["DeckBrowser"]())
            self.assertIn("/_addons/gamification/web/deckbrowser.css", wc_db.css)

            content = env["DeckBrowserContent"](tree="<table>decks</table>", stats="<p>stats</p>")
            hooks.deck_browser_will_render_content[0](env["DeckBrowser"](), content)
            self.assertIn("aas-gamification-widget", content.stats)
            self.assertIn("1 day streak", content.stats)

            # Showing first question warms up audio before the first card is answered
            hooks.reviewer_did_show_question[0](object())
            env["flush_timers"]()
            self.assertTrue(any("warmup()" in js for js in env["toolbar_web"].evals))

            # Answering a non-final card -> next question shows -> plays normal Good sound only
            env["toolbar_web"].evals.clear()
            hooks.reviewer_did_show_answer[0](object())
            env["flush_timers"]()
            self.assertGreaterEqual(env["bottom_web"].adjusted, 1)
            hooks.reviewer_did_answer_card[0](mw.reviewer, object(), 3)
            hooks.reviewer_did_show_question[0](object())
            env["flush_timers"]()
            play_evals = [js for js in env["toolbar_web"].evals if "playRating(" in js]
            self.assertEqual(len(play_evals), 1)
            self.assertIn('playRating("good", 0.600, null)', play_evals[0])

            # Answering the final card (modern Anki congrats.html via load_ts_page):
            # state_did_change fires BEFORE congrats.html finishes loading, then
            # webview_did_inject_style_into_page fires for bottomWeb (ignored) and mw.web (sparkle!)
            env["toolbar_web"].evals.clear()
            env["main_web"].evals.clear()
            hooks.reviewer_did_answer_card[0](mw.reviewer, object(), 3)
            hooks.state_did_change[0]("overview", "review")
            play_evals = [js for js in env["toolbar_web"].evals if "playRating(" in js]
            self.assertEqual(len(play_evals), 1)
            self.assertIn('playRating("deck_complete", 0.600, null)', play_evals[0])

            # Bottom bar load must NOT consume the pending sparkle
            hooks.webview_did_inject_style_into_page[0](env["bottom_web"])
            self.assertEqual(env["main_web"].evals, [])

            # Main congrats.html webview load triggers the inline sparkle once
            hooks.webview_did_inject_style_into_page[0](env["main_web"])
            self.assertEqual(len(env["main_web"].evals), 1)
            self.assertIn("aas-sparkle-layer", env["main_web"].evals[0])

            # Flushing the 350ms safety timer does NOT double-fire the sparkle
            env["flush_timers"]()
            self.assertEqual(len(env["main_web"].evals), 1)

            # Answering the final card when Overview uses stdHtml (legacy path)
            env["toolbar_web"].evals.clear()
            hooks.reviewer_did_answer_card[0](mw.reviewer, object(), 3)
            wc_overview = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_overview, env["Overview"]())
            self.assertIn("/_addons/gamification/web/sparkle.css", wc_overview.css)
            self.assertIn("/_addons/gamification/web/sparkle.js", wc_overview.js)

            hooks.state_did_change[0]("overview", "review")
            env["flush_timers"]()
            play_evals = [js for js in env["toolbar_web"].evals if "playRating(" in js]
            self.assertEqual(len(play_evals), 1)
            self.assertIn('playRating("deck_complete", 0.600, null)', play_evals[0])

            # Manual navigation from review -> overview without answering triggers neither sound nor sparkle
            env["toolbar_web"].evals.clear()
            env["main_web"].evals.clear()
            wc_manual = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_manual, env["Overview"]())
            hooks.state_did_change[0]("overview", "review")
            hooks.webview_did_inject_style_into_page[0](env["main_web"])
            env["flush_timers"]()
            self.assertEqual(wc_manual.css, [])
            self.assertEqual(wc_manual.js, [])
            self.assertEqual(env["toolbar_web"].evals, [])
            self.assertEqual(env["main_web"].evals, [])

            # Disabling deck-complete jingle falls back to the normal rating sound on final card
            mw.addonManager.configs["gamification"] = {
                "enable_deck_complete_jingle": False,
                "enable_deck_complete_sparkle": False,
            }
            env["toolbar_web"].evals.clear()
            hooks.reviewer_did_answer_card[0](mw.reviewer, object(), 4)
            wc_no_sparkle = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_no_sparkle, env["Overview"]())
            hooks.state_did_change[0]("overview", "review")
            env["flush_timers"]()
            self.assertEqual(wc_no_sparkle.css, [])
            play_evals = [js for js in env["toolbar_web"].evals if "playRating(" in js]
            self.assertEqual(len(play_evals), 1)
            self.assertIn('playRating("easy", 0.600, null)', play_evals[0])
        finally:
            _restore_sys_modules(env, ("gamification",))

    def test_batch_edit_hooks_and_single_step_undo(self) -> None:
        env = _install_fake_anki()
        try:
            _load_addon_package("batch_edit", ROOT / "addons" / "batch_edit")
            hooks = env["gui_hooks"]
            self.assertEqual(len(hooks.browser_menus_did_init), 1)
            self.assertEqual(len(hooks.browser_will_show_context_menu), 1)

            added_actions: list[object] = []
            fake_menu = types.SimpleNamespace(
                addSeparator=lambda: added_actions.append("SEP"),
                addAction=lambda a: added_actions.append(a),
            )
            fake_browser = types.SimpleNamespace(
                form=types.SimpleNamespace(menu_Notes=fake_menu),
                selected_notes=lambda: [1, 2],
            )
            hooks.browser_menus_did_init[0](fake_browser)
            self.assertEqual(len(added_actions), 2)

            dialog_mod = sys.modules["batch_edit.dialog"]
            logic_mod = sys.modules["batch_edit.logic"]

            notes = {
                1: {"Front": "Q1", "Chapter": "1-A"},
                2: {"Front": "Q2", "Chapter": "2-B"},
                3: {"Text": "Cloze without chapter"},
            }
            undo_log: list[tuple] = []
            updated_batches: list[list] = []

            class _FakeUndoCol:
                def get_note(self, nid: int):
                    return notes[nid]

                def add_custom_undo_entry(self, label: str) -> int:
                    undo_log.append(("start", label))
                    return 42

                def update_notes(self, batch: list) -> None:
                    updated_batches.append(list(batch))

                def merge_undo_entries(self, pos: int):
                    undo_log.append(("merge", pos))
                    return env["OpChanges"]()

            spec = logic_mod.BatchEditSpec(
                field_name="Chapter",
                mode=logic_mod.EditMode.REPLACE,
                value="3-A",
            )
            dialog_mod._execute_batch_edit(fake_browser, [1, 2, 3], spec)
            self.assertEqual(len(env["ran_ops"]), 1)

            op = env["ran_ops"][0]
            changes = op.op(_FakeUndoCol())
            op._success_cb(changes)

            self.assertEqual(notes[1]["Chapter"], "3-A")
            self.assertEqual(notes[2]["Chapter"], "3-A")
            self.assertNotIn("Chapter", notes[3])
            self.assertEqual(len(updated_batches), 1)
            self.assertEqual(len(updated_batches[0]), 2)
            self.assertEqual(undo_log, [("start", "Batch Edit (Chapter)"), ("merge", 42)])
            self.assertEqual(env["tooltips"], ['Updated 2 notes in "Chapter".'])
        finally:
            _restore_sys_modules(env, ("batch_edit",))

    def test_progress_bar_mounts_at_top_and_tracks_updates(self) -> None:
        env = _install_fake_anki()
        try:
            _load_addon_package("progress_bar", ROOT / "addons" / "progress_bar")
            hooks = env["gui_hooks"]
            mw = env["mw"]
            layout = env["main_layout"]

            # Inserted at index 0 (very top of mainLayout)
            self.assertEqual(len(layout.inserted), 1)
            idx, bar = layout.inserted[0]
            self.assertEqual(idx, 0)
            self.assertTrue(bar.visible)
            # 1 done + (3 new + 1 learn + 5 review = 9 remaining) = 10 total -> 10%
            self.assertIn("1 / 10 (10%)", bar._tooltip)

            # Respects only_during_review config when changing states
            mw.addonManager.configs["progress_bar"] = {
                "only_during_review": True,
                "colors": ["#ff0000", "#ffff00", "#00ff00"],
            }
            mw.state = "deckBrowser"
            hooks.state_did_change[0]("deckBrowser", "startup")
            self.assertFalse(bar.visible)

            mw.state = "review"
            hooks.state_did_change[0]("review", "deckBrowser")
            self.assertTrue(bar.visible)

            # Answering a card refreshes remaining & done counts
            env["due_counts"]["review"] = 4
            hooks.reviewer_did_answer_card[0](mw.reviewer, object(), 3)
            self.assertIn("1 / 9 (11%)", bar._tooltip)

            # Closing profile hides the bar cleanly
            hooks.profile_will_close[0]()
            self.assertFalse(bar.visible)
        finally:
            _restore_sys_modules(env, ("progress_bar",))


if __name__ == "__main__":
    unittest.main()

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

    class ReviewerBottomBar:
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

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE revlog (id INTEGER PRIMARY KEY, ease INTEGER)")
    now_ms = int(datetime.now().timestamp() * 1000)
    conn.execute("INSERT INTO revlog (id, ease) VALUES (?, ?)", (now_ms, 3))

    toolbar_web = _FakeWeb()
    bottom_web = _FakeWeb()

    mw = types.SimpleNamespace(
        addonManager=_FakeAddonManager(),
        toolbar=types.SimpleNamespace(web=toolbar_web),
        reviewer=types.SimpleNamespace(bottom=types.SimpleNamespace(web=bottom_web)),
        col=types.SimpleNamespace(
            db=types.SimpleNamespace(all=lambda sql, *args: conn.execute(sql, args).fetchall()),
            get_preferences=lambda: types.SimpleNamespace(
                scheduling=types.SimpleNamespace(rollover=4)
            ),
            sched=types.SimpleNamespace(answerButtons=lambda _card: 4),
        ),
    )

    gui_hooks = types.SimpleNamespace(
        webview_will_set_content=_HookList(),
        deck_browser_will_render_content=_HookList(),
        reviewer_did_show_question=_HookList(),
        reviewer_did_show_answer=_HookList(),
        reviewer_did_answer_card=_HookList(),
        browser_menus_did_init=_HookList(),
        browser_will_show_context_menu=_HookList(),
    )

    # Operations capture for Batch Edit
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
    aqt_reviewer.ReviewerBottomBar = ReviewerBottomBar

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

    aqt_qt = types.ModuleType("aqt.qt")

    class _DummyQtWidget:
        def __init__(self, *args, **kwargs) -> None:
            self._args = args
            self.shortcut = None
            self.triggered = types.SimpleNamespace(connect=lambda cb: None)

        def setShortcut(self, sc) -> None:
            self.shortcut = sc

    for name in (
        "QAction",
        "QCheckBox",
        "QComboBox",
        "QDialog",
        "QDialogButtonBox",
        "QFormLayout",
        "QFrame",
        "QHBoxLayout",
        "QKeySequence",
        "QLabel",
        "QLineEdit",
        "QMenu",
        "QPlainTextEdit",
        "QPushButton",
        "QShortcut",
        "Qt",
        "QVBoxLayout",
    ):
        setattr(aqt_qt, name, _DummyQtWidget)

    aqt_qt.QTimer = types.SimpleNamespace(singleShot=lambda _ms, fn: fn())

    anki_mod = types.ModuleType("anki")
    anki_collection = types.ModuleType("anki.collection")
    anki_collection.Collection = Collection
    anki_collection.OpChanges = OpChanges
    anki_notes = types.ModuleType("anki.notes")
    anki_notes.NoteId = int

    modules = {
        "aqt": aqt_mod,
        "aqt.deckbrowser": aqt_deckbrowser,
        "aqt.reviewer": aqt_reviewer,
        "aqt.toolbar": aqt_toolbar,
        "aqt.webview": aqt_webview,
        "aqt.browser": aqt_browser,
        "aqt.operations": aqt_operations,
        "aqt.utils": aqt_utils,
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
        "DeckBrowser": DeckBrowser,
        "DeckBrowserContent": DeckBrowserContent,
        "ReviewerBottomBar": ReviewerBottomBar,
        "TopToolbar": TopToolbar,
        "WebContent": WebContent,
        "OpChanges": OpChanges,
        "ran_ops": ran_ops,
        "tooltips": tooltips,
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
            _load_addon_package("aas_gamification", ROOT / "addons" / "aas_gamification")
            hooks = env["gui_hooks"]
            mw = env["mw"]

            self.assertEqual(len(mw.addonManager.web_exports), 1)
            self.assertEqual(len(hooks.webview_will_set_content), 1)
            self.assertEqual(len(hooks.deck_browser_will_render_content), 1)
            self.assertEqual(len(hooks.reviewer_did_answer_card), 1)

            # TopToolbar injects audio.js and unlocks autoplay before load
            wc_toolbar = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_toolbar, env["TopToolbar"]())
            self.assertIn("/_addons/aas_gamification/web/audio.js", wc_toolbar.js)
            self.assertFalse(env["toolbar_web"].gesture_required)

            # ReviewerBottomBar injects buttons.css + Show Answer class + audio.js
            wc_bottom = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_bottom, env["ReviewerBottomBar"]())
            self.assertIn("/_addons/aas_gamification/web/buttons.css", wc_bottom.css)
            self.assertIn("/_addons/aas_gamification/web/audio.js", wc_bottom.js)
            self.assertIn("aas-style-show-answer", wc_bottom.head)

            # DeckBrowser injects deckbrowser.css + streak & heatmap HTML
            wc_db = env["WebContent"]()
            hooks.webview_will_set_content[0](wc_db, env["DeckBrowser"]())
            self.assertIn("/_addons/aas_gamification/web/deckbrowser.css", wc_db.css)

            content = env["DeckBrowserContent"](tree="<table>decks</table>", stats="<p>stats</p>")
            hooks.deck_browser_will_render_content[0](env["DeckBrowser"](), content)
            self.assertIn("aas-gamification-widget", content.stats)
            self.assertIn("1 day streak", content.stats)

            # Showing question warms up audio before the first card is answered
            hooks.reviewer_did_show_question[0](object())
            self.assertTrue(any("warmup()" in js for js in env["toolbar_web"].evals))

            # Answering a card adjusts bottom bar and triggers Good sound on toolbar_web
            hooks.reviewer_did_show_answer[0](object())
            self.assertGreaterEqual(env["bottom_web"].adjusted, 1)
            hooks.reviewer_did_answer_card[0](mw.reviewer, object(), 3)
            self.assertTrue(
                any('playRating("good", 0.600, null)' in js for js in env["toolbar_web"].evals)
            )
        finally:
            _restore_sys_modules(env, ("aas_gamification",))

    def test_batch_edit_hooks_and_single_step_undo(self) -> None:
        env = _install_fake_anki()
        try:
            _load_addon_package("aas_batch_edit", ROOT / "addons" / "aas_batch_edit")
            hooks = env["gui_hooks"]
            self.assertEqual(len(hooks.browser_menus_did_init), 1)
            self.assertEqual(len(hooks.browser_will_show_context_menu), 1)

            # Verify menu registration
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

            # Verify CollectionOp undo workflow via _execute_batch_edit
            dialog_mod = sys.modules["aas_batch_edit.dialog"]
            logic_mod = sys.modules["aas_batch_edit.logic"]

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
            _restore_sys_modules(env, ("aas_batch_edit",))


if __name__ == "__main__":
    unittest.main()

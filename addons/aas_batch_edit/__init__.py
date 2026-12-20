"""a-as Batch Edit — Edit a field across multiple selected Anki notes at once."""

from __future__ import annotations

from aqt import gui_hooks, mw
from aqt.browser import Browser
from aqt.qt import QAction, QKeySequence, QMenu

from .dialog import launch_batch_edit


def _get_shortcut() -> str:
    if mw is None or mw.addonManager is None:
        return "Ctrl+Alt+E"
    cfg = mw.addonManager.getConfig(__name__) or {}
    shortcut = cfg.get("shortcut", "Ctrl+Alt+E")
    return shortcut.strip() if isinstance(shortcut, str) else "Ctrl+Alt+E"


def _on_browser_menus_did_init(browser: Browser) -> None:
    action = QAction("Batch Edit Fields...", browser)
    shortcut = _get_shortcut()
    if shortcut:
        action.setShortcut(QKeySequence(shortcut))
    action.triggered.connect(lambda _checked=False, b=browser: launch_batch_edit(b, __name__))
    browser.form.menu_Notes.addSeparator()
    browser.form.menu_Notes.addAction(action)


def _on_browser_will_show_context_menu(browser: Browser, menu: QMenu) -> None:
    if not browser.selected_notes():
        return
    menu.addSeparator()
    action = QAction("Batch Edit Fields...", menu)
    action.triggered.connect(lambda _checked=False, b=browser: launch_batch_edit(b, __name__))
    menu.addAction(action)


def _init() -> None:
    gui_hooks.browser_menus_did_init.append(_on_browser_menus_did_init)
    gui_hooks.browser_will_show_context_menu.append(_on_browser_will_show_context_menu)


_init()

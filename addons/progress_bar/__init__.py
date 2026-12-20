"""Progress Bar — Top overall daily progress bar for new and due cards."""

from __future__ import annotations

from typing import Any

from aqt import gui_hooks, mw
from aqt.qt import QTimer

from .config import load_config
from .progress import fetch_overall_daily_progress
from .widget import TopProgressBar

_bar: TopProgressBar | None = None


def _find_main_layout() -> Any:
    if mw is None:
        return None
    layout = getattr(mw, "mainLayout", None)
    if layout is not None and hasattr(layout, "insertWidget"):
        return layout
    central = mw.centralWidget() if hasattr(mw, "centralWidget") else None
    if central is not None:
        c_layout = central.layout()
        if c_layout is not None and hasattr(c_layout, "insertWidget"):
            return c_layout
    return None


def _ensure_bar() -> TopProgressBar | None:
    global _bar
    if mw is None:
        return None
    if _bar is not None:
        return _bar

    layout = _find_main_layout()
    if layout is None:
        return None

    _bar = TopProgressBar(mw)
    layout.insertWidget(0, _bar)
    return _bar


def _should_be_visible(state: str, only_during_review: bool) -> bool:
    if state in ("profileManager", "startup", "resetRequired"):
        return False
    if only_during_review:
        return state == "review"
    return state in ("deckBrowser", "overview", "review")


def refresh_progress(*, snap: bool = False, state_override: str | None = None) -> None:
    if mw is None or mw.col is None:
        if _bar is not None:
            _bar.hide()
        return

    bar = _ensure_bar()
    if bar is None:
        return

    cfg = load_config(__name__)
    state = state_override if state_override is not None else str(getattr(mw, "state", ""))
    visible = _should_be_visible(state, cfg.only_during_review)
    bar.setVisible(visible)
    if not visible:
        return

    progress = fetch_overall_daily_progress(mw.col)
    bar.apply_state(progress, cfg, snap=snap)


def _on_profile_did_open() -> None:
    refresh_progress(snap=True)


def _on_profile_will_close() -> None:
    if _bar is not None:
        _bar.hide()


def _on_state_did_change(new_state: str, _old_state: str) -> None:
    refresh_progress(snap=False, state_override=new_state)


def _on_reviewer_did_answer_card(_reviewer: Any, _card: Any, _ease: int) -> None:
    refresh_progress(snap=False)


def _on_operation_did_execute(_changes: Any, _handler: Any) -> None:
    refresh_progress(snap=False)


def _on_sync_did_finish() -> None:
    refresh_progress(snap=False)


def _on_day_did_change() -> None:
    refresh_progress(snap=True)


def _on_theme_did_change() -> None:
    if _bar is not None:
        _bar.update()


def _on_config_will_update(text: str, addon: str) -> str:
    if mw is not None and mw.addonManager is not None:
        my_pkg = mw.addonManager.addonFromModule(__name__)
        if addon == my_pkg:
            QTimer.singleShot(0, lambda: refresh_progress(snap=True))
    return text


def _init() -> None:
    gui_hooks.profile_did_open.append(_on_profile_did_open)
    gui_hooks.profile_will_close.append(_on_profile_will_close)
    gui_hooks.state_did_change.append(_on_state_did_change)
    gui_hooks.reviewer_did_answer_card.append(_on_reviewer_did_answer_card)
    gui_hooks.operation_did_execute.append(_on_operation_did_execute)
    gui_hooks.sync_did_finish.append(_on_sync_did_finish)

    if hasattr(gui_hooks, "day_did_change"):
        gui_hooks.day_did_change.append(_on_day_did_change)
    if hasattr(gui_hooks, "theme_did_change"):
        gui_hooks.theme_did_change.append(_on_theme_did_change)
    if hasattr(gui_hooks, "addon_config_editor_will_update_json"):
        gui_hooks.addon_config_editor_will_update_json.append(_on_config_will_update)

    # Handle case where profile is already open when add-on loads.
    if mw is not None and getattr(mw, "col", None) is not None:
        refresh_progress(snap=True)


_init()

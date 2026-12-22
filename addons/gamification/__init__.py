"""Gamification — Duolingo-inspired buttons, audio feedback, streak, and heatmap."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from aqt import gui_hooks, mw
from aqt.deckbrowser import DeckBrowser, DeckBrowserContent
from aqt.overview import Overview
from aqt.reviewer import Reviewer, ReviewerBottomBar
from aqt.toolbar import TopToolbar
from aqt.webview import WebContent

from .config import load_config
from .heatmap import render_deck_browser_widget
from .reviewer import ReviewerController, allow_autoplay
from .stats import (
    build_heatmap_data,
    compute_streak_stats,
    fetch_daily_review_counts,
    get_anki_today,
    get_rollover_hour,
)

ADDON_DIR = Path(__file__).resolve().parent
_controller = ReviewerController(__name__, ADDON_DIR)


def _setup_web_exports() -> None:
    if mw is None or mw.addonManager is None:
        return
    mw.addonManager.setWebExports(
        __name__,
        r"(web|user_files)/.*\.(css|js|wav|mp3|ogg|m4a|flac|svg)",
    )


def _on_webview_will_set_content(web_content: WebContent, context: Any) -> None:
    if mw is None or mw.addonManager is None:
        return

    pkg = mw.addonManager.addonFromModule(__name__)
    cfg = load_config(__name__)

    if isinstance(context, ReviewerBottomBar):
        if cfg.enable_duolingo_buttons:
            web_content.css.append(f"/_addons/{pkg}/web/buttons.css")
            if cfg.style_show_answer_button:
                web_content.head += (
                    "<script>document.documentElement.classList.add('aas-style-show-answer');</script>"
                )
        web_content.js.append(f"/_addons/{pkg}/web/audio.js")
        allow_autoplay(getattr(getattr(mw.reviewer, "bottom", None), "web", None))
        return

    if isinstance(context, TopToolbar):
        web_content.js.append(f"/_addons/{pkg}/web/audio.js")
        allow_autoplay(getattr(getattr(mw, "toolbar", None), "web", None))
        _controller.mark_toolbar_ready()
        return

    if isinstance(context, DeckBrowser):
        if cfg.show_streak or cfg.show_heatmap:
            web_content.css.append(f"/_addons/{pkg}/web/deckbrowser.css")

    if (
        (_controller.has_pending_answer() or _controller.has_pending_sparkle())
        and cfg.enable_deck_complete_sparkle
        and not isinstance(context, Reviewer)
        and (
            isinstance(context, (Overview, DeckBrowser))
            or (getattr(mw, "web", None) is not None and getattr(context, "web", None) is mw.web)
        )
    ):
        web_content.css.append(f"/_addons/{pkg}/web/sparkle.css")
        web_content.js.append(f"/_addons/{pkg}/web/sparkle.js")
        _controller.mark_sparkle_injected()


def _on_deck_browser_will_render_content(
    deck_browser: DeckBrowser,
    content: DeckBrowserContent,
) -> None:
    if mw is None or mw.col is None:
        return

    cfg = load_config(__name__)
    if not cfg.show_streak and not cfg.show_heatmap:
        return

    rollover = get_rollover_hour(mw.col)
    today = get_anki_today(rollover)
    daily_counts = fetch_daily_review_counts(mw.col, rollover)
    streak = compute_streak_stats(daily_counts, today, min_reviews=cfg.streak_min_reviews)
    heatmap = build_heatmap_data(daily_counts, today, weeks=cfg.heatmap_weeks)
    widget_html = render_deck_browser_widget(streak, heatmap, cfg)
    if not widget_html:
        return

    if cfg.deck_browser_position == "top":
        content.tree = widget_html + content.tree
    else:
        content.stats += widget_html


def _on_reviewer_did_show_question(card: Any) -> None:
    _controller.on_show_question(card, load_config(__name__))


def _on_reviewer_did_show_answer(card: Any) -> None:
    _controller.on_show_answer(card, load_config(__name__))


def _on_reviewer_did_answer_card(reviewer: Any, card: Any, ease: int) -> None:
    _controller.on_answer_card(reviewer, card, ease, load_config(__name__))


def _on_state_did_change(new_state: str, old_state: str) -> None:
    _controller.on_state_did_change(new_state, old_state, load_config(__name__))


def _on_webview_did_inject_style(webview: Any) -> None:
    _controller.on_webview_did_inject_style(webview, load_config(__name__))


def _init() -> None:
    _setup_web_exports()
    gui_hooks.webview_will_set_content.append(_on_webview_will_set_content)
    gui_hooks.deck_browser_will_render_content.append(_on_deck_browser_will_render_content)
    gui_hooks.reviewer_did_show_question.append(_on_reviewer_did_show_question)
    gui_hooks.reviewer_did_show_answer.append(_on_reviewer_did_show_answer)
    gui_hooks.reviewer_did_answer_card.append(_on_reviewer_did_answer_card)
    gui_hooks.state_did_change.append(_on_state_did_change)
    if hasattr(gui_hooks, "webview_did_inject_style_into_page"):
        gui_hooks.webview_did_inject_style_into_page.append(_on_webview_did_inject_style)


_init()

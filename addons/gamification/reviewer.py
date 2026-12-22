"""Reviewer button styling, sound path resolution, and audio playback."""

from __future__ import annotations

import base64
import json
import mimetypes
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .config import AddonConfig

SUPPORTED_AUDIO_EXTS = (".wav", ".mp3", ".ogg", ".m4a", ".flac")
MAX_EXTERNAL_AUDIO_BYTES = 5 * 1024 * 1024  # 5 MiB guard

# Cache (resolved_path_str, mtime_ns) -> data URI for external custom sound files.
_DATA_URI_CACHE: dict[tuple[str, int], str] = {}


def map_ease_to_rating(ease: int, button_count: int = 4) -> str:
    """Map Anki's numeric ease (1..4) and button count to a semantic rating name."""
    if button_count <= 2:
        return "again" if ease <= 1 else "good"
    if button_count == 3:
        if ease <= 1:
            return "again"
        if ease == 2:
            return "good"
        return "easy"
    if ease <= 1:
        return "again"
    if ease == 2:
        return "hard"
    if ease == 3:
        return "good"
    return "easy"


def _file_to_data_uri(path: Path) -> str | None:
    try:
        stat = path.stat()
    except OSError:
        return None
    if not path.is_file() or stat.st_size <= 0 or stat.st_size > MAX_EXTERNAL_AUDIO_BYTES:
        return None

    cache_key = (str(path.resolve()), stat.st_mtime_ns)
    cached = _DATA_URI_CACHE.get(cache_key)
    if cached is not None:
        return cached

    mime, _ = mimetypes.guess_type(path.name)
    if not mime:
        mime = "audio/wav"

    try:
        raw = path.read_bytes()
    except OSError:
        return None

    encoded = base64.b64encode(raw).decode("ascii")
    data_uri = f"data:{mime};base64,{encoded}"
    _DATA_URI_CACHE[cache_key] = data_uri
    return data_uri


def resolve_custom_sound_src(
    rating: str,
    config: AddonConfig,
    addon_dir: Path,
    addon_package: str,
) -> str | None:
    """Resolve an optional custom audio override to a webview-playable URL or data URI.

    Resolution order:
    1. Explicit path in config.custom_sounds[rating] (absolute path or relative to user_files/sounds).
    2. Auto-detected user_files/sounds/<rating>.{wav,mp3,ogg,m4a,flac}.
    3. None (use built-in Web Audio synthesizer).
    """
    sounds_dir = (addon_dir / "user_files" / "sounds").resolve()
    configured = config.custom_sounds.get(rating, "").strip()

    if configured:
        candidate = Path(configured).expanduser()
        if candidate.is_absolute():
            if candidate.suffix.lower() in SUPPORTED_AUDIO_EXTS and candidate.is_file():
                return _file_to_data_uri(candidate)
            return None

        resolved = (sounds_dir / candidate).resolve()
        try:
            rel = resolved.relative_to(sounds_dir)
        except ValueError:
            return None
        if resolved.suffix.lower() in SUPPORTED_AUDIO_EXTS and resolved.is_file():
            rel_url = quote(rel.as_posix(), safe="/")
            return f"/_addons/{addon_package}/user_files/sounds/{rel_url}"
        return None

    if sounds_dir.is_dir():
        for ext in SUPPORTED_AUDIO_EXTS:
            auto_path = sounds_dir / f"{rating}{ext}"
            if auto_path.is_file():
                return f"/_addons/{addon_package}/user_files/sounds/{quote(auto_path.name)}"

    return None


def allow_autoplay(web: Any) -> None:
    if web is None:
        return
    try:
        if hasattr(web, "setPlaybackRequiresGesture"):
            web.setPlaybackRequiresGesture(False)
    except Exception:
        pass


_allow_autoplay = allow_autoplay


def _pick_audio_webview(mw: Any, reviewer: Any) -> Any:
    """Prefer TopToolbar webview (stays mounted across deck completion), fallback to bottomWeb."""
    toolbar = getattr(mw, "toolbar", None)
    toolbar_web = getattr(toolbar, "web", None)
    if toolbar_web is not None:
        try:
            if toolbar_web.isVisible():
                return toolbar_web
        except Exception:
            return toolbar_web

    bottom = getattr(reviewer, "bottom", None)
    return getattr(bottom, "web", None)


class ReviewerController:
    """Manages Duolingo button layout adjustments and low-latency audio feedback."""

    def __init__(self, module_name: str, addon_dir: Path) -> None:
        self._module_name = module_name
        self._addon_dir = addon_dir
        self._last_button_count = 4
        self._toolbar_audio_ready = False
        self._pending_answer: tuple[Any, str] | None = None
        self._sparkle_injected = False
        self._pending_sparkle_until = 0.0
        self._sparkle_bundle_cache: str | None = None

    def mark_toolbar_ready(self) -> None:
        self._toolbar_audio_ready = True

    def has_pending_answer(self) -> bool:
        return self._pending_answer is not None

    def has_pending_sparkle(self) -> bool:
        return self._pending_sparkle_until > 0.0 and time.monotonic() <= self._pending_sparkle_until

    def mark_sparkle_injected(self) -> None:
        self._sparkle_injected = True
        self._pending_sparkle_until = 0.0

    def _get_inline_sparkle_js(self) -> str:
        if self._sparkle_bundle_cache is None:
            css_text = (self._addon_dir / "web" / "sparkle.css").read_text(encoding="utf-8")
            js_text = (self._addon_dir / "web" / "sparkle.js").read_text(encoding="utf-8")
            self._sparkle_bundle_cache = (
                "(function(){"
                f"var css={json.dumps(css_text)};"
                "if(!document.getElementById('aas-sparkle-style')){"
                "var st=document.createElement('style');"
                "st.id='aas-sparkle-style';"
                "st.textContent=css;"
                "(document.head||document.documentElement).appendChild(st);"
                "}"
                "if(window.__aasTriggerSparkle){window.__aasTriggerSparkle();return;}"
                f"{js_text}"
                "})();"
            )
        return self._sparkle_bundle_cache

    def on_webview_did_inject_style(self, webview: Any, config: AddonConfig) -> None:
        """Fire deck-complete sparkle once congrats.html (or Overview) finishes loading."""
        from aqt import mw

        if mw is None or webview is None or webview is not getattr(mw, "web", None):
            return
        if not config.enable_deck_complete_sparkle:
            self._pending_sparkle_until = 0.0
            return
        if not self.has_pending_sparkle():
            return

        self._pending_sparkle_until = 0.0
        self._sparkle_injected = True
        try:
            webview.eval(self._get_inline_sparkle_js())
        except Exception:
            pass

    def _addon_package(self) -> str:
        from aqt import mw

        return mw.addonManager.addonFromModule(self._module_name)

    def _adjust_bottom_bar(self, reviewer: Any) -> None:
        bottom = getattr(reviewer, "bottom", None)
        web = getattr(bottom, "web", None)
        if web is None:
            return
        _allow_autoplay(web)
        try:
            from aqt.qt import QTimer

            QTimer.singleShot(0, web.adjustHeightToFit)
        except Exception:
            try:
                web.adjustHeightToFit()
            except Exception:
                pass

    def _warmup_audio(self, mw: Any, reviewer: Any) -> None:
        target = self._select_audio_target(mw, reviewer)
        if target is None:
            return
        _allow_autoplay(target)
        target.eval("if (window.__aasGamification) { window.__aasGamification.warmup(); }")

    def _select_audio_target(self, mw: Any, reviewer: Any) -> Any:
        toolbar_web = _pick_audio_webview(mw, reviewer) if self._toolbar_audio_ready else None
        bottom_web = getattr(getattr(reviewer, "bottom", None), "web", None)
        return toolbar_web if toolbar_web is not None else bottom_web

    def _flush_pending_answer(self, config: AddonConfig) -> None:
        """Fallback: if neither next card nor deck completion consumed the answer, play it now."""
        from aqt import mw

        if self._pending_answer is None:
            return
        reviewer, rating = self._pending_answer
        self._pending_answer = None
        self._sparkle_injected = False
        if mw is not None and config.enable_sounds and config.sound_volume > 0:
            self._play_sound(mw, reviewer, rating, config)

    def on_show_question(self, card: Any, config: AddonConfig) -> None:
        from aqt import mw

        if mw is None or mw.reviewer is None:
            return
        self._pending_sparkle_until = 0.0
        if config.enable_duolingo_buttons:
            self._adjust_bottom_bar(mw.reviewer)

        if self._pending_answer is not None:
            reviewer, rating = self._pending_answer
            self._pending_answer = None
            self._sparkle_injected = False
            if config.enable_sounds and config.sound_volume > 0:
                self._play_sound(mw, reviewer, rating, config)
        elif config.enable_sounds and config.sound_volume > 0:
            self._warmup_audio(mw, mw.reviewer)

    def on_show_answer(self, card: Any, config: AddonConfig) -> None:
        from aqt import mw

        if mw is None or mw.reviewer is None:
            return

        try:
            if mw.col is not None and card is not None:
                self._last_button_count = int(mw.col.sched.answerButtons(card))
        except Exception:
            self._last_button_count = 4

        if config.enable_duolingo_buttons:
            self._adjust_bottom_bar(mw.reviewer)

        if config.enable_sounds and config.sound_volume > 0:
            if config.play_show_answer_sound:
                self._play_sound(mw, mw.reviewer, "show_answer", config)
            else:
                self._warmup_audio(mw, mw.reviewer)

    def on_answer_card(self, reviewer: Any, card: Any, ease: int, config: AddonConfig) -> None:
        rating = map_ease_to_rating(ease, self._last_button_count)
        self._pending_answer = (reviewer, rating)
        self._sparkle_injected = False
        self._pending_sparkle_until = 0.0

        # Defer normal card sound until nextCard() either shows the next question
        # or finishes the deck (state_did_change -> overview), so the deck-complete
        # jingle cleanly replaces the normal card sound on the final card.
        try:
            from aqt.qt import QTimer

            QTimer.singleShot(0, lambda cfg=config: self._flush_pending_answer(cfg))
        except Exception:
            self._flush_pending_answer(config)

    def on_state_did_change(self, new_state: str, old_state: str, config: AddonConfig) -> None:
        from aqt import mw

        if self._pending_answer is None:
            return

        reviewer, rating = self._pending_answer
        self._pending_answer = None
        was_sparkle_injected = self._sparkle_injected
        self._sparkle_injected = False

        if mw is None:
            return

        if old_state == "review" and new_state in ("overview", "deckBrowser"):
            if config.enable_sounds and config.sound_volume > 0:
                sound_key = "deck_complete" if config.enable_deck_complete_jingle else rating
                self._play_sound(mw, reviewer, sound_key, config)
            if config.enable_deck_complete_sparkle and not was_sparkle_injected:
                # Modern Anki renders congrats.html asynchronously via load_ts_page();
                # arm a short window so webview_did_inject_style_into_page triggers
                # the sparkle right after the congrats page finishes loading.
                self._pending_sparkle_until = time.monotonic() + 3.0
                try:
                    from aqt.qt import QTimer

                    QTimer.singleShot(
                        350,
                        lambda cfg=config: self.on_webview_did_inject_style(
                            getattr(mw, "web", None), cfg
                        ),
                    )
                except Exception:
                    pass
        elif config.enable_sounds and config.sound_volume > 0:
            self._play_sound(mw, reviewer, rating, config)

    def _play_sound(self, mw: Any, reviewer: Any, rating: str, config: AddonConfig) -> None:
        target = self._select_audio_target(mw, reviewer)
        if target is None:
            return

        _allow_autoplay(target)
        custom_src = resolve_custom_sound_src(
            rating=rating,
            config=config,
            addon_dir=self._addon_dir,
            addon_package=self._addon_package(),
        )
        payload_rating = json.dumps(rating)
        payload_vol = f"{config.sound_volume:.3f}"
        payload_src = json.dumps(custom_src)

        js = (
            f"if (window.__aasGamification) {{"
            f"  window.__aasGamification.playRating({payload_rating}, {payload_vol}, {payload_src});"
            f"}}"
        )
        target.eval(js)

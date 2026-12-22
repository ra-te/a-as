"""Typed configuration loader with safe defaults and clamping."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

VALID_THEMES = ("duolingo", "github", "flame", "ocean")
VALID_POSITIONS = ("bottom", "top")
SOUND_KEYS = ("again", "hard", "good", "easy", "show_answer", "deck_complete")


@dataclass(frozen=True)
class AddonConfig:
    enable_duolingo_buttons: bool = True
    style_show_answer_button: bool = True
    enable_sounds: bool = True
    sound_volume: float = 0.6
    play_show_answer_sound: bool = False
    enable_deck_complete_jingle: bool = True
    enable_deck_complete_sparkle: bool = True
    custom_sounds: dict[str, str] = field(
        default_factory=lambda: {k: "" for k in SOUND_KEYS}
    )
    show_streak: bool = True
    show_heatmap: bool = True
    streak_min_reviews: int = 1
    heatmap_weeks: int = 52
    heatmap_theme: str = "duolingo"
    deck_browser_position: str = "bottom"


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    return default


def _as_float(value: Any, default: float, low: float, high: float) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return max(low, min(high, float(value)))
    return default


def _as_int(value: Any, default: int, low: int, high: int) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return max(low, min(high, value))
    return default


def parse_config(raw: Mapping[str, Any] | None) -> AddonConfig:
    """Parse raw JSON config dict into a validated AddonConfig."""
    data = raw if isinstance(raw, Mapping) else {}

    raw_sounds = data.get("custom_sounds")
    custom_sounds: dict[str, str] = {}
    for key in SOUND_KEYS:
        val = raw_sounds.get(key, "") if isinstance(raw_sounds, Mapping) else ""
        custom_sounds[key] = val.strip() if isinstance(val, str) else ""

    theme = data.get("heatmap_theme", "duolingo")
    if not isinstance(theme, str) or theme.lower() not in VALID_THEMES:
        theme = "duolingo"
    else:
        theme = theme.lower()

    position = data.get("deck_browser_position", "bottom")
    if not isinstance(position, str) or position.lower() not in VALID_POSITIONS:
        position = "bottom"
    else:
        position = position.lower()

    return AddonConfig(
        enable_duolingo_buttons=_as_bool(data.get("enable_duolingo_buttons"), True),
        style_show_answer_button=_as_bool(data.get("style_show_answer_button"), True),
        enable_sounds=_as_bool(data.get("enable_sounds"), True),
        sound_volume=_as_float(data.get("sound_volume"), 0.6, 0.0, 1.0),
        play_show_answer_sound=_as_bool(data.get("play_show_answer_sound"), False),
        enable_deck_complete_jingle=_as_bool(data.get("enable_deck_complete_jingle"), True),
        enable_deck_complete_sparkle=_as_bool(data.get("enable_deck_complete_sparkle"), True),
        custom_sounds=custom_sounds,
        show_streak=_as_bool(data.get("show_streak"), True),
        show_heatmap=_as_bool(data.get("show_heatmap"), True),
        streak_min_reviews=_as_int(data.get("streak_min_reviews"), 1, 1, 10000),
        heatmap_weeks=_as_int(data.get("heatmap_weeks"), 52, 8, 53),
        heatmap_theme=theme,
        deck_browser_position=position,
    )


def load_config(module_name: str) -> AddonConfig:
    """Read and parse the active add-on config via Anki's addonManager."""
    from aqt import mw

    if mw is None or mw.addonManager is None:
        return AddonConfig()
    raw = mw.addonManager.getConfig(module_name)
    return parse_config(raw)

"""Typed configuration loader and hex color validation for Progress Bar."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

DEFAULT_COLORS: tuple[str, ...] = ("#ff4b4b", "#ffd43b", "#58cc02")
VALID_GRADIENT_MODES = ("reveal", "stretch", "solid")
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


@dataclass(frozen=True)
class ProgressBarConfig:
    colors: tuple[str, ...] = DEFAULT_COLORS
    gradient_mode: str = "reveal"
    height: int = 16
    show_text: bool = True
    text_format: str = "{done} / {total} ({percent}%)"
    background_color: str = ""
    text_color: str = ""
    only_during_review: bool = False
    animate: bool = True


def normalize_hex_color(raw: Any) -> str | None:
    """Validate and normalize '#RGB' or '#RRGGBB' into lowercase '#rrggbb'."""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not _HEX_RE.match(s):
        return None
    if len(s) == 4:
        return f"#{s[1] * 2}{s[2] * 2}{s[3] * 2}".lower()
    return s.lower()


def _as_bool(value: Any, default: bool) -> bool:
    return value if isinstance(value, bool) else default


def _as_int(value: Any, default: int, low: int, high: int) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return max(low, min(high, value))
    return default


def parse_config(raw: Mapping[str, Any] | None) -> ProgressBarConfig:
    """Parse raw config JSON dict into a validated ProgressBarConfig."""
    data = raw if isinstance(raw, Mapping) else {}

    raw_colors = data.get("colors")
    parsed_colors: list[str] = []
    if isinstance(raw_colors, list):
        for item in raw_colors:
            norm = normalize_hex_color(item)
            if norm is not None:
                parsed_colors.append(norm)
    colors = tuple(parsed_colors) if parsed_colors else DEFAULT_COLORS

    mode = data.get("gradient_mode", "reveal")
    if not isinstance(mode, str) or mode.strip().lower() not in VALID_GRADIENT_MODES:
        mode = "reveal"
    else:
        mode = mode.strip().lower()

    text_format = data.get("text_format", "{done} / {total} ({percent}%)")
    if not isinstance(text_format, str) or not text_format.strip():
        text_format = "{done} / {total} ({percent}%)"

    bg_color = normalize_hex_color(data.get("background_color")) or ""
    fg_color = normalize_hex_color(data.get("text_color")) or ""

    return ProgressBarConfig(
        colors=colors,
        gradient_mode=mode,
        height=_as_int(data.get("height"), 16, 4, 36),
        show_text=_as_bool(data.get("show_text"), True),
        text_format=text_format,
        background_color=bg_color,
        text_color=fg_color,
        only_during_review=_as_bool(data.get("only_during_review"), False),
        animate=_as_bool(data.get("animate"), True),
    )


def load_config(module_name: str) -> ProgressBarConfig:
    """Read and parse active add-on config via Anki's addonManager."""
    from aqt import mw

    if mw is None or mw.addonManager is None:
        return ProgressBarConfig()
    return parse_config(mw.addonManager.getConfig(module_name))

"""Render the Streak header and Activity Heatmap widget for Anki's Deck Browser."""

from __future__ import annotations

import html
from datetime import date

from .config import AddonConfig
from .stats import HeatmapData, StreakStats

CELL_SIZE = 11
CELL_GAP = 3
CELL_PITCH = CELL_SIZE + CELL_GAP
LEFT_MARGIN = 28
TOP_MARGIN = 16


def _format_human_date(d: date) -> str:
    """Format date cleanly across all platforms (avoids non-portable %-d)."""
    return f"{d.strftime('%a, %b')} {d.day}, {d.year}"


def _format_review_label(count: int) -> str:
    if count == 0:
        return "No reviews"
    if count == 1:
        return "1 review"
    return f"{count:,} reviews"


def _render_flame_svg(state: str) -> str:
    """Render a crisp Duolingo-inspired flame icon ('lit', 'pending', or 'cold')."""
    if state == "lit":
        outer = "#FF9600"
        inner = "#FFC800"
        extra_cls = "aas-flame-lit"
    elif state == "pending":
        outer = "#F59E0B"
        inner = "#FDE68A"
        extra_cls = "aas-flame-pending"
    else:
        outer = "#9CA3AF"
        inner = "#D1D5DB"
        extra_cls = "aas-flame-cold"

    return (
        f'<svg class="aas-flame-icon {extra_cls}" width="26" height="26" '
        'viewBox="0 0 24 24" fill="none" aria-hidden="true">'
        f'<path d="M12.6 2.2c.3 2.5-1.1 4.4-2.5 5.9C8.6 9.7 7.5 11.1 7.5 13.3 '
        f'c0 1.4.6 2.6 1.6 3.5-.4-.8-.5-1.7-.2-2.6.4-1.3 1.4-2.1 2.2-3.2 '
        f'.4 1.3 1.3 2.2 2 3.1.8 1 1.2 2 1 3.1 1.6-.9 2.6-2.6 2.6-4.7 '
        f'0-2.6-1.5-4.7-2.6-6.2-.7-.9-1.2-2-1.5-4.1z" fill="{outer}"/>'
        f'<path d="M12 21.5c-4.2 0-7.5-3.2-7.5-7.4 0-3.1 1.8-5.3 3.7-7.4 '
        f'1.4-1.5 2.7-3 2.9-5.2 0-.4.5-.6.8-.3 2.1 1.9 3.6 4.2 4.3 6.6 '
        f'.5-.6.9-1.3 1.1-2.1.1-.4.6-.5.9-.2 1.1 1.5 1.8 3.6 1.8 6.1 '
        f'0 5.5-3.4 9.9-8 9.9z" fill="{outer}" opacity="0.22"/>'
        f'<path d="M12 20.5c-3.5 0-6.2-2.6-6.2-6.1 0-2.4 1.3-4.2 2.8-5.9 '
        f'1.1-1.3 2.2-2.6 2.5-4.4 1.5 1.6 2.7 3.5 3.1 5.6.5-.5.9-1.1 1.2-1.8 '
        f'.7 1.3 1.3 2.9 1.3 4.8 0 4.4-2.5 7.8-4.7 7.8z" fill="{outer}"/>'
        f'<path d="M12 20.2c-1.7 0-3.1-1.3-3.1-3.1 0-1.4.8-2.4 1.6-3.4 '
        f'.5-.6 1-1.2 1.2-2 .7.9 1.4 1.8 1.6 2.9.3-.3.5-.6.6-1 '
        f'.4.7.7 1.5.7 2.5 0 2.3-1.1 4.1-2.6 4.1z" fill="{inner}"/>'
        "</svg>"
    )


def _render_streak_section(streak: StreakStats, min_reviews: int) -> str:
    if streak.studied_today:
        flame_state = "lit"
    elif streak.current_streak > 0:
        flame_state = "pending"
    else:
        flame_state = "cold"

    if streak.current_streak == 0:
        headline = "0 day streak"
    elif streak.current_streak == 1:
        headline = "1 day streak"
    else:
        headline = f"{streak.current_streak:,} day streak"

    status_badge = ""
    if streak.studied_today:
        status_badge = '<span class="aas-badge aas-badge-done">Done today</span>'
    elif streak.current_streak > 0:
        remaining = max(1, min_reviews - streak.today_reviews)
        unit = "review" if remaining == 1 else "reviews"
        status_badge = (
            f'<span class="aas-badge aas-badge-pending">'
            f"{remaining} {unit} to extend</span>"
        )
    else:
        status_badge = '<span class="aas-badge aas-badge-idle">Start today</span>'

    best_label = f"{streak.longest_streak:,}d"
    today_label = f"{streak.today_reviews:,}"

    return (
        '<div class="aas-header">'
        '  <div class="aas-streak-group">'
        f"    {_render_flame_svg(flame_state)}"
        '    <div class="aas-streak-text">'
        f'      <span class="aas-streak-count">{html.escape(headline)}</span>'
        f"      {status_badge}"
        "    </div>"
        "  </div>"
        '  <div class="aas-metrics">'
        f'    <span class="aas-chip" title="Reviews completed today">'
        f'      <span class="aas-chip-label">Today</span>'
        f'      <strong class="aas-chip-val">{html.escape(today_label)}</strong>'
        "    </span>"
        f'    <span class="aas-chip" title="Longest consecutive study streak">'
        f'      <span class="aas-chip-label">Best</span>'
        f'      <strong class="aas-chip-val">{html.escape(best_label)}</strong>'
        "    </span>"
        "  </div>"
        "</div>"
    )


def _render_heatmap_section(heatmap: HeatmapData) -> str:
    num_weeks = len(heatmap.weeks)
    svg_width = LEFT_MARGIN + num_weeks * CELL_PITCH - CELL_GAP + 4
    svg_height = TOP_MARGIN + 7 * CELL_PITCH - CELL_GAP + 4

    parts: list[str] = [
        '<div class="aas-heatmap-scroll">',
        (
            f'<svg class="aas-heatmap-svg" width="{svg_width}" height="{svg_height}" '
            f'viewBox="0 0 {svg_width} {svg_height}" role="img" '
            f'aria-label="Anki review activity heatmap">'
        ),
    ]

    # Month labels across the top.
    for ml in heatmap.month_labels:
        x = LEFT_MARGIN + ml.week_index * CELL_PITCH
        parts.append(
            f'<text class="aas-axis-label" x="{x}" y="11">{html.escape(ml.label)}</text>'
        )

    # Day-of-week labels (Mon, Wed, Fri) on the left.
    for row_idx, day_name in ((0, "Mon"), (2, "Wed"), (4, "Fri")):
        y = TOP_MARGIN + row_idx * CELL_PITCH + CELL_SIZE - 2
        parts.append(
            f'<text class="aas-axis-label" x="0" y="{y}">{day_name}</text>'
        )

    # Heatmap cells.
    for col_idx, week in enumerate(heatmap.weeks):
        x = LEFT_MARGIN + col_idx * CELL_PITCH
        for row_idx, cell in enumerate(week):
            if cell.is_future:
                continue
            y = TOP_MARGIN + row_idx * CELL_PITCH
            classes = f"aas-cell aas-lvl-{cell.level}"
            if cell.is_today:
                classes += " aas-today"
            human_date = _format_human_date(cell.day)
            review_text = _format_review_label(cell.count)
            tooltip_text = f"{review_text} on {human_date}"
            parts.append(
                f'<rect class="{classes}" x="{x}" y="{y}" '
                f'width="{CELL_SIZE}" height="{CELL_SIZE}" rx="2.5" ry="2.5" '
                f'data-date="{cell.day.isoformat()}" '
                f'data-tip="{html.escape(tooltip_text, quote=True)}">'
                f"<title>{html.escape(tooltip_text)}</title></rect>"
            )

    parts.append("</svg>")
    parts.append("</div>")

    # Footer with summary and color legend.
    rev_word = "review" if heatmap.total_reviews == 1 else "reviews"
    day_word = "day" if heatmap.active_days == 1 else "days"
    summary = (
        f"{heatmap.total_reviews:,} {rev_word} · "
        f"{heatmap.active_days:,} active {day_word} "
        f"(last {num_weeks}w)"
    )

    legend_squares = "".join(
        f'<span class="aas-legend-box aas-lvl-{lvl}"></span>' for lvl in range(5)
    )

    parts.append(
        '<div class="aas-footer">'
        f'  <span class="aas-summary">{html.escape(summary)}</span>'
        '  <span class="aas-legend" aria-hidden="true">'
        "    <span>Less</span>"
        f"    {legend_squares}"
        "    <span>More</span>"
        "  </span>"
        "</div>"
    )
    parts.append('<div class="aas-tooltip" id="aas-heatmap-tooltip" role="tooltip"></div>')
    parts.append(
        "<script>"
        "(function(){"
        "var root=document.getElementById('aas-gamification-widget');"
        "var tip=document.getElementById('aas-heatmap-tooltip');"
        "if(!root||!tip)return;"
        "root.addEventListener('mouseover',function(e){"
        "var r=e.target&&e.target.closest?e.target.closest('.aas-cell'):null;"
        "if(!r)return;"
        "tip.textContent=r.getAttribute('data-tip')||'';"
        "tip.classList.add('aas-tip-visible');"
        "var rr=r.getBoundingClientRect();"
        "var wr=root.getBoundingClientRect();"
        "var left=rr.left-wr.left+rr.width/2;"
        "var top=rr.top-wr.top-8;"
        "tip.style.left=Math.max(70,Math.min(wr.width-70,left))+'px';"
        "tip.style.top=top+'px';"
        "});"
        "root.addEventListener('mouseout',function(e){"
        "if(e.target&&e.target.classList&&e.target.classList.contains('aas-cell')){"
        "tip.classList.remove('aas-tip-visible');"
        "}"
        "});"
        "})();"
        "</script>"
    )

    return "".join(parts)


def render_deck_browser_widget(
    streak: StreakStats,
    heatmap: HeatmapData,
    config: AddonConfig,
) -> str:
    """Build the full HTML snippet injected into Anki's Deck Browser."""
    if not config.show_streak and not config.show_heatmap:
        return ""

    theme_class = f"aas-theme-{html.escape(config.heatmap_theme)}"
    sections: list[str] = []
    if config.show_streak:
        sections.append(_render_streak_section(streak, config.streak_min_reviews))
    if config.show_heatmap:
        sections.append(_render_heatmap_section(heatmap))

    return (
        f'<section id="aas-gamification-widget" class="aas-widget {theme_class}">'
        f"{''.join(sections)}"
        "</section>"
    )

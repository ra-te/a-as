"""Pure-Python daily overall progress calculation and color gradient math."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence


@dataclass(frozen=True)
class DailyProgress:
    done: int
    new_remaining: int
    learn_remaining: int
    review_remaining: int

    @property
    def remaining(self) -> int:
        return self.new_remaining + self.learn_remaining + self.review_remaining

    @property
    def total(self) -> int:
        return self.done + self.remaining

    @property
    def ratio(self) -> float:
        if self.total <= 0:
            return 1.0
        return max(0.0, min(1.0, self.done / self.total))

    @property
    def percent(self) -> int:
        return int(round(self.ratio * 100))

    def format_label(self, template: str) -> str:
        values = {
            "done": self.done,
            "remaining": self.remaining,
            "total": self.total,
            "percent": self.percent,
            "new": self.new_remaining,
            "learn": self.learn_remaining,
            "review": self.review_remaining,
        }
        try:
            return template.format(**values)
        except (KeyError, ValueError, IndexError):
            return f"{self.done} / {self.total} ({self.percent}%)"

    def format_tooltip(self) -> str:
        if self.total <= 0:
            return "All caught up! No new or due cards remaining today."
        return (
            f"Overall daily progress: {self.done:,} / {self.total:,} ({self.percent}%)\n"
            f"Remaining today: {self.new_remaining:,} new · "
            f"{self.learn_remaining:,} learning · "
            f"{self.review_remaining:,} review"
        )


def build_gradient_stops(colors: Sequence[str]) -> tuple[tuple[float, str], ...]:
    """Distribute color strings evenly across gradient stops in [0.0, 1.0]."""
    if not colors:
        return ((0.0, "#ff4b4b"), (0.5, "#ffd43b"), (1.0, "#58cc02"))
    if len(colors) == 1:
        return ((0.0, colors[0]), (1.0, colors[0]))
    last = len(colors) - 1
    return tuple((idx / last, color) for idx, color in enumerate(colors))


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    h = color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def interpolate_gradient_color(colors: Sequence[str], ratio: float) -> str:
    """Interpolate a single '#rrggbb' color along evenly spaced gradient stops."""
    stops = build_gradient_stops(colors)
    t = max(0.0, min(1.0, float(ratio)))

    for idx in range(len(stops) - 1):
        pos_a, col_a = stops[idx]
        pos_b, col_b = stops[idx + 1]
        if t <= pos_b or idx == len(stops) - 2:
            span = pos_b - pos_a
            local = 0.0 if span <= 0 else (t - pos_a) / span
            local = max(0.0, min(1.0, local))
            r1, g1, b1 = _hex_to_rgb(col_a)
            r2, g2, b2 = _hex_to_rgb(col_b)
            r = round(r1 + (r2 - r1) * local)
            g = round(g1 + (g2 - g1) * local)
            b = round(b1 + (b2 - b1) * local)
            return f"#{r:02x}{g:02x}{b:02x}"

    return stops[-1][1]


def fetch_overall_daily_progress(col: Any) -> DailyProgress:
    """Compute overall daily completion across all decks (new + learning + due today).

    - Remaining counts come directly from Anki's v3 scheduler `deck_due_tree()`,
      so per-deck and parent daily new/review limits are respected automatically.
    - Completed count is the number of distinct cards reviewed today (`ease > 0`)
      that are no longer due today (graduated to a future day, suspended, buried,
      or deleted), so repeated "Again" presses or unfinished learning steps never
      falsely inflate progress.
    """
    if col is None or getattr(col, "sched", None) is None or getattr(col, "db", None) is None:
        return DailyProgress(0, 0, 0, 0)

    try:
        tree = col.sched.deck_due_tree()
        new_rem = max(0, int(getattr(tree, "new_count", 0)))
        learn_rem = max(0, int(getattr(tree, "learn_count", 0)))
        review_rem = max(0, int(getattr(tree, "review_count", 0)))

        day_cutoff = int(col.sched.day_cutoff)
        sched_today = int(col.sched.today)
        day_start_ms = (day_cutoff - 86400) * 1000

        done_raw = col.db.scalar(
            """
            SELECT COUNT(DISTINCT r.cid)
            FROM revlog r
            LEFT JOIN cards c ON c.id = r.cid
            WHERE r.id >= ? AND r.ease > 0
              AND (
                c.id IS NULL
                OR c.queue < 0
                OR (c.queue IN (2, 3) AND c.due > ?)
              )
            """,
            day_start_ms,
            sched_today,
        )
        done = max(0, int(done_raw or 0))
    except Exception:
        return DailyProgress(0, 0, 0, 0)

    return DailyProgress(
        done=done,
        new_remaining=new_rem,
        learn_remaining=learn_rem,
        review_remaining=review_rem,
    )

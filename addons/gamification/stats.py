"""Pure-Python review statistics, streak calculation, and heatmap binning."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Mapping, Sequence

MONTH_ABBR = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


@dataclass(frozen=True)
class StreakStats:
    current_streak: int
    longest_streak: int
    studied_today: bool
    today_reviews: int
    total_days_studied: int


@dataclass(frozen=True)
class HeatmapDay:
    day: date
    count: int
    level: int  # 0..4
    is_today: bool
    is_future: bool


@dataclass(frozen=True)
class MonthLabel:
    week_index: int
    label: str


@dataclass(frozen=True)
class HeatmapData:
    weeks: tuple[tuple[HeatmapDay, ...], ...]  # columns (Monday..Sunday)
    month_labels: tuple[MonthLabel, ...]
    total_reviews: int
    active_days: int
    max_count: int
    start_date: date
    end_date: date


def get_rollover_hour(col: Any) -> int:
    """Read Anki's 'Next day starts at' rollover hour cleanly across Anki 23.10+."""
    if col is None:
        return 4

    try:
        prefs = col.get_preferences()
        rollover = prefs.scheduling.rollover
        if isinstance(rollover, int) and 0 <= rollover <= 23:
            return rollover
    except Exception:
        pass

    try:
        rollover = col.get_config("rollover", 4)
        if isinstance(rollover, int) and 0 <= rollover <= 23:
            return rollover
    except Exception:
        pass

    try:
        cutoff = col.sched.day_cutoff
        if isinstance(cutoff, (int, float)):
            return datetime.fromtimestamp(cutoff).hour
    except Exception:
        pass

    return 4


def get_anki_today(rollover_hour: int = 4, now: datetime | None = None) -> date:
    """Return the current Anki study date adjusted for the day rollover hour."""
    current = now if now is not None else datetime.now()
    return (current - timedelta(hours=rollover_hour)).date()


def fetch_daily_review_counts(col: Any, rollover_hour: int = 4) -> dict[date, int]:
    """Aggregate real review counts per local Anki study day directly in SQLite."""
    if col is None or getattr(col, "db", None) is None:
        return {}

    offset_seconds = int(rollover_hour) * 3600
    rows = col.db.all(
        """
        SELECT date((id / 1000) - ?, 'unixepoch', 'localtime') AS review_day,
               COUNT(*) AS review_count
        FROM revlog
        WHERE ease > 0
        GROUP BY review_day
        """,
        offset_seconds,
    )

    counts: dict[date, int] = {}
    for day_str, count in rows:
        if not day_str:
            continue
        try:
            counts[date.fromisoformat(day_str)] = int(count)
        except ValueError:
            continue
    return counts


def compute_streak_stats(
    daily_counts: Mapping[date, int],
    today: date,
    min_reviews: int = 1,
) -> StreakStats:
    """Compute current streak, longest streak, and today's review progress."""
    threshold = max(1, int(min_reviews))
    today_reviews = max(0, int(daily_counts.get(today, 0)))
    studied_today = today_reviews >= threshold

    qualifying_days = {
        day
        for day, count in daily_counts.items()
        if count >= threshold and day <= today
    }

    if not qualifying_days:
        return StreakStats(
            current_streak=0,
            longest_streak=0,
            studied_today=False,
            today_reviews=today_reviews,
            total_days_studied=0,
        )

    # Current streak: if today already meets the goal, count back from today.
    # Otherwise, preserve an active streak ending yesterday until rollover.
    cursor = today if studied_today else today - timedelta(days=1)
    current_streak = 0
    while cursor in qualifying_days:
        current_streak += 1
        cursor -= timedelta(days=1)

    # Longest streak across full review history.
    longest_streak = 0
    run = 0
    prev_day: date | None = None
    for day in sorted(qualifying_days):
        if prev_day is not None and (day - prev_day).days == 1:
            run += 1
        else:
            run = 1
        if run > longest_streak:
            longest_streak = run
        prev_day = day

    return StreakStats(
        current_streak=current_streak,
        longest_streak=longest_streak,
        studied_today=studied_today,
        today_reviews=today_reviews,
        total_days_studied=len(qualifying_days),
    )


def compute_level_thresholds(non_zero_counts: Sequence[int]) -> tuple[int, int, int]:
    """Compute adaptive intensity cutoffs (levels 1..4) from non-zero daily counts."""
    if not non_zero_counts:
        return (1, 10, 25)

    ordered = sorted(non_zero_counts)
    max_val = ordered[-1]
    if max_val <= 3:
        return (1, 2, 3)

    def percentile(p: float) -> int:
        idx = int(round((len(ordered) - 1) * p))
        return ordered[max(0, min(len(ordered) - 1, idx))]

    t1 = max(1, percentile(0.25))
    t2 = max(t1 + 1, percentile(0.50))
    t3 = max(t2 + 1, percentile(0.75))
    return (t1, t2, t3)


def count_to_level(count: int, thresholds: tuple[int, int, int]) -> int:
    """Map a daily review count to a heatmap intensity level 0..4."""
    if count <= 0:
        return 0
    t1, t2, t3 = thresholds
    if count <= t1:
        return 1
    if count <= t2:
        return 2
    if count <= t3:
        return 3
    return 4


def build_heatmap_data(
    daily_counts: Mapping[date, int],
    today: date,
    weeks: int = 52,
) -> HeatmapData:
    """Build a Monday-to-Sunday column-major heatmap grid ending on today's week."""
    num_weeks = max(8, min(53, int(weeks)))
    # Align columns to Monday (weekday() == 0) through Sunday (weekday() == 6).
    current_week_monday = today - timedelta(days=today.weekday())
    start_date = current_week_monday - timedelta(weeks=num_weeks - 1)
    end_date = today

    window_counts: list[int] = []
    total_reviews = 0
    active_days = 0
    max_count = 0

    day_cursor = start_date
    while day_cursor <= end_date:
        cnt = max(0, int(daily_counts.get(day_cursor, 0)))
        if cnt > 0:
            window_counts.append(cnt)
            total_reviews += cnt
            active_days += 1
            if cnt > max_count:
                max_count = cnt
        day_cursor += timedelta(days=1)

    thresholds = compute_level_thresholds(window_counts)

    columns: list[tuple[HeatmapDay, ...]] = []
    month_labels: list[MonthLabel] = []
    last_label_month: tuple[int, int] | None = None
    last_label_col = -99

    for col_idx in range(num_weeks):
        col_monday = start_date + timedelta(weeks=col_idx)
        cells: list[HeatmapDay] = []
        month_start_in_col: date | None = None

        for row_idx in range(7):
            d = col_monday + timedelta(days=row_idx)
            is_future = d > today
            cnt = 0 if is_future else max(0, int(daily_counts.get(d, 0)))
            lvl = 0 if is_future else count_to_level(cnt, thresholds)
            cells.append(
                HeatmapDay(
                    day=d,
                    count=cnt,
                    level=lvl,
                    is_today=(d == today),
                    is_future=is_future,
                )
            )
            if d.day == 1 and not is_future:
                month_start_in_col = d

        columns.append(tuple(cells))

        # Place month label at col 0 or wherever the 1st of a month falls,
        # ensuring at least 3 columns of spacing so labels never overlap.
        label_date = col_monday if col_idx == 0 else month_start_in_col
        if label_date is not None:
            ym = (label_date.year, label_date.month)
            if ym != last_label_month and (col_idx - last_label_col) >= 3:
                month_labels.append(
                    MonthLabel(week_index=col_idx, label=MONTH_ABBR[label_date.month])
                )
                last_label_month = ym
                last_label_col = col_idx

    return HeatmapData(
        weeks=tuple(columns),
        month_labels=tuple(month_labels),
        total_reviews=total_reviews,
        active_days=active_days,
        max_count=max_count,
        start_date=start_date,
        end_date=end_date,
    )

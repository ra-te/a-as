"""Pure-Python field batch editing logic and live preview computation."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping, Sequence


class EditMode(str, Enum):
    REPLACE = "replace"
    PREPEND = "prepend"
    APPEND = "append"
    CLEAR = "clear"
    FIND_REPLACE = "find_replace"


MODE_LABELS: dict[EditMode, str] = {
    EditMode.REPLACE: "Replace entire field",
    EditMode.PREPEND: "Prepend to field",
    EditMode.APPEND: "Append to field",
    EditMode.CLEAR: "Clear field",
    EditMode.FIND_REPLACE: "Find & Replace",
}


@dataclass(frozen=True)
class BatchEditSpec:
    field_name: str
    mode: EditMode
    value: str = ""
    find_text: str = ""
    use_regex: bool = False
    case_sensitive: bool = False
    raw_html: bool = False


@dataclass(frozen=True)
class FieldSummary:
    name: str
    count: int
    total_notes: int

    def display_label(self) -> str:
        if self.count == self.total_notes:
            return self.name
        return f"{self.name} ({self.count} / {self.total_notes} notes)"


@dataclass(frozen=True)
class PreviewSummary:
    total_notes: int
    matching_field_notes: int
    will_change_notes: int
    skipped_missing_field: int
    unchanged_notes: int
    sample_before: str | None = None
    sample_after: str | None = None
    error: str | None = None


def parse_default_mode(raw: Any) -> EditMode:
    if isinstance(raw, str):
        try:
            return EditMode(raw.strip().lower())
        except ValueError:
            pass
    return EditMode.REPLACE


def plain_text_to_anki_html(text: str) -> str:
    """Convert plain text into safe Anki field HTML while keeping quotes readable."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    escaped = html.escape(normalized, quote=False)
    return escaped.replace("\n", "<br>")


def _prepare_value(value: str, raw_html: bool) -> str:
    return value if raw_html else plain_text_to_anki_html(value)


def validate_spec(spec: BatchEditSpec) -> str | None:
    """Return a human-readable validation error message, or None if valid."""
    if not spec.field_name:
        return "Select a field to edit."
    if spec.mode == EditMode.FIND_REPLACE:
        if not spec.find_text:
            return "Enter text to find."
        if spec.use_regex:
            flags = 0 if spec.case_sensitive else re.IGNORECASE
            try:
                re.compile(spec.find_text, flags)
            except re.error as exc:
                return f"Invalid regular expression: {exc}"
    return None


def apply_edit_to_value(current: str, spec: BatchEditSpec) -> str:
    """Compute the new field value according to the given BatchEditSpec."""
    if spec.mode == EditMode.REPLACE:
        return _prepare_value(spec.value, spec.raw_html)

    if spec.mode == EditMode.PREPEND:
        return _prepare_value(spec.value, spec.raw_html) + current

    if spec.mode == EditMode.APPEND:
        return current + _prepare_value(spec.value, spec.raw_html)

    if spec.mode == EditMode.CLEAR:
        return ""

    if spec.mode == EditMode.FIND_REPLACE:
        if not spec.find_text:
            return current

        flags = 0 if spec.case_sensitive else re.IGNORECASE
        if spec.use_regex:
            # Regex mode supports backreferences like \1 directly against raw field contents.
            pattern = re.compile(spec.find_text, flags)
            return pattern.sub(spec.value, current)

        replacement = _prepare_value(spec.value, spec.raw_html)
        if spec.case_sensitive:
            return current.replace(spec.find_text, replacement)

        pattern = re.compile(re.escape(spec.find_text), re.IGNORECASE)
        return pattern.sub(lambda _match: replacement, current)

    raise ValueError(f"Unsupported edit mode: {spec.mode}")


def collect_field_summaries(
    notes_fields: Sequence[Mapping[str, str]],
) -> list[FieldSummary]:
    """Return ordered unique field names and how many selected notes contain each."""
    total = len(notes_fields)
    counts: dict[str, int] = {}
    for fields in notes_fields:
        for field_name in fields.keys():
            counts[field_name] = counts.get(field_name, 0) + 1
    return [
        FieldSummary(name=name, count=cnt, total_notes=total)
        for name, cnt in counts.items()
    ]


def format_snippet(text: str, max_len: int = 56) -> str:
    """Render a compact single-line preview snippet of a field value."""
    compact = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", " ↵ ")
    if len(compact) > max_len:
        return compact[: max_len - 1] + "…"
    return compact


def compute_preview(
    notes_fields: Sequence[Mapping[str, str]],
    spec: BatchEditSpec,
) -> PreviewSummary:
    """Evaluate a batch edit spec across selected notes without mutating them."""
    total = len(notes_fields)
    error = validate_spec(spec)
    if error is not None:
        return PreviewSummary(
            total_notes=total,
            matching_field_notes=0,
            will_change_notes=0,
            skipped_missing_field=0,
            unchanged_notes=0,
            error=error,
        )

    matching = 0
    changed = 0
    sample_before: str | None = None
    sample_after: str | None = None

    for fields in notes_fields:
        if spec.field_name not in fields:
            continue
        matching += 1
        old_val = fields[spec.field_name]
        try:
            new_val = apply_edit_to_value(old_val, spec)
        except re.error as exc:
            return PreviewSummary(
                total_notes=total,
                matching_field_notes=matching,
                will_change_notes=0,
                skipped_missing_field=total - matching,
                unchanged_notes=0,
                error=f"Replacement error: {exc}",
            )
        if new_val != old_val:
            changed += 1
            if sample_before is None:
                sample_before = old_val
                sample_after = new_val

    return PreviewSummary(
        total_notes=total,
        matching_field_notes=matching,
        will_change_notes=changed,
        skipped_missing_field=total - matching,
        unchanged_notes=matching - changed,
        sample_before=sample_before,
        sample_after=sample_after,
        error=None,
    )

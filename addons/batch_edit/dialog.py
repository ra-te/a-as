"""Qt6 Batch Edit dialog and modern Anki CollectionOp execution with single-step Undo."""

from __future__ import annotations

from typing import Sequence

from anki.collection import Collection, OpChanges
from anki.notes import NoteId
from aqt import mw
from aqt.browser import Browser
from aqt.operations import CollectionOp
from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QKeySequence,
    QShortcut,
    Qt,
    QVBoxLayout,
)
from aqt.utils import tooltip

from .logic import (
    MODE_LABELS,
    BatchEditSpec,
    EditMode,
    apply_edit_to_value,
    collect_field_summaries,
    compute_preview,
    format_snippet,
    parse_default_mode,
)


class BatchEditDialog(QDialog):
    """Clean native Qt6 dialog for batch-editing a field across selected Anki notes."""

    def __init__(
        self,
        browser: Browser,
        note_ids: Sequence[NoteId],
        selected_card_count: int,
        notes_fields: Sequence[dict[str, str]],
        default_mode: EditMode = EditMode.REPLACE,
        preserve_html_by_default: bool = False,
    ) -> None:
        super().__init__(browser)
        self._browser = browser
        self._note_ids = list(note_ids)
        self._notes_fields = list(notes_fields)
        self._field_summaries = collect_field_summaries(self._notes_fields)

        self.setWindowTitle("Batch Edit Fields")
        self.setMinimumWidth(460)

        root = QVBoxLayout(self)
        root.setSpacing(12)

        # Selection header
        note_count = len(self._note_ids)
        note_word = "note" if note_count == 1 else "notes"
        if selected_card_count and selected_card_count != note_count:
            card_word = "card" if selected_card_count == 1 else "cards"
            header_text = f"Selected: <b>{note_count:,} {note_word}</b> ({selected_card_count:,} {card_word})"
        else:
            header_text = f"Selected: <b>{note_count:,} {note_word}</b>"

        header = QLabel(header_text, self)
        root.addWidget(header)

        # Form inputs
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setSpacing(8)

        self._field_combo = QComboBox(self)
        for summary in self._field_summaries:
            self._field_combo.addItem(summary.display_label(), summary.name)
        form.addRow("Field:", self._field_combo)

        self._mode_combo = QComboBox(self)
        for mode in EditMode:
            self._mode_combo.addItem(MODE_LABELS[mode], mode)
        default_idx = self._mode_combo.findData(default_mode)
        if default_idx >= 0:
            self._mode_combo.setCurrentIndex(default_idx)
        form.addRow("Action:", self._mode_combo)

        self._find_label = QLabel("Find:", self)
        self._find_input = QLineEdit(self)
        self._find_input.setPlaceholderText("Text or regular expression to match…")
        form.addRow(self._find_label, self._find_input)

        self._value_label = QLabel("New value:", self)
        self._value_input = QPlainTextEdit(self)
        self._value_input.setTabChangesFocus(True)
        self._value_input.setFixedHeight(78)
        self._value_input.setPlaceholderText("e.g. 3-A")
        form.addRow(self._value_label, self._value_input)

        root.addLayout(form)

        # Options checkboxes
        opts_row = QHBoxLayout()
        opts_row.setSpacing(14)

        self._case_cb = QCheckBox("Case sensitive", self)
        self._regex_cb = QCheckBox("Regular expression", self)
        self._html_cb = QCheckBox("Treat input as raw HTML", self)
        self._html_cb.setChecked(preserve_html_by_default)

        opts_row.addWidget(self._case_cb)
        opts_row.addWidget(self._regex_cb)
        opts_row.addWidget(self._html_cb)
        opts_row.addStretch(1)
        root.addLayout(opts_row)

        # Live preview summary card
        preview_frame = QFrame(self)
        preview_frame.setFrameShape(QFrame.Shape.StyledPanel)
        preview_layout = QVBoxLayout(preview_frame)
        preview_layout.setContentsMargins(10, 8, 10, 8)
        preview_layout.setSpacing(4)

        self._summary_label = QLabel(self)
        self._summary_label.setWordWrap(True)
        preview_layout.addWidget(self._summary_label)

        self._sample_label = QLabel(self)
        self._sample_label.setWordWrap(True)
        self._sample_label.setTextFormat(Qt.TextFormat.PlainText)
        self._sample_label.setStyleSheet("color: gray;")
        preview_layout.addWidget(self._sample_label)

        root.addWidget(preview_frame)

        # Action buttons
        buttons = QDialogButtonBox(self)
        self._apply_btn = QPushButton("Apply", self)
        self._apply_btn.setDefault(True)
        buttons.addButton(self._apply_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        # Signals
        self._field_combo.currentIndexChanged.connect(self._refresh_ui)
        self._mode_combo.currentIndexChanged.connect(self._refresh_ui)
        self._find_input.textChanged.connect(self._refresh_preview)
        self._value_input.textChanged.connect(self._refresh_preview)
        self._case_cb.toggled.connect(self._refresh_preview)
        self._regex_cb.toggled.connect(self._refresh_preview)
        self._html_cb.toggled.connect(self._refresh_preview)

        self._refresh_ui()
        self._value_input.setFocus()

        # Allow Ctrl+Enter / Ctrl+Return to apply directly from the text input.
        for key in ("Ctrl+Return", "Ctrl+Enter"):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(self._accept_if_valid)

    def _accept_if_valid(self) -> None:
        if self._apply_btn.isEnabled():
            self.accept()

    def build_spec(self) -> BatchEditSpec:
        field_name = self._field_combo.currentData() or ""
        mode = self._mode_combo.currentData() or EditMode.REPLACE
        return BatchEditSpec(
            field_name=str(field_name),
            mode=mode,
            value=self._value_input.toPlainText(),
            find_text=self._find_input.text(),
            use_regex=self._regex_cb.isChecked(),
            case_sensitive=self._case_cb.isChecked(),
            raw_html=self._html_cb.isChecked(),
        )

    def _refresh_ui(self) -> None:
        mode = self._mode_combo.currentData() or EditMode.REPLACE
        is_find = mode == EditMode.FIND_REPLACE
        is_clear = mode == EditMode.CLEAR

        self._find_label.setVisible(is_find)
        self._find_input.setVisible(is_find)
        self._case_cb.setVisible(is_find)
        self._regex_cb.setVisible(is_find)

        self._value_label.setVisible(not is_clear)
        self._value_input.setVisible(not is_clear)
        self._html_cb.setVisible(not is_clear)

        if mode == EditMode.REPLACE:
            self._value_label.setText("New value:")
            self._value_input.setPlaceholderText("Value to set on every selected note (e.g. 3-A)…")
        elif mode == EditMode.PREPEND:
            self._value_label.setText("Text to prepend:")
            self._value_input.setPlaceholderText("Inserted at the start of the field…")
        elif mode == EditMode.APPEND:
            self._value_label.setText("Text to append:")
            self._value_input.setPlaceholderText("Added to the end of the field…")
        elif mode == EditMode.FIND_REPLACE:
            self._value_label.setText("Replace with:")
            self._value_input.setPlaceholderText("Replacement text (leave empty to remove matches)…")

        self._refresh_preview()

    def _refresh_preview(self) -> None:
        spec = self.build_spec()
        preview = compute_preview(self._notes_fields, spec)

        if preview.error:
            self._summary_label.setStyleSheet("color: #dc2626; font-weight: 600;")
            self._summary_label.setText(preview.error)
            self._sample_label.setVisible(False)
            self._apply_btn.setEnabled(False)
            return

        self._summary_label.setStyleSheet("font-weight: 600;")
        details: list[str] = []
        if preview.skipped_missing_field > 0:
            details.append(
                f'{preview.skipped_missing_field:,} skipped (no "{spec.field_name}" field)'
            )
        if preview.unchanged_notes > 0:
            details.append(f"{preview.unchanged_notes:,} unchanged")

        suffix = f" ({', '.join(details)})" if details else ""
        self._summary_label.setText(
            f"Will update {preview.will_change_notes:,} of {preview.total_notes:,} notes{suffix}"
        )

        if preview.sample_before is not None and preview.sample_after is not None:
            before = format_snippet(preview.sample_before)
            after = format_snippet(preview.sample_after)
            self._sample_label.setText(f'Example: "{before}"  →  "{after}"')
            self._sample_label.setVisible(True)
        else:
            self._sample_label.setVisible(False)

        self._apply_btn.setEnabled(preview.will_change_notes > 0)


def _execute_batch_edit(
    browser: Browser,
    note_ids: Sequence[NoteId],
    spec: BatchEditSpec,
) -> None:
    updated_count = [0]

    def _op(col: Collection) -> OpChanges:
        modified = []
        for nid in note_ids:
            note = col.get_note(nid)
            if spec.field_name not in note:
                continue
            old_val = note[spec.field_name]
            new_val = apply_edit_to_value(old_val, spec)
            if new_val != old_val:
                note[spec.field_name] = new_val
                modified.append(note)

        updated_count[0] = len(modified)
        if not modified:
            return OpChanges()

        pos = col.add_custom_undo_entry(f"Batch Edit ({spec.field_name})")
        col.update_notes(modified)
        return col.merge_undo_entries(pos)

    def _on_success(_changes: OpChanges) -> None:
        count = updated_count[0]
        noun = "note" if count == 1 else "notes"
        tooltip(f'Updated {count:,} {noun} in "{spec.field_name}".', parent=browser)

    CollectionOp(parent=browser, op=_op).success(_on_success).run_in_background()


def _open_dialog(browser: Browser, module_name: str) -> None:
    if mw is None or mw.col is None:
        return

    note_ids = list(browser.selected_notes())
    if not note_ids:
        tooltip("Select one or more cards or notes first.", parent=browser)
        return

    card_count = len(browser.selected_cards())
    notes_fields: list[dict[str, str]] = []
    for nid in note_ids:
        note = mw.col.get_note(nid)
        notes_fields.append({name: note[name] for name in note.keys()})

    raw_cfg = mw.addonManager.getConfig(module_name) or {}
    default_mode = parse_default_mode(raw_cfg.get("default_mode"))
    preserve_html = bool(raw_cfg.get("preserve_html_by_default", False))

    dialog = BatchEditDialog(
        browser=browser,
        note_ids=note_ids,
        selected_card_count=card_count,
        notes_fields=notes_fields,
        default_mode=default_mode,
        preserve_html_by_default=preserve_html,
    )
    if dialog.exec() == QDialog.DialogCode.Accepted:
        spec = dialog.build_spec()
        _execute_batch_edit(browser, note_ids, spec)


def launch_batch_edit(browser: Browser, module_name: str) -> None:
    """Flush any unsaved edit in the Browser's editor, then open Batch Edit."""
    editor = getattr(browser, "editor", None)
    if editor is not None and getattr(editor, "note", None) is not None:
        editor.saveNow(lambda: _open_dialog(browser, module_name))
    else:
        _open_dialog(browser, module_name)

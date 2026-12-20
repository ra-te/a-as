"""Native Qt6 top progress bar widget with customizable multi-stop gradient."""

from __future__ import annotations

from aqt.qt import (
    QColor,
    QEasingCurve,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QRectF,
    QSizePolicy,
    Qt,
    QVariantAnimation,
    QWidget,
)

from .config import ProgressBarConfig
from .progress import DailyProgress, build_gradient_stops, interpolate_gradient_color


def _is_night_mode() -> bool:
    try:
        from aqt.theme import theme_manager

        return bool(theme_manager.night_mode)
    except Exception:
        return False


class TopProgressBar(QWidget):
    """Sleek full-width gradient progress bar rendered at the top of Anki's window."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = ProgressBarConfig()
        self._progress = DailyProgress(0, 0, 0, 0)
        self._display_ratio = 0.0
        self._initialized = False

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self._config.height)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)

    def _on_anim_value(self, value: object) -> None:
        try:
            self._display_ratio = max(0.0, min(1.0, float(value)))
        except (TypeError, ValueError):
            return
        self.update()

    def apply_state(
        self,
        progress: DailyProgress,
        config: ProgressBarConfig,
        *,
        snap: bool = False,
    ) -> None:
        self._progress = progress
        self._config = config

        if self.height() != config.height:
            self.setFixedHeight(config.height)

        self.setToolTip(progress.format_tooltip())

        target = progress.ratio
        should_animate = config.animate and self._initialized and not snap
        self._initialized = True

        if should_animate and abs(target - self._display_ratio) > 1e-4:
            self._anim.stop()
            self._anim.setStartValue(self._display_ratio)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._anim.stop()
            self._display_ratio = target
            self.update()

    def paintEvent(self, _event: object) -> None:
        w = float(self.width())
        h = float(self.height())
        if w <= 0 or h <= 0:
            return

        night = _is_night_mode()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 1. Track background
        if self._config.background_color:
            bg_color = QColor(self._config.background_color)
        else:
            bg_color = QColor("#26272b" if night else "#e5e7eb")
        painter.fillRect(QRectF(0.0, 0.0, w, h), bg_color)

        # 2. Gradient fill
        fill_w = w * self._display_ratio
        if fill_w > 0.0:
            mode = self._config.gradient_mode
            if mode == "solid":
                solid = QColor(
                    interpolate_gradient_color(self._config.colors, self._display_ratio)
                )
                painter.fillRect(QRectF(0.0, 0.0, fill_w, h), solid)
            else:
                grad_end = fill_w if mode == "stretch" else w
                gradient = QLinearGradient(0.0, 0.0, max(1.0, grad_end), 0.0)
                for stop_pos, hex_color in build_gradient_stops(self._config.colors):
                    gradient.setColorAt(stop_pos, QColor(hex_color))
                painter.fillRect(QRectF(0.0, 0.0, fill_w, h), gradient)

        # Subtle bottom hairline separating the bar cleanly from Anki's top toolbar
        divider = QColor(255, 255, 255, 18) if night else QColor(0, 0, 0, 20)
        painter.fillRect(QRectF(0.0, h - 1.0, w, 1.0), divider)

        # 3. Centered high-contrast label overlay
        if self._config.show_text and h >= 12.0:
            label = self._progress.format_label(self._config.text_format)
            if label:
                font = QFont("Nunito")
                font.setStyleHint(QFont.StyleHint.SansSerif)
                font.setPixelSize(max(9, min(12, int(h - 4))))
                font.setBold(True)
                painter.setFont(font)

                metrics = QFontMetrics(font)
                text_w = float(metrics.horizontalAdvance(label))
                pill_h = min(h - 2.0, float(metrics.height()) + 1.0)
                pill_w = min(w - 8.0, text_w + 14.0)
                pill_rect = QRectF((w - pill_w) / 2.0, (h - pill_h) / 2.0, pill_w, pill_h)

                # Translucent pill keeps text crisp over red, yellow, green, and empty track
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(15, 23, 42, 145))
                painter.drawRoundedRect(pill_rect, pill_h / 2.0, pill_h / 2.0)

                fg = (
                    QColor(self._config.text_color)
                    if self._config.text_color
                    else QColor("#ffffff")
                )
                painter.setPen(fg)
                painter.drawText(
                    pill_rect,
                    Qt.AlignmentFlag.AlignCenter,
                    label,
                )

        painter.end()

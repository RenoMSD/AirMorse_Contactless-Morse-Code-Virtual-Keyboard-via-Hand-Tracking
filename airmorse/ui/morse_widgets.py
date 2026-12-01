"""Crisp, custom-painted Morse code glyphs and lookup tables with generous symbol spacing."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QWidget

from airmorse.gesture.morse import CHAR_TO_MORSE

COLOR_BG = "#0E121A"
COLOR_CARD = "#181E29"
COLOR_BORDER = "#263043"
COLOR_TEXT = "#FFFFFF"
COLOR_MUTED = "#8A99AD"

COLOR_DOT = "#00E5FF"     # Cyan neon (Dot - Index)
COLOR_DASH = "#00E676"    # Mint neon (Dash - Middle)
COLOR_ENTER = "#7C4DFF"   # Purple (Enter / Space / Newline)
COLOR_DELETE = "#FF5252"  # Coral Red (Delete / Error)


def format_morse_html(
    sequence: str,
    dot_color: str = COLOR_DOT,
    dash_color: str = COLOR_DASH,
) -> str:
    """Format a raw '.'/'-' string as color-coded, well-spaced HTML symbols."""
    if not sequence:
        return f"<span style='color:{COLOR_MUTED}'>—</span>"
    parts: list[str] = []
    for ch in sequence:
        if ch == ".":
            parts.append(f"<span style='color:{dot_color}; font-weight:700;'>•</span>")
        elif ch == "-":
            parts.append(f"<span style='color:{dash_color}; font-weight:700;'>–</span>")
        else:
            parts.append(f"<span style='color:{COLOR_TEXT};'>{ch}</span>")
    return "&nbsp;&nbsp;".join(parts)


class MorseGlyphStrip(QWidget):
    """QPainter-drawn Morse sequence: crisp Cyan circles for dots and Mint pills for dashes.

    Guaranteed pixel-accurate separation between every symbol so dashes never fuse together
    and dots are always clearly visible at any size.
    """

    def __init__(
        self,
        sequence: str = "",
        *,
        dot_diameter: float = 5.5,
        dash_width: float = 11.5,
        dash_height: float = 4.2,
        gap: float = 4.8,
        dot_color: str = COLOR_DOT,
        dash_color: str = COLOR_DASH,
        fixed_min_width: int | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._sequence = sequence
        self._dot_d = float(dot_diameter)
        self._dash_w = float(dash_width)
        self._dash_h = float(dash_height)
        self._gap = float(gap)
        self._dot_color = QColor(dot_color)
        self._dash_color = QColor(dash_color)
        self._fixed_min_width = fixed_min_width
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(max(12, int(round(max(self._dot_d, self._dash_h) + 8))))

    @property
    def sequence(self) -> str:
        return self._sequence

    def set_sequence(self, sequence: str) -> None:
        if sequence != self._sequence:
            self._sequence = sequence
            self.updateGeometry()
            self.update()

    def content_width(self) -> float:
        if not self._sequence:
            return 0.0
        total = 0.0
        for idx, ch in enumerate(self._sequence):
            if idx > 0:
                total += self._gap
            if ch == ".":
                total += self._dot_d
            elif ch == "-":
                total += self._dash_w
            else:
                total += self._dot_d
        return total

    def sizeHint(self) -> QSize:
        w = int(round(self.content_width() + 4))
        if self._fixed_min_width is not None:
            w = max(w, self._fixed_min_width)
        return QSize(max(12, w), self.height())

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, event) -> None:
        if not self._sequence:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)

        cy = self.height() / 2.0
        x = 1.0
        for idx, ch in enumerate(self._sequence):
            if idx > 0:
                x += self._gap
            if ch == ".":
                painter.setBrush(self._dot_color)
                r = self._dot_d / 2.0
                painter.drawEllipse(QRectF(x, cy - r, self._dot_d, self._dot_d))
                x += self._dot_d
            elif ch == "-":
                painter.setBrush(self._dash_color)
                half_h = self._dash_h / 2.0
                radius = self._dash_h / 2.0
                painter.drawRoundedRect(
                    QRectF(x, cy - half_h, self._dash_w, self._dash_h),
                    radius,
                    radius,
                )
                x += self._dash_w
            else:
                x += self._dot_d
        painter.end()


class MorseChartCell(QFrame):
    """Single character + crisp painted Morse code cell with live active highlight."""

    def __init__(
        self,
        character: str,
        code: str,
        *,
        compact: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.character = character
        self.code = code
        self._active = False
        self._compact = compact

        row = QHBoxLayout(self)
        if compact:
            row.setContentsMargins(3, 1, 3, 1)
            row.setSpacing(4)
        else:
            row.setContentsMargins(6, 2, 6, 2)
            row.setSpacing(6)

        self.char_label = QLabel(character)
        self.char_label.setFont(QFont("Consolas", 8 if compact else 10, QFont.Weight.Bold))
        self.char_label.setFixedWidth(12 if compact else 16)
        self.char_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.char_label.setStyleSheet(f"color: {COLOR_TEXT}; background: transparent; border: none;")

        if compact:
            self.glyphs = MorseGlyphStrip(
                code,
                dot_diameter=4.0,
                dash_width=8.0,
                dash_height=3.2,
                gap=3.2,
                fixed_min_width=52,
            )
        else:
            self.glyphs = MorseGlyphStrip(
                code,
                dot_diameter=5.6,
                dash_width=11.0,
                dash_height=4.2,
                gap=4.5,
                fixed_min_width=74,
            )

        row.addWidget(self.char_label)
        row.addWidget(self.glyphs, stretch=1)
        self._apply_style()

    def set_active(self, active: bool) -> None:
        active = bool(active)
        if active != self._active:
            self._active = active
            self._apply_style()

    def _apply_style(self) -> None:
        if self._active:
            self.setStyleSheet(
                f"""
                MorseChartCell {{
                    background: rgba(0, 229, 255, 0.14);
                    border: 1px solid {COLOR_DOT};
                    border-radius: 4px;
                }}
                """
            )
            self.char_label.setStyleSheet(
                f"color: {COLOR_DOT}; background: transparent; border: none; font-weight: 700;"
            )
        else:
            bg = "transparent" if self._compact else "rgba(14, 18, 26, 0.55)"
            self.setStyleSheet(
                f"""
                MorseChartCell {{
                    background: {bg};
                    border: 1px solid transparent;
                    border-radius: 4px;
                }}
                """
            )
            self.char_label.setStyleSheet(
                f"color: {COLOR_TEXT}; background: transparent; border: none; font-weight: 700;"
            )


class MorseChartWidget(QWidget):
    """4-column Morse lookup grid (A-Z and 0-9) using crisp non-sticking painted glyphs."""

    def __init__(
        self,
        columns: int = 4,
        *,
        compact: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._cells: dict[str, MorseChartCell] = {}
        self._active_char: str = ""

        grid = QGridLayout(self)
        if compact:
            grid.setContentsMargins(2, 2, 2, 2)
            grid.setHorizontalSpacing(4)
            grid.setVerticalSpacing(1)
        else:
            grid.setContentsMargins(0, 2, 0, 2)
            grid.setHorizontalSpacing(6)
            grid.setVerticalSpacing(3)

        characters = [chr(code) for code in range(ord("A"), ord("Z") + 1)]
        characters.extend(str(digit) for digit in range(10))
        row_count = (len(characters) + columns - 1) // columns

        for index, character in enumerate(characters):
            cell = MorseChartCell(character, CHAR_TO_MORSE[character], compact=compact)
            self._cells[character] = cell
            grid.addWidget(cell, index % row_count, index // row_count)

        self.setStyleSheet("background: transparent;")

    @property
    def active_char(self) -> str:
        return self._active_char

    @property
    def cells(self) -> dict[str, MorseChartCell]:
        return self._cells

    def set_active_char(self, character: str) -> None:
        upper = character.upper() if character else ""
        if upper == self._active_char:
            return
        if self._active_char in self._cells:
            self._cells[self._active_char].set_active(False)
        self._active_char = upper if upper in self._cells else ""
        if self._active_char:
            self._cells[self._active_char].set_active(True)

"""The frame the learning tabs share: a column of cards in a frameless scroll area."""

from __future__ import annotations

from PyQt6.QtWidgets import QFrame, QLayout, QScrollArea, QVBoxLayout, QWidget

from learnharness_client import design


def panel_column(*, top_margin: bool = True) -> tuple[QWidget, QVBoxLayout]:
    """The scrolled content and its layout, with the panel margins and spacing."""
    content = QWidget()
    layout = QVBoxLayout(content)
    left, top, right, bottom = design.PANEL_MARGINS
    layout.setContentsMargins(left, top if top_margin else 0, right, bottom)
    layout.setSpacing(design.PANEL_SPACING)
    return content, layout


def scroll_frame(
    panel: QWidget, content: QWidget, layout: QVBoxLayout, header: QLayout | None = None
) -> QScrollArea:
    """Ends the column, puts it in a scroll area filling the panel, an optional fixed header
    above it that never scrolls away."""
    layout.addStretch(1)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(content)
    outer = QVBoxLayout(panel)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    if header is not None:
        outer.addLayout(header)
    outer.addWidget(scroll)
    return scroll

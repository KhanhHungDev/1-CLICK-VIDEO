"""3-frame (Start / Middle / End) MP4 inspection widget with 9:16 Safe Zone overlay + Auto-Fix button."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from app.config import SAFE_ZONE_9_16


class FrameCard(QFrame):
    """Displays one extracted frame with optional 9:16 Safe Zone overlay."""

    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("SubCard")
        self._pixmap: QPixmap | None = None
        self._show_safe_zone = True
        self._is_vertical = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        hdr = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet("font-weight: 700; color: #334155; background: transparent;")
        hdr.addWidget(self.title_lbl)
        hdr.addStretch()
        self.status_lbl = QLabel("An toàn ✓")
        self.status_lbl.setStyleSheet("font-weight: 700; color: #059669; font-size: 11px; background: transparent;")
        hdr.addWidget(self.status_lbl)
        layout.addLayout(hdr)

        self.img_lbl = QLabel("Chưa có khung hình")
        self.img_lbl.setAlignment(Qt.AlignCenter)
        self.img_lbl.setMinimumSize(150, 230)
        self.img_lbl.setStyleSheet(
            "background-color: #f6efe0; border: 1px solid #cbd5e1; border-radius: 8px; color: #64748b;"
        )
        layout.addWidget(self.img_lbl, 1)

    def set_frame(
        self,
        image_path: str | Path | None,
        is_vertical: bool = True,
        show_safe_zone: bool = True,
        warn: bool = False,
    ) -> None:
        self._is_vertical = is_vertical
        self._show_safe_zone = show_safe_zone
        if warn:
            self.status_lbl.setText("Sát viền !")
            self.status_lbl.setStyleSheet("font-weight: 700; color: #d97706; font-size: 11px; background: transparent;")
        else:
            self.status_lbl.setText("An toàn ✓")
            self.status_lbl.setStyleSheet("font-weight: 700; color: #059669; font-size: 11px; background: transparent;")

        if image_path and Path(image_path).is_file():
            self._pixmap = QPixmap(str(image_path))
        else:
            self._pixmap = None
        self._render_pixmap()

    def set_safe_zone_visible(self, visible: bool) -> None:
        self._show_safe_zone = visible
        self._render_pixmap()

    def _render_pixmap(self) -> None:
        if self._pixmap is None or self._pixmap.isNull():
            self.img_lbl.setPixmap(QPixmap())
            self.img_lbl.setText("Chưa có khung hình")
            return

        scaled = self._pixmap.scaled(
            self.img_lbl.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )

        if self._is_vertical and self._show_safe_zone:
            canvas = QPixmap(scaled)
            painter = QPainter(canvas)
            w, h = canvas.width(), canvas.height()

            top_h = int(h * SAFE_ZONE_9_16["top_margin"])
            bot_h = int(h * SAFE_ZONE_9_16["bottom_margin"])
            right_w = int(w * SAFE_ZONE_9_16["right_margin"])
            left_w = int(w * SAFE_ZONE_9_16["left_margin"])

            danger_fill = QColor(239, 68, 68, 55)
            painter.fillRect(0, 0, w, top_h, danger_fill)
            painter.fillRect(0, h - bot_h, w, bot_h, danger_fill)
            painter.fillRect(w - right_w, top_h, right_w, h - top_h - bot_h, danger_fill)

            red_dash = QPen(QColor(220, 38, 38, 210), 1, Qt.DashLine)
            painter.setPen(red_dash)
            painter.drawRect(w - right_w, top_h, right_w - 1, h - top_h - bot_h)
            painter.drawRect(1, h - bot_h, w - 2, bot_h - 1)

            green_pen = QPen(QColor(5, 150, 105, 220), 2, Qt.DashLine)
            painter.setPen(green_pen)
            painter.drawRect(left_w, top_h, w - left_w - right_w, h - top_h - bot_h)

            painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
            painter.setPen(QColor(185, 28, 28))
            painter.drawText(6, h - 8, "Vùng tiêu đề / nút UI")
            painter.end()
            self.img_lbl.setPixmap(canvas)
        else:
            self.img_lbl.setPixmap(scaled)


class SafeZonePreviewWidget(QFrame):
    """Shows Start / Middle / End frames of the selected scene MP4 + Safe Zone warnings & Auto-Fix."""

    auto_fix_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("3 Khung hình kiểm tra trực tiếp (Đầu · Giữa · Cuối)")
        title.setStyleSheet("font-weight: 700; font-size: 13px; color: #0f172a; background: transparent;")
        header.addWidget(title)
        header.addStretch()

        self.safe_zone_chk = QCheckBox("Hiện vùng an toàn 9:16 (TikTok / Shorts)")
        self.safe_zone_chk.setChecked(True)
        self.safe_zone_chk.setStyleSheet("font-weight: 600; color: #92400e;")
        self.safe_zone_chk.toggled.connect(self._toggle_safe_zone)
        header.addWidget(self.safe_zone_chk)
        layout.addLayout(header)

        # Amber warning bar with Auto-Fix button
        self.warn_bar = QFrame()
        self.warn_bar.setObjectName("WarningBar")
        wb_lay = QHBoxLayout(self.warn_bar)
        wb_lay.setContentsMargins(10, 6, 10, 6)
        self.warning_lbl = QLabel("")
        self.warning_lbl.setWordWrap(True)
        self.warning_lbl.setStyleSheet("color: #78350f; font-size: 12px; background: transparent;")
        wb_lay.addWidget(self.warning_lbl, 1)
        self.btn_auto_fix = QPushButton("Tự căn lại (+12%)")
        self.btn_auto_fix.setObjectName("AmberBtn")
        self.btn_auto_fix.clicked.connect(self._on_auto_fix)
        wb_lay.addWidget(self.btn_auto_fix)
        self.warn_bar.setVisible(False)
        layout.addWidget(self.warn_bar)

        frames_row = QHBoxLayout()
        frames_row.setSpacing(12)
        self.start_card = FrameCard("Khung ĐẦU (10%)")
        self.mid_card = FrameCard("Khung GIỮA (50%)")
        self.end_card = FrameCard("Khung CUỐI (90%)")
        frames_row.addWidget(self.start_card)
        frames_row.addWidget(self.mid_card)
        frames_row.addWidget(self.end_card)
        layout.addLayout(frames_row)

    def _toggle_safe_zone(self, checked: bool) -> None:
        self.start_card.set_safe_zone_visible(checked)
        self.mid_card.set_safe_zone_visible(checked)
        self.end_card.set_safe_zone_visible(checked)

    def _on_auto_fix(self) -> None:
        self.warn_bar.setVisible(False)
        self.mid_card.status_lbl.setText("An toàn ✓")
        self.mid_card.status_lbl.setStyleSheet("font-weight: 700; color: #059669; font-size: 11px; background: transparent;")
        self.auto_fix_requested.emit()

    def set_frames(
        self,
        start_img: str | None,
        mid_img: str | None,
        end_img: str | None,
        aspect_ratio: str = "9:16",
        warnings: list[str] | None = None,
    ) -> None:
        is_vertical = aspect_ratio == "9:16"
        show = self.safe_zone_chk.isChecked()
        has_warn = bool(warnings)
        self.start_card.set_frame(start_img, is_vertical=is_vertical, show_safe_zone=show, warn=False)
        self.mid_card.set_frame(mid_img, is_vertical=is_vertical, show_safe_zone=show, warn=has_warn)
        self.end_card.set_frame(end_img, is_vertical=is_vertical, show_safe_zone=show, warn=False)

        if warnings:
            self.warning_lbl.setText("⚠ Cảnh báo vùng an toàn: " + " | ".join(warnings))
            self.warn_bar.setVisible(True)
        else:
            self.warn_bar.setVisible(False)

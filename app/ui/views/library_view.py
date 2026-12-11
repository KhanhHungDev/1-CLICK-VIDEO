"""Màn hình Thư viện Video & Thư viện Hình ảnh (lưu gọn trong app/data/library)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.config import EXPORTS_DIR, LIBRARY_IMAGES_DIR, LIBRARY_VIDEOS_DIR
from app.ui.state import StudioState


class LibraryView(QWidget):
    """Reusable media library view for either 'video' or 'image' mode."""

    def __init__(self, state: StudioState, kind: str, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.kind = kind  # "video" | "image"

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        top = QHBoxLayout()
        title_txt = "Thư viện Video (app/data)" if kind == "video" else "Thư viện Hình ảnh (app/data)"
        title = QLabel(title_txt)
        title.setObjectName("SectionTitle")
        top.addWidget(title)
        top.addStretch()

        btn_add = QPushButton("+ Thêm tệp vào thư viện")
        btn_add.setObjectName("PrimaryBtn")
        btn_add.clicked.connect(self._import_file)
        top.addWidget(btn_add)

        btn_open = QPushButton("Mở thư mục chứa")
        btn_open.clicked.connect(self._open_folder)
        top.addWidget(btn_open)

        btn_refresh = QPushButton("Làm mới")
        btn_refresh.clicked.connect(self.refresh)
        top.addWidget(btn_refresh)
        root.addLayout(top)

        self.list_widget = QListWidget()
        if kind == "image":
            self.list_widget.setViewMode(QListWidget.IconMode)
            self.list_widget.setIconSize(QPixmap(160, 120).size())
            self.list_widget.setResizeMode(QListWidget.Adjust)
            self.list_widget.setSpacing(10)
        self.list_widget.itemDoubleClicked.connect(self._open_selected)
        root.addWidget(self.list_widget, 1)

        self.refresh()

    def _target_dir(self) -> Path:
        return LIBRARY_VIDEOS_DIR if self.kind == "video" else LIBRARY_IMAGES_DIR

    def refresh(self) -> None:
        self.list_widget.clear()
        exts = (".mp4", ".mov", ".mkv", ".webm") if self.kind == "video" else (".png", ".jpg", ".jpeg", ".webp")
        dirs = [self._target_dir()]
        if self.kind == "video":
            dirs.append(EXPORTS_DIR)

        seen: set[str] = set()
        for d in dirs:
            if not d.exists():
                continue
            for p in sorted(d.rglob("*"), key=lambda x: x.stat().st_mtime, reverse=True):
                if not p.is_file() or p.suffix.lower() not in exts:
                    continue
                sp = str(p)
                if sp in seen:
                    continue
                seen.add(sp)
                item = QListWidgetItem(p.name)
                item.setData(Qt.UserRole, sp)
                item.setToolTip(sp)
                if self.kind == "image":
                    pix = QPixmap(sp).scaled(150, 110, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    item.setIcon(pix)
                self.list_widget.addItem(item)

    def _import_file(self) -> None:
        flt = "Video (*.mp4 *.mov *.mkv *.webm)" if self.kind == "video" else "Hình ảnh (*.png *.jpg *.jpeg *.webp)"
        files, _ = QFileDialog.getOpenFileNames(self, "Chọn tệp thêm vào thư viện", "", flt)
        if not files:
            return
        dest_dir = self._target_dir()
        dest_dir.mkdir(parents=True, exist_ok=True)
        for src in files:
            p = Path(src)
            dst = dest_dir / p.name
            if dst.resolve() != p.resolve():
                shutil.copy2(p, dst)
            self.state.db.add_asset(self.kind, p.name, str(dst))
        self.refresh()

    def _open_folder(self) -> None:
        d = self._target_dir()
        d.mkdir(parents=True, exist_ok=True)
        os.startfile(str(d))

    def _open_selected(self, item: QListWidgetItem) -> None:
        path = item.data(Qt.UserRole)
        if path and Path(path).exists():
            os.startfile(path)

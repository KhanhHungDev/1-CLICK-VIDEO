"""Tab 3: Xuất video & Safe Zone (3 frames Start/Mid/End + Thumbnail JPG live preview + TXT)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.state import StudioState
from app.ui.widgets.safe_zone import SafeZonePreviewWidget


class ExportView(QWidget):
    """Tab 3 matching HTML mockup: 3-Frame Safe Zone Inspector + Publish Kit (MP4, SRT, JPG, TXT)."""

    render_full_requested = Signal(int)                 # project_id
    stop_render_requested = Signal()
    inspect_mp4_requested = Signal(int)                 # project_id
    export_thumbnail_requested = Signal(int, str)       # project_id, overlay_text
    generate_meta_requested = Signal(int)               # project_id
    export_txt_requested = Signal(int, str, str)        # project_id, title, description

    def __init__(self, state: StudioState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.current_project_id: int | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # Header Card
        hdr_card = QFrame()
        hdr_card.setObjectName("Card")
        hc_lay = QHBoxLayout(hdr_card)
        hc_lay.setContentsMargins(16, 12, 16, 12)

        hl = QVBoxLayout()
        title = QLabel("Kiểm tra trực tiếp bản xuất & Đóng gói đăng kênh")
        title.setObjectName("SectionTitle")
        hl.addWidget(title)
        sub = QLabel(
            "Kiểm tra 3 khung hình Đầu / Giữa / Cuối, bật vùng an toàn 9:16 và xuất bộ file đăng video (MP4 + SRT + Bìa JPG + Mô tả TXT)."
        )
        sub.setObjectName("MutedText")
        hl.addWidget(sub)
        hc_lay.addLayout(hl, 1)

        self.project_combo = QComboBox()
        self.project_combo.setMinimumWidth(220)
        self.project_combo.currentIndexChanged.connect(self._on_project_changed)
        hc_lay.addWidget(self.project_combo)

        self.btn_inspect = QPushButton("Trích 3 khung MP4")
        self.btn_inspect.clicked.connect(self._on_inspect)
        hc_lay.addWidget(self.btn_inspect)

        self.btn_stop = QPushButton("■ Dừng")
        self.btn_stop.setObjectName("DangerSoftBtn")
        self.btn_stop.clicked.connect(self.stop_render_requested.emit)
        hc_lay.addWidget(self.btn_stop)
        root.addWidget(hdr_card)

        # 3-Frame Safe Zone Widget
        self.safe_zone_widget = SafeZonePreviewWidget()
        self.safe_zone_widget.auto_fix_requested.connect(self._on_auto_fix_safezone)
        root.addWidget(self.safe_zone_widget, 1)

        # Bottom Publish Kit Card (Thumbnail JPG live preview + Title/Desc TXT)
        pub_card = QFrame()
        pub_card.setObjectName("Card")
        pc_lay = QHBoxLayout(pub_card)
        pc_lay.setContentsMargins(16, 14, 16, 14)
        pc_lay.setSpacing(16)

        # Left: Live Thumbnail JPG preview
        thumb_col = QVBoxLayout()
        t_lbl = QLabel("Ảnh bìa (Thumbnail JPG)")
        t_lbl.setStyleSheet("font-weight: 700; color: #1e293b; background: transparent;")
        thumb_col.addWidget(t_lbl)

        self.thumb_preview = QLabel("TIÊU ĐỀ ẢNH BÌA")
        self.thumb_preview.setAlignment(Qt.AlignCenter)
        self.thumb_preview.setWordWrap(True)
        self.thumb_preview.setFixedHeight(112)
        self.thumb_preview.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #fef3c7, stop:1 #ffedd5); "
            "border: 1px solid #fed7aa; border-radius: 10px; "
            "color: #b91c1c; font-size: 16px; font-weight: 800; padding: 10px;"
        )
        thumb_col.addWidget(self.thumb_preview)

        self.thumb_text_edit = QLineEdit()
        self.thumb_text_edit.setPlaceholderText("Sửa chữ đè trên ảnh bìa...")
        self.thumb_text_edit.textChanged.connect(
            lambda txt: self.thumb_preview.setText((txt.strip() or "TIÊU ĐỀ ẢNH BÌA").upper())
        )
        thumb_col.addWidget(self.thumb_text_edit)
        pc_lay.addLayout(thumb_col, 5)

        # Right: Title + Description + Export Buttons
        meta_col = QVBoxLayout()
        m_hdr = QHBoxLayout()
        m_lbl = QLabel("Tiêu đề & Mô tả (Xuất file TXT)")
        m_lbl.setStyleSheet("font-weight: 700; color: #1e293b; background: transparent;")
        m_hdr.addWidget(m_lbl)
        m_hdr.addStretch()
        self.btn_ai_meta = QPushButton("✨ AI gợi ý Tiêu đề && Mô tả")
        self.btn_ai_meta.clicked.connect(self._on_ai_meta)
        m_hdr.addWidget(self.btn_ai_meta)
        meta_col.addLayout(m_hdr)

        self.pub_title_edit = QLineEdit()
        self.pub_title_edit.setPlaceholderText("Tiêu đề đăng TikTok / Shorts / YouTube...")
        meta_col.addWidget(self.pub_title_edit)

        self.pub_desc_edit = QPlainTextEdit()
        self.pub_desc_edit.setFixedHeight(64)
        self.pub_desc_edit.setPlaceholderText("Mô tả video + hashtag đăng kênh...")
        meta_col.addWidget(self.pub_desc_edit)

        btn_row = QHBoxLayout()
        self.btn_export_mp4 = QPushButton("Xuất MP4 + SRT rời")
        self.btn_export_mp4.setObjectName("OrangeBtn")
        self.btn_export_mp4.clicked.connect(self._on_export_mp4)
        btn_row.addWidget(self.btn_export_mp4)

        self.btn_export_jpg = QPushButton("Tải ảnh bìa (.JPG)")
        self.btn_export_jpg.setObjectName("DarkBtn")
        self.btn_export_jpg.clicked.connect(self._on_export_jpg)
        btn_row.addWidget(self.btn_export_jpg)

        self.btn_export_txt = QPushButton("Tải mô tả (.TXT)")
        self.btn_export_txt.clicked.connect(self._on_export_txt)
        btn_row.addWidget(self.btn_export_txt)
        btn_row.addStretch()
        meta_col.addLayout(btn_row)

        self.export_path_lbl = QLabel("Chưa xuất MP4")
        self.export_path_lbl.setObjectName("MutedText")
        meta_col.addWidget(self.export_path_lbl)

        pc_lay.addLayout(meta_col, 7)
        root.addWidget(pub_card)

        self.refresh_projects()

    def refresh_projects(self, select_project_id: int | None = None) -> None:
        self.project_combo.blockSignals(True)
        self.project_combo.clear()
        projects = self.state.db.list_projects()
        target_idx = 0
        for idx, p in enumerate(projects):
            self.project_combo.addItem(f"#{p['id']} · {p['title']}", p["id"])
            if select_project_id and p["id"] == select_project_id:
                target_idx = idx
        self.project_combo.blockSignals(False)
        if projects:
            self.project_combo.setCurrentIndex(target_idx)
            self.load_project(int(self.project_combo.currentData()))

    def load_project(self, project_id: int) -> None:
        proj = self.state.db.get_project(project_id)
        if not proj:
            return
        self.current_project_id = project_id
        self.pub_title_edit.setText(proj.get("publish_title") or proj["title"])
        self.pub_desc_edit.setPlainText(proj.get("publish_description") or "")
        if not self.thumb_text_edit.text().strip():
            self.thumb_text_edit.setText(proj["title"][:45].upper())
        out_p = proj.get("output_mp4_path") or ""
        self.export_path_lbl.setText(f"Bản xuất gần nhất: {out_p}" if out_p else "Chưa xuất MP4")

    def _on_project_changed(self) -> None:
        pid = self.project_combo.currentData()
        if pid:
            self.load_project(int(pid))

    def _on_auto_fix_safezone(self) -> None:
        self.state.db.set_setting("subtitle_margin_v_9_16", "145")
        self.state.status_message.emit("info", "Đã tự động nâng lề phụ đề 9:16 lên vùng an toàn (+12%).")

    def _on_export_mp4(self) -> None:
        if self.current_project_id:
            self.render_full_requested.emit(self.current_project_id)

    def _on_inspect(self) -> None:
        if self.current_project_id:
            self.inspect_mp4_requested.emit(self.current_project_id)

    def _on_export_jpg(self) -> None:
        if self.current_project_id:
            self.export_thumbnail_requested.emit(self.current_project_id, self.thumb_text_edit.text().strip())

    def _on_ai_meta(self) -> None:
        if self.current_project_id:
            self.generate_meta_requested.emit(self.current_project_id)

    def _on_export_txt(self) -> None:
        if self.current_project_id:
            self.export_txt_requested.emit(
                self.current_project_id,
                self.pub_title_edit.text().strip(),
                self.pub_desc_edit.toPlainText().strip(),
            )

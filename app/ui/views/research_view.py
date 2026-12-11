"""Tab 4: Ý tưởng & Phân tích kênh (yt-dlp + auto-editor + Gemini) matching HTML mockup."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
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


class ResearchView(QWidget):
    """Analyze competitor URL via yt-dlp + Gemini, trim silences via auto-editor, push idea to Queue."""

    analyze_url_requested = Signal(str, bool)      # url, download_media
    auto_edit_video_requested = Signal(str)        # input_video_path
    push_idea_to_queue_requested = Signal(str)     # prompt

    def __init__(self, state: StudioState, parent=None) -> None:
        super().__init__(parent)
        self.state = state

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(16, 14, 16, 14)
        c_lay.setSpacing(12)

        title = QLabel("Nghiên cứu nguồn & Phân tích kênh (yt-dlp + auto-editor + Gemini)")
        title.setObjectName("SectionTitle")
        c_lay.addWidget(title)

        url_row = QHBoxLayout()
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("Dán link YouTube / TikTok / Shorts / Facebook cần phân tích...")
        url_row.addWidget(self.url_edit, 1)

        self.dl_media_chk = QCheckBox("Tải mẫu & Cắt khoảng lặng (auto-editor)")
        self.dl_media_chk.setChecked(True)
        url_row.addWidget(self.dl_media_chk)

        self.btn_analyze = QPushButton("Phân tích bằng yt-dlp + Gemini")
        self.btn_analyze.setObjectName("OrangeBtn")
        self.btn_analyze.clicked.connect(self._on_analyze)
        url_row.addWidget(self.btn_analyze)
        c_lay.addLayout(url_row)

        # Direct auto-editor for local video
        ae_bar = QFrame()
        ae_bar.setObjectName("SubCard")
        ae_lay = QHBoxLayout(ae_bar)
        ae_lay.setContentsMargins(10, 8, 10, 8)
        ae_lay.addWidget(QLabel("Cắt khoảng lặng video trên máy (auto-editor):"))
        self.ae_path_edit = QLineEdit()
        self.ae_path_edit.setPlaceholderText("Chọn tệp video (.mp4) cần cắt đoạn thừa...")
        ae_lay.addWidget(self.ae_path_edit, 1)
        btn_pick = QPushButton("Chọn video...")
        btn_pick.clicked.connect(self._pick_video)
        ae_lay.addWidget(btn_pick)
        btn_ae = QPushButton("Chạy auto-editor")
        btn_ae.setObjectName("SuccessBtn")
        btn_ae.clicked.connect(self._on_auto_edit)
        ae_lay.addWidget(btn_ae)
        c_lay.addWidget(ae_bar)

        # Analysis output
        self.output_edit = QPlainTextEdit()
        self.output_edit.setPlaceholderText(
            "Kết quả phân tích metadata, phụ đề đối thủ và các ý tưởng video đề xuất từ Gemini sẽ hiện tại đây..."
        )
        c_lay.addWidget(self.output_edit, 1)

        # Push chosen idea straight to Batch Queue
        push_row = QHBoxLayout()
        self.idea_edit = QLineEdit()
        self.idea_edit.setPlaceholderText("Nhập hoặc dán 1 ý tưởng ưng ý để đẩy thẳng vào Hàng đợi sản xuất...")
        push_row.addWidget(self.idea_edit, 1)
        btn_push = QPushButton("+ Đẩy vào hàng đợi sản xuất")
        btn_push.setObjectName("AmberBtn")
        btn_push.clicked.connect(self._on_push_idea)
        push_row.addWidget(btn_push)
        c_lay.addLayout(push_row)

        root.addWidget(card, 1)

    def _on_analyze(self) -> None:
        url = self.url_edit.text().strip()
        if not url:
            self.state.status_message.emit("warn", "Vui lòng dán đường dẫn video/kênh cần phân tích.")
            return
        self.analyze_url_requested.emit(url, self.dl_media_chk.isChecked())

    def _pick_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Chọn video", "", "Video (*.mp4 *.mov *.mkv *.webm)")
        if path:
            self.ae_path_edit.setText(path)

    def _on_auto_edit(self) -> None:
        p = self.ae_path_edit.text().strip()
        if not p:
            self.state.status_message.emit("warn", "Vui lòng chọn video đầu vào cho auto-editor.")
            return
        self.auto_edit_video_requested.emit(p)

    def _on_push_idea(self) -> None:
        idea = self.idea_edit.text().strip()
        if idea:
            self.push_idea_to_queue_requested.emit(idea)
            self.idea_edit.clear()

    def set_result_text(self, text: str) -> None:
        self.output_edit.setPlainText(text)

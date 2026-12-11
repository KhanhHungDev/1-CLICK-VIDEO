"""Quick Post-Production bottom bar (Hậu kỳ nhanh)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
)

from app.config import LIBRARY_BGM_DIR, STICKMAN_ENGINE_DIR
from app.ui.state import StudioState


class QuickPostBar(QFrame):
    """Bottom Studio bar: Video + VieNeu-TTS + BGM (% volume) + SRT -> Quick Merge."""

    quick_merge_requested = Signal(dict)

    def __init__(self, state: StudioState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.setObjectName("QuickPostDock")
        self.setMaximumHeight(112)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(6)

        row1 = QHBoxLayout()
        title = QLabel("Hậu kỳ nhanh")
        title.setStyleSheet("font-weight: 700; color: #60a5fa;")
        row1.addWidget(title)

        self.video_edit = QLineEdit()
        self.video_edit.setPlaceholderText("Chọn video có sẵn (.mp4)...")
        row1.addWidget(self.video_edit, 2)
        btn_vid = QPushButton("Video...")
        btn_vid.clicked.connect(self._pick_video)
        row1.addWidget(btn_vid)

        self.srt_edit = QLineEdit()
        self.srt_edit.setPlaceholderText("Chọn phụ đề (.srt / .ass)...")
        row1.addWidget(self.srt_edit, 1)
        btn_srt = QPushButton("SRT...")
        btn_srt.clicked.connect(self._pick_srt)
        row1.addWidget(btn_srt)

        self.merge_btn = QPushButton("Ghép nhanh")
        self.merge_btn.setObjectName("SuccessBtn")
        self.merge_btn.clicked.connect(self._emit_merge)
        row1.addWidget(self.merge_btn)
        root.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Lời đọc thêm (tùy chọn):"))
        self.voice_text_edit = QLineEdit()
        self.voice_text_edit.setPlaceholderText("Nhập lời đọc VieNeu-TTS nếu muốn lồng tiếng mới, hoặc để trống để giữ tiếng gốc...")
        row2.addWidget(self.voice_text_edit, 2)

        row2.addWidget(QLabel("Nhạc nền không lời:"))
        self.bgm_combo = QComboBox()
        self.bgm_combo.setMinimumWidth(190)
        row2.addWidget(self.bgm_combo, 1)
        btn_bgm = QPushButton("Nạp nhạc...")
        btn_bgm.clicked.connect(self._pick_bgm)
        row2.addWidget(btn_bgm)

        row2.addWidget(QLabel("Âm lượng nhạc:"))
        self.vol_slider = QSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(int(self.state.db.get_setting("bgm_volume_percent", "18")))
        self.vol_slider.setFixedWidth(90)
        row2.addWidget(self.vol_slider)

        self.vol_lbl = QLabel(f"{self.vol_slider.value()}%")
        self.vol_lbl.setFixedWidth(36)
        self.vol_slider.valueChanged.connect(lambda v: self.vol_lbl.setText(f"{v}%"))
        row2.addWidget(self.vol_lbl)

        root.addLayout(row2)
        self.refresh_bgm_list()

    def refresh_bgm_list(self) -> None:
        self.bgm_combo.clear()
        self.bgm_combo.addItem("(Không chèn nhạc nền)", "")

        # Scan user's app/data/library/bgm
        if LIBRARY_BGM_DIR.exists():
            for ext in ("*.mp3", "*.wav", "*.m4a", "*.ogg"):
                for f in sorted(LIBRARY_BGM_DIR.glob(ext)):
                    self.bgm_combo.addItem(f"[Thư viện] {f.name}", str(f))

        # Scan B6 audio library BGM tracks if present
        b6_audio = STICKMAN_ENGINE_DIR / "skills" / "directing-stickman-videos" / "assets" / "b-audio-library" / "audio"
        if b6_audio.exists():
            count = 0
            for f in sorted(b6_audio.rglob("*.mp3")):
                if "bgm" in str(f).lower() or "music" in str(f).lower() or "bed" in str(f).lower():
                    self.bgm_combo.addItem(f"[Kho B6] {f.name}", str(f))
                    count += 1
                    if count >= 40:
                        break

    def _pick_video(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn video đầu vào", "", "Video (*.mp4 *.mov *.mkv *.webm)"
        )
        if path:
            self.video_edit.setText(path)

    def _pick_srt(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn tệp phụ đề", "", "Phụ đề (*.srt *.ass)"
        )
        if path:
            self.srt_edit.setText(path)

    def _pick_bgm(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn nhạc nền không lời", "", "Âm thanh (*.mp3 *.wav *.m4a *.ogg)"
        )
        if path:
            self.bgm_combo.addItem(f"[Đã chọn] {Path(path).name}", path)
            self.bgm_combo.setCurrentIndex(self.bgm_combo.count() - 1)

    def _emit_merge(self) -> None:
        payload = {
            "video_path": self.video_edit.text().strip(),
            "srt_path": self.srt_edit.text().strip(),
            "voice_text": self.voice_text_edit.text().strip(),
            "bgm_path": self.bgm_combo.currentData() or "",
            "bgm_volume_percent": self.vol_slider.value(),
            "tts_provider": self.state.tts_provider,
            "tts_voice": self.state.tts_voice,
            "tts_speed": self.state.tts_speed,
        }
        self.quick_merge_requested.emit(payload)

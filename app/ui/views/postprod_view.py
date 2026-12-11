"""Tab 5: Hậu kỳ nhanh & Thư viện (VieNeu-TTS + BGM Auto-Ducking + SRT + Video/Image Libraries)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.config import LIBRARY_BGM_DIR, REMOTION_ENGINE_DIR, STICKMAN_ENGINE_DIR
from app.ui.state import StudioState
from app.ui.views.library_view import LibraryView


class PostProdView(QWidget):
    """Tab 5 matching HTML mockup: Quick Post-Production panel + Video/Image Libraries."""

    quick_merge_requested = Signal(dict)

    def __init__(self, state: StudioState, parent=None) -> None:
        super().__init__(parent)
        self.state = state

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # ── Top Card: Quick Post-Production ────────────────────────────────
        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(16, 14, 16, 14)
        c_lay.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("Hậu kỳ nhanh: Bộ Giọng Việt Offline (VieNeu) · Nhạc Không Lời · Phụ Đề SRT")
        title.setObjectName("SectionTitle")
        hdr.addWidget(title)
        hdr.addStretch()

        self.btn_merge = QPushButton("✨ Ghép Giọng + Nhạc + Phụ đề vào Video")
        self.btn_merge.setObjectName("OrangeBtn")
        self.btn_merge.clicked.connect(self._emit_merge)
        hdr.addWidget(self.btn_merge)
        c_lay.addLayout(hdr)

        # Video + SRT input row
        f_row = QHBoxLayout()
        self.video_edit = QLineEdit()
        self.video_edit.setPlaceholderText("Chọn video có sẵn (.mp4)...")
        f_row.addWidget(self.video_edit, 2)
        btn_v = QPushButton("Chọn Video...")
        btn_v.clicked.connect(self._pick_video)
        f_row.addWidget(btn_v)

        self.srt_edit = QLineEdit()
        self.srt_edit.setPlaceholderText("Chọn tệp phụ đề (.srt / .ass) — tùy chọn...")
        f_row.addWidget(self.srt_edit, 1)
        btn_s = QPushButton("Chọn SRT...")
        btn_s.clicked.connect(self._pick_srt)
        f_row.addWidget(btn_s)
        c_lay.addLayout(f_row)

        # 2-column subcards: Voice Offline (Orange tint) & BGM Auto-Ducking (Slate)
        cols = QHBoxLayout()
        cols.setSpacing(12)

        # Left subcard: VieNeu-TTS Offline
        v_card = QFrame()
        v_card.setObjectName("AmberCard")
        vc_lay = QVBoxLayout(v_card)
        vc_lay.setContentsMargins(12, 10, 12, 10)
        vc_t = QLabel("Bộ Giọng Đọc Tiếng Việt Offline (VieNeu-TTS v3 Turbo)")
        vc_t.setStyleSheet("font-weight: 700; color: #9a3412; font-size: 12px; background: transparent;")
        vc_lay.addWidget(vc_t)

        v_ctrl = QHBoxLayout()
        self.voice_combo = QComboBox()
        for v in state.get_voices_for_provider("vieneu"):
            self.voice_combo.addItem(v["name"], v["id"])
        v_ctrl.addWidget(self.voice_combo, 1)
        v_ctrl.addWidget(QLabel("Tốc độ:"))
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.5, 2.0)
        self.speed_spin.setSingleStep(0.05)
        self.speed_spin.setValue(state.tts_speed)
        self.speed_spin.setSuffix("×")
        self.speed_spin.setFixedWidth(74)
        v_ctrl.addWidget(self.speed_spin)
        vc_lay.addLayout(v_ctrl)

        self.voice_text_edit = QLineEdit()
        self.voice_text_edit.setPlaceholderText("Nhập lời đọc mới (hoặc để trống để giữ tiếng gốc của video)...")
        vc_lay.addWidget(self.voice_text_edit)
        cols.addWidget(v_card, 1)

        # Right subcard: BGM Auto-Ducking
        b_card = QFrame()
        b_card.setObjectName("SubCard")
        bc_lay = QVBoxLayout(b_card)
        bc_lay.setContentsMargins(12, 10, 12, 10)
        bc_t = QLabel("Kho Nhạc Nền Không Lời (Auto-Ducking)")
        bc_t.setStyleSheet("font-weight: 700; color: #1e293b; font-size: 12px; background: transparent;")
        bc_lay.addWidget(bc_t)

        b_ctrl = QHBoxLayout()
        self.bgm_combo = QComboBox()
        b_ctrl.addWidget(self.bgm_combo, 1)
        btn_b = QPushButton("Nạp nhạc...")
        btn_b.clicked.connect(self._pick_bgm)
        b_ctrl.addWidget(btn_b)
        bc_lay.addLayout(b_ctrl)

        vol_row = QHBoxLayout()
        vol_row.addWidget(QLabel("Âm lượng nhạc nền:"))
        self.vol_slider = QSlider(Qt.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(int(state.db.get_setting("bgm_volume_percent", "20")))
        vol_row.addWidget(self.vol_slider, 1)
        self.vol_lbl = QLabel(f"{self.vol_slider.value()}%")
        self.vol_lbl.setStyleSheet("font-weight: 700; color: #334155; background: transparent;")
        self.vol_slider.valueChanged.connect(lambda v: self.vol_lbl.setText(f"{v}%"))
        vol_row.addWidget(self.vol_lbl)
        bc_lay.addLayout(vol_row)
        cols.addWidget(b_card, 1)

        c_lay.addLayout(cols)
        root.addWidget(card)

        # ── Bottom Libraries Tabs (Thư viện Video & Thư viện Hình ảnh) ─────
        self.lib_tabs = QTabWidget()
        self.video_lib = LibraryView(state, "video")
        self.image_lib = LibraryView(state, "image")
        self.lib_tabs.addTab(self.video_lib, "Thư viện Video (app/data)")
        self.lib_tabs.addTab(self.image_lib, "Thư viện Hình ảnh (app/data)")
        root.addWidget(self.lib_tabs, 1)

        self.refresh_bgm_list()

    def refresh_bgm_list(self) -> None:
        self.bgm_combo.clear()
        self.bgm_combo.addItem("— Không chèn nhạc nền —", "")
        if LIBRARY_BGM_DIR.exists():
            for ext in ("*.mp3", "*.wav", "*.m4a"):
                for f in sorted(LIBRARY_BGM_DIR.glob(ext)):
                    self.bgm_combo.addItem(f"[Thư viện] {f.name}", str(f))
        remotion_audio = REMOTION_ENGINE_DIR / "public" / "audio"
        if remotion_audio.exists():
            for f in sorted(remotion_audio.glob("*.wav")):
                if "bgm" in f.stem.lower():
                    self.bgm_combo.addItem(f"[Remotion 3D] {f.name}", str(f))
        b6_audio = STICKMAN_ENGINE_DIR / "skills" / "directing-stickman-videos" / "assets" / "b-audio-library" / "audio"
        if b6_audio.exists():
            cnt = 0
            for f in sorted(b6_audio.rglob("*.mp3")):
                if any(k in str(f).lower() for k in ("bgm", "music", "bed")):
                    self.bgm_combo.addItem(f"{f.name} (B6 Library)", str(f))
                    cnt += 1
                    if cnt >= 40:
                        break

    def _pick_video(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, "Chọn video", "", "Video (*.mp4 *.mov *.mkv *.webm)")
        if p:
            self.video_edit.setText(p)

    def _pick_srt(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, "Chọn phụ đề", "", "Phụ đề (*.srt *.ass)")
        if p:
            self.srt_edit.setText(p)

    def _pick_bgm(self) -> None:
        p, _ = QFileDialog.getOpenFileName(self, "Chọn nhạc nền", "", "Âm thanh (*.mp3 *.wav *.m4a *.ogg)")
        if p:
            self.bgm_combo.addItem(f"[Đã chọn] {Path(p).name}", p)
            self.bgm_combo.setCurrentIndex(self.bgm_combo.count() - 1)

    def _emit_merge(self) -> None:
        self.quick_merge_requested.emit(
            {
                "video_path": self.video_edit.text().strip(),
                "srt_path": self.srt_edit.text().strip(),
                "voice_text": self.voice_text_edit.text().strip(),
                "bgm_path": self.bgm_combo.currentData() or "",
                "bgm_volume_percent": self.vol_slider.value(),
                "tts_provider": "vieneu",
                "tts_voice": self.voice_combo.currentData() or self.state.tts_voice,
                "tts_speed": self.speed_spin.value(),
            }
        )

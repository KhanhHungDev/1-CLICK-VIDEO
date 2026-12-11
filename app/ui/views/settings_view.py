"""Tab 7: Cài đặt & Bảo mật (Windows DPAPI API Keys, app/data Path, Timeouts & Concurrency)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.config import DATA_DIR, HF_CACHE_DIR, REMOTION_ENGINE_DIR
from app.core.security import mask_secret
from app.ui.state import StudioState


class SettingsView(QWidget):
    """Tab 7 matching HTML mockup: DPAPI API Key inputs, storage path, timeouts, and thread limits."""

    test_gemini_requested = Signal(str)  # api_key (or empty to use stored)

    def __init__(self, state: StudioState, parent=None) -> None:
        super().__init__(parent)
        self.state = state

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setAlignment(Qt.AlignTop)

        card = QFrame()
        card.setObjectName("Card")
        card.setMaximumWidth(780)
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(20, 16, 20, 16)
        c_lay.setSpacing(14)

        title = QLabel("Cài đặt API Key (Bảo mật Windows DPAPI) & Lưu trữ")
        title.setObjectName("SectionTitle")
        c_lay.addWidget(title)

        # Gemini API Key
        g_lbl = QLabel(
            f"<b>Gemini API Key</b> <span style='color:#059669;'>(Mã hóa DPAPI · Hiện tại: {mask_secret(state.db.get_secret('gemini_api_key'))})</span>"
        )
        g_lbl.setStyleSheet("background: transparent;")
        c_lay.addWidget(g_lbl)
        self.g_lbl = g_lbl

        g_row = QHBoxLayout()
        self.gemini_key_edit = QLineEdit()
        self.gemini_key_edit.setEchoMode(QLineEdit.Password)
        self.gemini_key_edit.setPlaceholderText("Nhập Gemini API Key mới (để trống để giữ khóa đang lưu)...")
        g_row.addWidget(self.gemini_key_edit, 1)
        self.btn_test_gemini = QPushButton("Kiểm tra & Tải model")
        self.btn_test_gemini.setObjectName("PrimaryBtn")
        self.btn_test_gemini.clicked.connect(self._on_test_gemini)
        g_row.addWidget(self.btn_test_gemini)
        c_lay.addLayout(g_row)

        # OpenAI API Key
        o_lbl = QLabel(
            f"<b>OpenAI API Key (Tùy chọn)</b> <span style='color:#059669;'>(Mã hóa DPAPI · Hiện tại: {mask_secret(state.db.get_secret('openai_api_key'))})</span>"
        )
        o_lbl.setStyleSheet("background: transparent;")
        c_lay.addWidget(o_lbl)
        self.o_lbl = o_lbl

        self.openai_key_edit = QLineEdit()
        self.openai_key_edit.setEchoMode(QLineEdit.Password)
        self.openai_key_edit.setPlaceholderText("Nhập OpenAI API Key nếu muốn dùng thêm OpenAI...")
        c_lay.addWidget(self.openai_key_edit)

        # Storage paths (locked to drive E)
        p_lbl = QLabel("<b>Thư mục dữ liệu dự án (app/data — loại trừ khi xuất ZIP bàn giao)</b>")
        p_lbl.setStyleSheet("background: transparent;")
        c_lay.addWidget(p_lbl)
        path_edit = QLineEdit(str(DATA_DIR))
        path_edit.setReadOnly(True)
        path_edit.setStyleSheet("background-color: #f8fafc; color: #475569;")
        c_lay.addWidget(path_edit)

        cache_lbl = QLabel(f"Kho lưu Model AI (VieNeu-TTS / WhisperX trên ổ E): {HF_CACHE_DIR}")
        cache_lbl.setObjectName("MutedText")
        c_lay.addWidget(cache_lbl)

        remotion_lbl = QLabel(f"Engine 3D Remotion + Three.js: {REMOTION_ENGINE_DIR}")
        remotion_lbl.setObjectName("MutedText")
        c_lay.addWidget(remotion_lbl)

        # Voice / Subtitle / Remotion 3D Settings (synced with StudioState)
        self.strict_voice_chk = QCheckBox(
            "VieNeu nghiêm ngặt (không tự chuyển sang Edge-TTS nếu lỗi giọng)"
        )
        self.strict_voice_chk.setChecked(state.tts_strict_no_fallback)
        c_lay.addWidget(self.strict_voice_chk)

        self.offline_hf_chk = QCheckBox(
            "Ưu tiên chạy Offline từ Cache cục bộ (HF_HUB_OFFLINE=1)"
        )
        self.offline_hf_chk.setChecked(state.hf_offline_mode)
        c_lay.addWidget(self.offline_hf_chk)

        # Numeric grid: Timeout + Concurrency + Subtitle words
        grid = QGridLayout()
        grid.setSpacing(10)
        grid.addWidget(QLabel("Giới hạn chờ tạo hình (phút)"), 0, 0)
        grid.addWidget(QLabel("Luồng Render FFmpeg / B6 tối đa"), 0, 1)
        grid.addWidget(QLabel("Luồng API Gemini"), 0, 2)
        grid.addWidget(QLabel("Số từ / nhịp phụ đề Shorts"), 0, 3)

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(1, 15)
        self.timeout_spin.setValue(int(state.db.get_setting("image_timeout_minutes", "4")))
        grid.addWidget(self.timeout_spin, 1, 0)

        self.render_threads_spin = QSpinBox()
        self.render_threads_spin.setRange(1, 4)
        self.render_threads_spin.setValue(int(state.db.get_setting("max_render_threads", "1")))
        grid.addWidget(self.render_threads_spin, 1, 1)

        self.api_threads_spin = QSpinBox()
        self.api_threads_spin.setRange(1, 10)
        self.api_threads_spin.setValue(int(state.db.get_setting("max_api_threads", "5")))
        grid.addWidget(self.api_threads_spin, 1, 2)

        self.sub_words_spin = QSpinBox()
        self.sub_words_spin.setRange(1, 6)
        self.sub_words_spin.setValue(state.subtitle_words_per_chunk)
        self.sub_words_spin.setToolTip("Chuẩn RicksClips Shorts: 1–2 từ mỗi nhịp; mặc định chuẩn: 5 từ")
        grid.addWidget(self.sub_words_spin, 1, 3)
        c_lay.addLayout(grid)

        state.voice_policy_changed.connect(self._sync_voice_policy)
        state.subtitle_policy_changed.connect(self._sync_sub_policy)

        save_row = QHBoxLayout()
        save_row.addStretch()
        self.btn_save = QPushButton("Lưu cài đặt & Mã hóa DPAPI")
        self.btn_save.setObjectName("OrangeBtn")
        self.btn_save.clicked.connect(self._save)
        save_row.addWidget(self.btn_save)
        c_lay.addLayout(save_row)

        root.addWidget(card)

    def _save(self) -> None:
        gk = self.gemini_key_edit.text().strip()
        if gk:
            self.state.db.set_secret("gemini_api_key", gk)
            self.gemini_key_edit.clear()
            self.g_lbl.setText(
                f"<b>Gemini API Key</b> <span style='color:#059669;'>(Mã hóa DPAPI · Hiện tại: {mask_secret(gk)})</span>"
            )
        ok = self.openai_key_edit.text().strip()
        if ok:
            self.state.db.set_secret("openai_api_key", ok)
            self.openai_key_edit.clear()
            self.o_lbl.setText(
                f"<b>OpenAI API Key (Tùy chọn)</b> <span style='color:#059669;'>(Mã hóa DPAPI · Hiện tại: {mask_secret(ok)})</span>"
            )
        self.state.db.set_setting("image_timeout_minutes", str(self.timeout_spin.value()))
        self.state.db.set_setting("max_render_threads", str(self.render_threads_spin.value()))
        self.state.db.set_setting("max_api_threads", str(self.api_threads_spin.value()))
        self.state.set_voice_policy(self.strict_voice_chk.isChecked(), self.offline_hf_chk.isChecked(), persist=True)
        self.state.set_subtitle_words_per_chunk(self.sub_words_spin.value(), persist=True)
        self.state.status_message.emit("info", "Đã lưu cấu hình và mã hóa khóa API an toàn bằng Windows DPAPI.")

    def _sync_voice_policy(self, strict: bool, offline: bool) -> None:
        self.strict_voice_chk.setChecked(strict)
        self.offline_hf_chk.setChecked(offline)

    def _sync_sub_policy(self, count: int) -> None:
        self.sub_words_spin.setValue(count)

    def _on_test_gemini(self) -> None:
        gk = self.gemini_key_edit.text().strip()
        if gk:
            self.state.db.set_secret("gemini_api_key", gk)
            self.gemini_key_edit.clear()
            self.g_lbl.setText(
                f"<b>Gemini API Key</b> <span style='color:#059669;'>(Mã hóa DPAPI · Hiện tại: {mask_secret(gk)})</span>"
            )
        self.test_gemini_requested.emit(gk or self.state.db.get_secret("gemini_api_key"))

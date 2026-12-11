"""Quick inline selector for Voice (with Preview) & Gemini Script Model.

Synced across New Video, Script Editing, Script Rewrite, and Project Preview screens.
Can change voice and preview the active scene narration even while AI is generating.
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
)

from app.config import TTS_PROVIDERS
from app.ui.state import StudioState


class QuickVoiceModelBar(QFrame):
    """Inline synchronized bar: Giọng đọc · Nghe thử + Model Gemini viết lời."""

    def __init__(
        self,
        state: StudioState,
        sample_text_getter: Callable[[], str] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self._sample_text_getter = sample_text_getter
        self._syncing = False

        self.setObjectName("Card")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(8)

        layout.addWidget(QLabel("Giọng đọc:"))

        self.provider_combo = QComboBox()
        for p in TTS_PROVIDERS:
            self.provider_combo.addItem(p["name"], p["id"])
        self.provider_combo.setMinimumWidth(160)
        layout.addWidget(self.provider_combo)

        self.voice_combo = QComboBox()
        self.voice_combo.setMinimumWidth(160)
        layout.addWidget(self.voice_combo)

        layout.addWidget(QLabel("Tốc độ:"))
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.5, 2.0)
        self.speed_spin.setSingleStep(0.05)
        self.speed_spin.setSuffix("x")
        self.speed_spin.setFixedWidth(74)
        layout.addWidget(self.speed_spin)

        self.preview_btn = QPushButton("Nghe thử")
        self.preview_btn.setToolTip("Nghe thử bằng đúng lời thoại cảnh đang chọn (đổi giọng được ngay cả khi AI đang chạy)")
        layout.addWidget(self.preview_btn)

        layout.addSpacing(12)
        layout.addWidget(QLabel("Model Gemini viết lời:"))

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setMinimumWidth(180)
        layout.addWidget(self.model_combo, 1)

        # Connect local signals
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        self.voice_combo.currentIndexChanged.connect(self._on_voice_or_speed_changed)
        self.speed_spin.valueChanged.connect(self._on_voice_or_speed_changed)
        self.preview_btn.clicked.connect(self._on_preview_clicked)
        self.model_combo.currentTextChanged.connect(self._on_model_changed)

        # Subscribe to global StudioState
        self.state.voice_changed.connect(self._sync_from_state_voice)
        self.state.gemini_models_changed.connect(self._sync_from_state_models)

        self._sync_from_state_voice(state.tts_provider, state.tts_voice, state.tts_speed)
        self._sync_from_state_models(state.gemini_models, state.gemini_text_model)

    def _populate_voices(self, provider: str, selected_voice: str) -> None:
        self.voice_combo.blockSignals(True)
        self.voice_combo.clear()
        voices = self.state.get_voices_for_provider(provider)
        target_idx = 0
        for idx, v in enumerate(voices):
            self.voice_combo.addItem(v["name"], v["id"])
            if v["id"] == selected_voice:
                target_idx = idx
        self.voice_combo.setCurrentIndex(target_idx)
        self.voice_combo.blockSignals(False)

    def _sync_from_state_voice(self, provider: str, voice_id: str, speed: float) -> None:
        self._syncing = True
        try:
            idx = self.provider_combo.findData(provider)
            if idx >= 0:
                self.provider_combo.setCurrentIndex(idx)
            self._populate_voices(provider, voice_id)
            self.speed_spin.setValue(speed)
        finally:
            self._syncing = False

    def _sync_from_state_models(self, models: list[str], selected: str) -> None:
        self._syncing = True
        try:
            self.model_combo.blockSignals(True)
            self.model_combo.clear()
            for m in models:
                self.model_combo.addItem(m)
            if selected:
                idx = self.model_combo.findText(selected)
                if idx >= 0:
                    self.model_combo.setCurrentIndex(idx)
                else:
                    self.model_combo.setEditText(selected)
            self.model_combo.blockSignals(False)
        finally:
            self._syncing = False

    def _on_provider_changed(self) -> None:
        if self._syncing:
            return
        provider = self.provider_combo.currentData()
        voices = self.state.get_voices_for_provider(provider)
        first_voice = voices[0]["id"] if voices else ""
        self._populate_voices(provider, first_voice)
        self.state.set_voice(provider, first_voice, self.speed_spin.value(), persist=True)

    def _on_voice_or_speed_changed(self) -> None:
        if self._syncing:
            return
        provider = self.provider_combo.currentData()
        voice_id = self.voice_combo.currentData() or ""
        self.state.set_voice(provider, voice_id, self.speed_spin.value(), persist=True)

    def _on_model_changed(self, text: str) -> None:
        if self._syncing:
            return
        text = text.strip()
        if text:
            self.state.set_gemini_text_model(text, persist=True)

    def _on_preview_clicked(self) -> None:
        sample = ""
        if self._sample_text_getter:
            try:
                sample = (self._sample_text_getter() or "").strip()
            except Exception:
                sample = ""
        if not sample:
            sample = "Xin chào! Đây là giọng đọc thử của 1 CLICK VIDEO Studio."
        self.state.preview_voice_requested.emit(
            self.state.tts_provider,
            self.state.tts_voice,
            self.state.tts_speed,
            sample,
        )

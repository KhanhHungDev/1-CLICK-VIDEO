"""Top Bar configuration dialogs: Voice (VieNeu-TTS/Edge + Cloning), Gemini API, OpenAI API."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.config import TTS_PROVIDERS
from app.core.security import mask_secret
from app.ui.state import StudioState


class VoiceSettingsDialog(QDialog):
    """Dialog for selecting VieNeu-TTS / Edge voice, speed, cloning (3-5s sample), preview, and saving default."""

    def __init__(self, state: StudioState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.setWindowTitle("Cấu hình Giọng đọc (VieNeu-TTS v3 Turbo & Microsoft Edge)")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.provider_combo = QComboBox()
        for p in TTS_PROVIDERS:
            self.provider_combo.addItem(p["name"], p["id"])
        idx = self.provider_combo.findData(state.tts_provider)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        form.addRow("Nhà cung cấp:", self.provider_combo)

        self.voice_combo = QComboBox()
        form.addRow("Giọng đọc:", self.voice_combo)

        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.5, 2.0)
        self.speed_spin.setSingleStep(0.05)
        self.speed_spin.setSuffix("x")
        self.speed_spin.setValue(state.tts_speed)
        form.addRow("Tốc độ đọc:", self.speed_spin)

        self.sample_edit = QLineEdit("Xin chào! Đây là giọng đọc thử của 1 CLICK VIDEO Studio.")
        form.addRow("Câu nghe thử:", self.sample_edit)

        self.strict_chk = QCheckBox("Chế độ VieNeu nghiêm ngặt (không tự đổi sang Edge-TTS nếu lỗi)")
        self.strict_chk.setChecked(state.tts_strict_no_fallback)
        form.addRow("", self.strict_chk)

        self.offline_chk = QCheckBox("Ưu tiên Cache Offline trên máy (HF_HUB_OFFLINE)")
        self.offline_chk.setChecked(state.hf_offline_mode)
        form.addRow("", self.offline_chk)
        layout.addLayout(form)

        # Voice cloning box (VieNeu-TTS 3-5s sample)
        clone_box = QGroupBox("Nhân bản giọng VieNeu-TTS (mẫu 3–5 giây)")
        clone_form = QFormLayout(clone_box)
        self.clone_name_edit = QLineEdit()
        self.clone_name_edit.setPlaceholderText("VD: Giọng Kể Chuyện Kênh A")
        clone_form.addRow("Tên giọng mới:", self.clone_name_edit)

        ref_row = QHBoxLayout()
        self.clone_audio_edit = QLineEdit()
        self.clone_audio_edit.setPlaceholderText("Chọn file mẫu WAV/MP3 (3–5 giây rõ lời)...")
        btn_pick = QPushButton("Chọn file...")
        btn_pick.clicked.connect(self._pick_clone_audio)
        ref_row.addWidget(self.clone_audio_edit, 1)
        ref_row.addWidget(btn_pick)
        clone_form.addRow("File mẫu 3–5s:", ref_row)

        self.clone_text_edit = QLineEdit()
        self.clone_text_edit.setPlaceholderText("Nhập chính xác nội dung câu nói trong file mẫu 3–5s...")
        clone_form.addRow("Nội dung file mẫu:", self.clone_text_edit)

        btn_add_clone = QPushButton("Lưu giọng nhân bản vào danh sách")
        btn_add_clone.clicked.connect(self._save_cloned_voice)
        clone_form.addRow("", btn_add_clone)
        layout.addWidget(clone_box)

        # Bottom action buttons
        btn_row = QHBoxLayout()
        self.preview_btn = QPushButton("Nghe thử")
        self.preview_btn.clicked.connect(self._on_preview)
        btn_row.addWidget(self.preview_btn)
        btn_row.addStretch()

        self.save_btn = QPushButton("Lưu giọng đọc làm mặc định")
        self.save_btn.setObjectName("PrimaryBtn")
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self.save_btn)

        close_btn = QPushButton("Đóng")
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self.provider_combo.currentIndexChanged.connect(self._reload_voices)
        self._reload_voices()

    def _reload_voices(self) -> None:
        provider = self.provider_combo.currentData()
        self.voice_combo.clear()
        voices = self.state.get_voices_for_provider(provider)
        sel = 0
        for i, v in enumerate(voices):
            self.voice_combo.addItem(v["name"], v["id"])
            if v["id"] == self.state.tts_voice:
                sel = i
        self.voice_combo.setCurrentIndex(sel)

    def _pick_clone_audio(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn file mẫu giọng (3–5 giây)", "", "Âm thanh (*.wav *.mp3 *.m4a)"
        )
        if path:
            self.clone_audio_edit.setText(path)

    def _save_cloned_voice(self) -> None:
        name = self.clone_name_edit.text().strip()
        audio_path = self.clone_audio_edit.text().strip()
        ref_text = self.clone_text_edit.text().strip()
        if not name or not audio_path:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập tên giọng và chọn file mẫu 3–5 giây.")
            return
        voice_id = f"clone:{name}"
        self.state.db.add_voice_profile(
            name=name,
            provider="vieneu",
            voice_id=voice_id,
            ref_audio_path=audio_path,
            ref_text=ref_text,
            speed=self.speed_spin.value(),
        )
        self.clone_name_edit.clear()
        self.clone_audio_edit.clear()
        self.clone_text_edit.clear()
        self._reload_voices()
        idx = self.voice_combo.findData(voice_id)
        if idx >= 0:
            self.voice_combo.setCurrentIndex(idx)
        QMessageBox.information(self, "Đã lưu", f"Đã thêm giọng nhân bản '{name}' cho VieNeu-TTS.")

    def _on_preview(self) -> None:
        provider = self.provider_combo.currentData()
        voice_id = self.voice_combo.currentData() or ""
        speed = self.speed_spin.value()
        sample = self.sample_edit.text().strip() or "Xin chào từ 1 CLICK VIDEO Studio."
        self.state.set_voice_policy(self.strict_chk.isChecked(), self.offline_chk.isChecked(), persist=True)
        self.state.preview_voice_requested.emit(provider, voice_id, speed, sample)

    def _on_save(self) -> None:
        provider = self.provider_combo.currentData()
        voice_id = self.voice_combo.currentData() or ""
        speed = self.speed_spin.value()
        self.state.set_voice_policy(self.strict_chk.isChecked(), self.offline_chk.isChecked(), persist=True)
        self.state.set_voice(provider, voice_id, speed, persist=True)
        self.accept()


class ProviderModelDialog(QDialog):
    """Dialog for Gemini or OpenAI: DPAPI API key, live async model fetch, manual entry, preserve selection."""

    def __init__(self, state: StudioState, provider: str, fetch_models_fn, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.provider = provider  # "gemini" | "openai"
        self.fetch_models_fn = fetch_models_fn

        title = "Cấu hình Google Gemini API" if provider == "gemini" else "Cấu hình OpenAI API (Tùy chọn)"
        self.setWindowTitle(title)
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)

        secret_key = "gemini_api_key" if provider == "gemini" else "openai_api_key"
        existing_key = state.db.get_secret(secret_key)

        info_lbl = QLabel(
            "Khóa API được mã hóa bằng Windows DPAPI theo đúng tài khoản Windows hiện tại. "
            "Không bao giờ ghi ra nhật ký hoặc hiển thị công khai."
        )
        info_lbl.setWordWrap(True)
        info_lbl.setStyleSheet("color: #64748b;")
        layout.addWidget(info_lbl)

        form = QFormLayout()
        self.key_status_lbl = QLabel(f"Trạng thái khóa đã lưu: {mask_secret(existing_key)}")
        form.addRow("", self.key_status_lbl)

        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setPlaceholderText("Dán API Key mới (sẽ tự động tải danh sách model)...")
        form.addRow("API Key:", self.api_key_edit)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(False)
        form.addRow("Model viết lời (từ tài khoản):", self.model_combo)

        self.manual_model_edit = QLineEdit()
        self.manual_model_edit.setPlaceholderText("Hoặc nhập tên model thủ công (VD: gemini-3.5-flash)...")
        form.addRow("Nhập tên model thủ công:", self.manual_model_edit)

        if provider == "gemini":
            self.image_model_combo = QComboBox()
            self.image_model_combo.setEditable(True)
            self.image_model_combo.addItem(state.gemini_image_model)
            form.addRow("Model tạo ảnh Gemini:", self.image_model_combo)
            self.veo_model_edit = QLineEdit(state.gemini_veo_model)
            form.addRow("Model tạo video Hook (Veo):", self.veo_model_edit)

        layout.addLayout(form)

        self.status_lbl = QLabel("")
        self.status_lbl.setWordWrap(True)
        layout.addWidget(self.status_lbl)

        btn_row = QHBoxLayout()
        self.test_btn = QPushButton("Kiểm tra kết nối và tải lại")
        self.test_btn.clicked.connect(self._test_and_reload)
        btn_row.addWidget(self.test_btn)
        btn_row.addStretch()

        self.save_btn = QPushButton("Lưu cấu hình")
        self.save_btn.setObjectName("PrimaryBtn")
        self.save_btn.clicked.connect(self._save)
        btn_row.addWidget(self.save_btn)

        close_btn = QPushButton("Đóng")
        close_btn.clicked.connect(self.reject)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        models = state.gemini_models if provider == "gemini" else state.openai_models
        selected = state.gemini_text_model if provider == "gemini" else state.openai_text_model
        self._populate_models(models, selected)

        # Auto-fetch models when user finishes pasting a key or when dialog opens with saved key
        self.api_key_edit.editingFinished.connect(self._auto_fetch_if_typed)
        if existing_key:
            from PySide6.QtCore import QTimer

            QTimer.singleShot(150, self._test_and_reload)

    def _auto_fetch_if_typed(self) -> None:
        if len(self.api_key_edit.text().strip()) >= 15:
            self._test_and_reload()

    def _populate_models(self, models: list[str], preserve_selection: str) -> None:
        text_models = [m for m in models if "image" not in m.lower() and "banana" not in m.lower() and "veo" not in m.lower()]
        img_models = [m for m in models if any(k in m.lower() for k in ("image", "banana", "imagen"))]
        if not text_models:
            text_models = list(models)

        self.model_combo.clear()
        merged = list(dict.fromkeys(text_models))
        if preserve_selection and preserve_selection not in merged:
            merged.insert(0, preserve_selection)
        for m in merged:
            self.model_combo.addItem(m)
        idx = self.model_combo.findText(preserve_selection)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)

        if self.provider == "gemini" and hasattr(self, "image_model_combo"):
            cur_img = self.image_model_combo.currentText().strip() or self.state.gemini_image_model
            self.image_model_combo.clear()
            merged_img = list(dict.fromkeys(([cur_img] if cur_img else []) + img_models))
            for m in merged_img:
                self.image_model_combo.addItem(m)
            i_idx = self.image_model_combo.findText(cur_img)
            if i_idx >= 0:
                self.image_model_combo.setCurrentIndex(i_idx)

    def _current_key_for_test(self) -> str:
        typed = self.api_key_edit.text().strip()
        if typed:
            return typed
        secret_key = "gemini_api_key" if self.provider == "gemini" else "openai_api_key"
        return self.state.db.get_secret(secret_key)

    def _test_and_reload(self) -> None:
        api_key = self._current_key_for_test()
        if not api_key:
            self.status_lbl.setStyleSheet("color: #b91c1c;")
            self.status_lbl.setText("Vui lòng nhập API Key trước khi kiểm tra kết nối.")
            return

        current_choice = self.manual_model_edit.text().strip() or self.model_combo.currentText().strip()
        self.test_btn.setEnabled(False)
        self.status_lbl.setStyleSheet("color: #1d4ed8;")
        self.status_lbl.setText("Đang kiểm tra kết nối và tải danh sách model từ tài khoản...")

        import threading
        from PySide6.QtCore import QTimer

        def _worker() -> None:
            try:
                models = self.fetch_models_fn(api_key)
                if not models:
                    raise RuntimeError("Không nhận được danh sách model nào từ API.")
                QTimer.singleShot(0, self, lambda m=models: self._on_fetch_ok(m, current_choice))
            except Exception as exc:
                QTimer.singleShot(0, self, lambda e=str(exc): self._on_fetch_err(e))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_fetch_ok(self, models: list[str], current_choice: str) -> None:
        if self.provider == "gemini":
            self.state.update_gemini_model_list(models)
        else:
            self.state.update_openai_model_list(models)
        self._populate_models(models, current_choice)
        self.status_lbl.setStyleSheet("color: #047857; font-weight: 600;")
        self.status_lbl.setText(
            f"Kết nối thành công! Đã tự động nạp {len(models)} model từ tài khoản và giữ nguyên lựa chọn '{current_choice}'."
        )
        self.test_btn.setEnabled(True)

    def _on_fetch_err(self, err: str) -> None:
        self.status_lbl.setStyleSheet("color: #b91c1c;")
        self.status_lbl.setText(f"Lỗi kết nối ({self.provider.upper()}): {err}")
        self.test_btn.setEnabled(True)

    def _save(self) -> None:
        secret_key = "gemini_api_key" if self.provider == "gemini" else "openai_api_key"
        typed_key = self.api_key_edit.text().strip()
        if typed_key:
            self.state.db.set_secret(secret_key, typed_key)

        chosen_model = self.manual_model_edit.text().strip() or self.model_combo.currentText().strip()
        if self.provider == "gemini":
            if chosen_model:
                self.state.set_gemini_text_model(chosen_model, persist=True)
            img_m = self.image_model_combo.currentText().strip()
            veo_m = self.veo_model_edit.text().strip()
            if img_m:
                self.state.gemini_image_model = img_m
                self.state.db.set_setting("gemini_image_model", img_m)
            if veo_m:
                self.state.gemini_veo_model = veo_m
                self.state.db.set_setting("gemini_veo_model", veo_m)
        else:
            if chosen_model:
                self.state.set_openai_text_model(chosen_model, persist=True)

        self.accept()

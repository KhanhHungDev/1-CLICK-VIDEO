"""Tab 2: Duyệt mẫu 1 cảnh & Khóa giọng đọc (matching HTML mockup 2-column layout)."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import ASPECT_RATIOS, DURATIONS, STYLE_PRESETS
from app.ui.state import StudioState


class ShortStudioView(QWidget):
    """Tab 2: Script authoring, 1-scene sample preview, Voice Locking, B6 art/SFX guidance."""

    generate_script_requested = Signal(int)         # project_id
    rewrite_scene_requested = Signal(int, int, str) # project_id, scene_id, instruction
    generate_visuals_requested = Signal(int)        # project_id
    render_sample_requested = Signal(int, int)      # project_id, scene_id
    stop_ai_requested = Signal()
    stop_sample_requested = Signal()
    go_export_requested = Signal(int)               # project_id

    def __init__(self, state: StudioState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.current_project_id: int | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(16, 14, 16, 14)
        c_lay.setSpacing(12)

        # Header row
        hdr = QHBoxLayout()
        h_left = QVBoxLayout()
        title = QLabel("Duyệt mẫu 1 cảnh & Khóa giọng đọc")
        title.setObjectName("SectionTitle")
        h_left.addWidget(title)
        sub = QLabel(
            "Kiểm tra MP4 mẫu + SRT trước khi dựng toàn bộ video. Khi đã khóa, đổi hình/tỉ lệ khung vẫn dùng lại bản thu cũ."
        )
        sub.setObjectName("MutedText")
        h_left.addWidget(sub)
        hdr.addLayout(h_left)
        hdr.addStretch()

        self.btn_render_sample = QPushButton("🎬 Dựng 1 cảnh mẫu")
        self.btn_render_sample.setObjectName("PrimaryBtn")
        self.btn_render_sample.clicked.connect(self._on_render_sample)
        hdr.addWidget(self.btn_render_sample)

        self.btn_stop_sample = QPushButton("■ Dừng dựng mẫu")
        self.btn_stop_sample.setObjectName("DangerSoftBtn")
        self.btn_stop_sample.clicked.connect(self.stop_sample_requested.emit)
        hdr.addWidget(self.btn_stop_sample)

        self.btn_lock_voice = QPushButton("🔒 Duyệt mẫu và khóa giọng")
        self.btn_lock_voice.setObjectName("SuccessBtn")
        self.btn_lock_voice.clicked.connect(self._on_toggle_lock_voice)
        hdr.addWidget(self.btn_lock_voice)
        c_lay.addLayout(hdr)

        # Project selector + script/visuals buttons
        proj_bar = QHBoxLayout()
        proj_bar.addWidget(QLabel("Dự án:"))
        self.project_combo = QComboBox()
        self.project_combo.setMinimumWidth(240)
        self.project_combo.currentIndexChanged.connect(self._on_project_combo_changed)
        proj_bar.addWidget(self.project_combo)

        self.prompt_edit = QLineEdit()
        self.prompt_edit.setPlaceholderText("Chủ đề / ý tưởng dự án...")
        proj_bar.addWidget(self.prompt_edit, 1)

        self.style_combo = QComboBox()
        for p in STYLE_PRESETS:
            self.style_combo.addItem(p["name"], p["id"])
        self.style_combo.currentIndexChanged.connect(self._update_style_badge)
        proj_bar.addWidget(self.style_combo)

        self.ratio_combo = QComboBox()
        self.ratio_combo.addItems(ASPECT_RATIOS)
        proj_bar.addWidget(self.ratio_combo)

        self.dur_combo = QComboBox()
        self.dur_combo.addItems(DURATIONS)
        self.dur_combo.setCurrentText("60s")
        proj_bar.addWidget(self.dur_combo)

        self.btn_new_proj = QPushButton("+ Dự án mới")
        self.btn_new_proj.clicked.connect(self._create_new_project_inline)
        proj_bar.addWidget(self.btn_new_proj)
        c_lay.addLayout(proj_bar)

        # Error banner (always preserves approved script)
        self.error_banner = QLabel("")
        self.error_banner.setObjectName("BadgeErr")
        self.error_banner.setWordWrap(True)
        self.error_banner.setVisible(False)
        c_lay.addWidget(self.error_banner)

        # 2-Column Body: Left (7/12) Script & B6 Cards | Right (5/12) 9:16 Preview Phone
        body = QHBoxLayout()
        body.setSpacing(16)

        # ── Left Column ────────────────────────────────────────────────────
        left = QVBoxLayout()
        left.setSpacing(10)

        # Inline Quick Model + Voice Preview bar
        qbar = QFrame()
        qbar.setObjectName("SubCard")
        qb_lay = QHBoxLayout(qbar)
        qb_lay.setContentsMargins(10, 6, 10, 6)
        qb_lay.addWidget(QLabel("Model viết lại lời:"))
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setMinimumWidth(155)
        qb_lay.addWidget(self.model_combo)

        self.btn_gen_script = QPushButton("Viết kịch bản (AI)")
        self.btn_gen_script.setObjectName("OrangeBtn")
        self.btn_gen_script.clicked.connect(self._on_gen_script)
        qb_lay.addWidget(self.btn_gen_script)

        self.btn_gen_visuals = QPushButton("Tạo ảnh && Hook")
        self.btn_gen_visuals.clicked.connect(self._on_gen_visuals)
        qb_lay.addWidget(self.btn_gen_visuals)

        self.btn_rewrite = QPushButton("Viết lại lời")
        self.btn_rewrite.clicked.connect(self._on_rewrite_scene)
        qb_lay.addWidget(self.btn_rewrite)

        qb_lay.addStretch()
        self.btn_preview_voice = QPushButton("🔊 Nghe thử cảnh này")
        self.btn_preview_voice.setObjectName("TopVoiceBtn")
        self.btn_preview_voice.setMinimumWidth(145)
        self.btn_preview_voice.clicked.connect(self._on_preview_scene_voice)
        qb_lay.addWidget(self.btn_preview_voice)
        left.addWidget(qbar)

        # Selected scene narration editor + voice lock badge
        nar_hdr = QHBoxLayout()
        self.scene_hdr_lbl = QLabel("Lời thoại cảnh đang chọn:")
        self.scene_hdr_lbl.setStyleSheet("font-weight: 700; color: #334155; background: transparent;")
        nar_hdr.addWidget(self.scene_hdr_lbl)
        nar_hdr.addStretch()
        self.voice_lock_badge = QLabel("Chưa khóa giọng")
        self.voice_lock_badge.setObjectName("BadgeWarn")
        nar_hdr.addWidget(self.voice_lock_badge)
        left.addLayout(nar_hdr)

        self.narration_edit = QPlainTextEdit()
        self.narration_edit.setFixedHeight(74)
        self.narration_edit.setPlaceholderText("Chọn 1 cảnh trong bảng bên dưới để sửa lời thoại tiếng Việt...")
        self.narration_edit.textChanged.connect(self._on_narration_edited)
        left.addWidget(self.narration_edit)

        # B6 Graphics & Auto SFX cards (matching HTML mockup)
        info_row = QHBoxLayout()
        info_row.setSpacing(10)

        art_card = QFrame()
        art_card.setObjectName("AmberCard")
        ac_lay = QVBoxLayout(art_card)
        ac_lay.setContentsMargins(10, 8, 10, 8)
        ac_t = QLabel("Chỉ dẫn đồ họa B6 / Hình ảnh")
        ac_t.setStyleSheet("font-weight: 700; color: #78350f; font-size: 12px; background: transparent;")
        ac_lay.addWidget(ac_t)
        self.visual_hint_lbl = QLabel("Nền giấy ấm #F7F1E3, nhân vật biểu cảm rõ nét trên màn hình nhỏ.")
        self.visual_hint_lbl.setWordWrap(True)
        self.visual_hint_lbl.setStyleSheet("color: #92400e; font-size: 11px; background: transparent;")
        ac_lay.addWidget(self.visual_hint_lbl)
        info_row.addWidget(art_card, 1)

        sfx_card = QFrame()
        sfx_card.setObjectName("IndigoCard")
        sc_lay = QVBoxLayout(sfx_card)
        sc_lay.setContentsMargins(10, 8, 10, 8)
        sc_t = QLabel("Nhịp SFX tự động (b-audio-library 774 tệp)")
        sc_t.setStyleSheet("font-weight: 700; color: #312e81; font-size: 12px; background: transparent;")
        sc_lay.addWidget(sc_t)
        self.sfx_hint_lbl = QLabel("Tự động khớp hiệu ứng âm thanh theo từng cảnh.")
        self.sfx_hint_lbl.setWordWrap(True)
        self.sfx_hint_lbl.setStyleSheet("color: #3730a3; font-size: 11px; background: transparent;")
        sc_lay.addWidget(self.sfx_hint_lbl)
        info_row.addWidget(sfx_card, 1)
        left.addLayout(info_row)

        # Scenes list table
        self.scenes_table = QTableWidget(0, 4)
        self.scenes_table.setHorizontalHeaderLabels(["Cảnh", "Lời thoại", "Gợi ý SFX", "Trạng thái"])
        self.scenes_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.scenes_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.scenes_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.scenes_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.scenes_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.scenes_table.setAlternatingRowColors(True)
        self.scenes_table.verticalHeader().setVisible(False)
        self.scenes_table.itemSelectionChanged.connect(self._on_scene_selected)
        left.addWidget(self.scenes_table, 1)

        body.addLayout(left, 7)

        # ── Right Column: 9:16 B6 Preview Frame ────────────────────────────
        right = QVBoxLayout()
        right.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        right.setSpacing(10)

        phone = QFrame()
        phone.setFixedSize(270, 460)
        phone.setStyleSheet(
            "background-color: #f6efe0; border: 4px solid #1e293b; border-radius: 18px;"
        )
        p_lay = QVBoxLayout(phone)
        p_lay.setContentsMargins(12, 10, 12, 12)

        ph = QHBoxLayout()
        self.prev_badge_lbl = QLabel("B6 PREVIEW · 1080×1920")
        self.prev_badge_lbl.setStyleSheet("font-size: 10px; font-weight: 700; color: #64748b; background: transparent;")
        ph.addWidget(self.prev_badge_lbl)
        ph.addStretch()
        self.prev_dur_lbl = QLabel("00:00")
        self.prev_dur_lbl.setStyleSheet(
            "font-size: 10px; font-weight: 700; color: #ffffff; background: #1e293b; padding: 2px 6px; border-radius: 4px;"
        )
        ph.addWidget(self.prev_dur_lbl)
        p_lay.addLayout(ph)

        self.preview_img_lbl = QLabel("Chọn cảnh hoặc bấm\n'Dựng 1 cảnh mẫu'\nđể xem trước")
        self.preview_img_lbl.setAlignment(Qt.AlignCenter)
        self.preview_img_lbl.setStyleSheet(
            "background-color: #fbf6ea; border: 1px dashed #d6c8ad; border-radius: 10px; color: #64748b; font-size: 12px;"
        )
        p_lay.addWidget(self.preview_img_lbl, 1)

        self.preview_sub_lbl = QLabel("Phụ đề căn từng chữ từ WhisperX sẽ hiển thị tại đây")
        self.preview_sub_lbl.setWordWrap(True)
        self.preview_sub_lbl.setAlignment(Qt.AlignCenter)
        self.preview_sub_lbl.setStyleSheet(
            "background-color: rgba(15, 23, 42, 0.85); color: #ffffff; border-radius: 10px; "
            "padding: 8px; font-size: 12px; font-weight: 700;"
        )
        p_lay.addWidget(self.preview_sub_lbl)
        right.addWidget(phone)

        p_btns = QHBoxLayout()
        self.btn_open_sample_mp4 = QPushButton("▶ Xem MP4 mẫu")
        self.btn_open_sample_mp4.clicked.connect(self._open_sample_mp4)
        p_btns.addWidget(self.btn_open_sample_mp4)

        self.btn_open_srt = QPushButton("Mở SRT mẫu")
        self.btn_open_srt.clicked.connect(self._open_sample_srt)
        p_btns.addWidget(self.btn_open_srt)

        self.btn_go_export = QPushButton("Sang Xuất video →")
        self.btn_go_export.setObjectName("OrangeBtn")
        self.btn_go_export.clicked.connect(self._on_go_export)
        p_btns.addWidget(self.btn_go_export)
        right.addLayout(p_btns)

        body.addLayout(right, 5)
        c_lay.addLayout(body, 1)
        root.addWidget(card, 1)

        self._syncing_narration = False
        self.state.gemini_models_changed.connect(self._sync_models)
        self.model_combo.currentTextChanged.connect(self._on_model_changed)
        self._sync_models(state.gemini_models, state.gemini_text_model)
        self.refresh_project_list()

    def _sync_models(self, models: list[str], selected: str) -> None:
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        for m in models:
            self.model_combo.addItem(m)
        idx = self.model_combo.findText(selected)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)
        elif selected:
            self.model_combo.setEditText(selected)
        self.model_combo.blockSignals(False)

    def _on_model_changed(self, text: str) -> None:
        text = text.strip()
        if text and text != self.state.gemini_text_model:
            self.state.set_gemini_text_model(text, persist=True)

    def refresh_project_list(self, select_project_id: int | None = None) -> None:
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
        self.state.current_project_id = project_id
        self.prompt_edit.setText(proj["prompt"])
        sidx = self.style_combo.findData(proj["style_id"])
        if sidx >= 0:
            self.style_combo.setCurrentIndex(sidx)
        self.ratio_combo.setCurrentText(proj["aspect_ratio"])
        self.dur_combo.setCurrentText(proj["target_duration"])
        self._update_style_badge()
        self._update_voice_lock_badge(bool(proj.get("voice_locked")))
        self.refresh_scenes()

    def _update_style_badge(self) -> None:
        sid = self.style_combo.currentData()
        ratio = self.ratio_combo.currentText() or "9:16"
        dim = "1080×1920" if ratio == "9:16" else "1920×1080"
        if sid == "ricks_remotion_3d":
            self.prev_badge_lbl.setText(f"REMOTION 3D · {dim}")
        elif sid == "ricks_3d_cinematic":
            self.prev_badge_lbl.setText(f"RICKS 3D · {dim}")
        else:
            self.prev_badge_lbl.setText(f"B6 PREVIEW · {dim}")

    def _update_voice_lock_badge(self, locked: bool) -> None:
        if locked:
            self.voice_lock_badge.setObjectName("BadgeOk")
            self.voice_lock_badge.setText("🔒 Đã khóa bản thu — Đổi hình không thu lại")
            self.btn_lock_voice.setText("🔓 Đã khóa giọng (Mở khóa)")
        else:
            self.voice_lock_badge.setObjectName("BadgeWarn")
            self.voice_lock_badge.setText("Chưa khóa giọng")
            self.btn_lock_voice.setText("🔒 Duyệt mẫu và khóa giọng")
        self.voice_lock_badge.style().unpolish(self.voice_lock_badge)
        self.voice_lock_badge.style().polish(self.voice_lock_badge)

    def refresh_scenes(self) -> None:
        if not self.current_project_id:
            return
        scenes = self.state.db.list_scenes(self.current_project_id)
        prev_row = max(0, self.scenes_table.currentRow())
        self.scenes_table.setRowCount(len(scenes))
        for r, sc in enumerate(scenes):
            c0 = QTableWidgetItem(f"Cảnh {sc['scene_index']}" + (" (Hook)" if sc.get("is_hook") else ""))
            c0.setData(Qt.UserRole, sc["id"])
            self.scenes_table.setItem(r, 0, c0)
            self.scenes_table.setItem(r, 1, QTableWidgetItem(sc["narration"]))
            self.scenes_table.setItem(r, 2, QTableWidgetItem(sc.get("sfx_hint", "")))
            self.scenes_table.setItem(r, 3, QTableWidgetItem(sc.get("status", "pending")))
        if scenes:
            self.scenes_table.selectRow(min(prev_row, len(scenes) - 1))
            self._on_scene_selected()

    def _get_selected_scene(self) -> dict | None:
        if not self.current_project_id:
            return None
        sid = self.get_selected_scene_id()
        if not sid:
            return None
        return next((s for s in self.state.db.list_scenes(self.current_project_id) if s["id"] == sid), None)

    def get_selected_scene_id(self) -> int | None:
        row = self.scenes_table.currentRow()
        if row < 0 and self.scenes_table.rowCount() > 0:
            row = 0
        if row < 0:
            return None
        item = self.scenes_table.item(row, 0)
        return int(item.data(Qt.UserRole)) if item and item.data(Qt.UserRole) else None

    def _on_scene_selected(self) -> None:
        sc = self._get_selected_scene()
        if not sc:
            return
        self._syncing_narration = True
        try:
            self.scene_hdr_lbl.setText(f"Lời thoại Cảnh {sc['scene_index']} ({sc.get('audio_duration', 0):.1f}s):")
            self.narration_edit.setPlainText(sc["narration"])
            self.visual_hint_lbl.setText(sc.get("visual_prompt") or "Chưa có mô tả đồ họa.")
            self.sfx_hint_lbl.setText(f"Gợi ý SFX: {sc.get('sfx_hint') or 'pop / whoosh'}")
            self.preview_sub_lbl.setText(sc["narration"] or "(Chưa có lời thoại)")
            self.prev_dur_lbl.setText(f"{sc.get('audio_duration', 0):.1f}s")

            img = sc.get("image_path") or ""
            if img and Path(img).is_file():
                pix = QPixmap(img).scaled(236, 320, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.preview_img_lbl.setPixmap(pix)
            else:
                self.preview_img_lbl.setPixmap(QPixmap())
                self.preview_img_lbl.setText("Chưa có ảnh phác\nBấm 'Tạo ảnh & Hook'\nhoặc 'Dựng 1 cảnh mẫu'")
        finally:
            self._syncing_narration = False

    def _on_narration_edited(self) -> None:
        if self._syncing_narration:
            return
        sid = self.get_selected_scene_id()
        if not sid:
            return
        text = self.narration_edit.toPlainText()
        self.state.db.update_scene(sid, narration=text)
        self.preview_sub_lbl.setText(text)
        row = self.scenes_table.currentRow()
        if row >= 0 and self.scenes_table.item(row, 1):
            self.scenes_table.item(row, 1).setText(text)

    def show_error(self, message: str) -> None:
        self.error_banner.setText(message)
        self.error_banner.setVisible(bool(message))

    def _on_project_combo_changed(self) -> None:
        pid = self.project_combo.currentData()
        if pid:
            self.load_project(int(pid))

    def _create_new_project_inline(self) -> None:
        prompt = self.prompt_edit.text().strip() or "Video ngắn mới"
        pid = self.state.db.create_project(
            title=prompt[:60],
            prompt=prompt,
            style_id=self.style_combo.currentData(),
            aspect_ratio=self.ratio_combo.currentText(),
            target_duration=self.dur_combo.currentText(),
        )
        self.refresh_project_list(select_project_id=pid)

    def _save_header(self) -> int:
        if not self.current_project_id:
            self._create_new_project_inline()
        assert self.current_project_id is not None
        prompt = self.prompt_edit.text().strip()
        self.state.db.update_project(
            self.current_project_id,
            title=prompt[:60] or "Video ngắn",
            prompt=prompt,
            style_id=self.style_combo.currentData(),
            aspect_ratio=self.ratio_combo.currentText(),
            target_duration=self.dur_combo.currentText(),
        )
        return self.current_project_id

    def _on_gen_script(self) -> None:
        pid = self._save_header()
        self.show_error("")
        self.generate_script_requested.emit(pid)

    def _on_gen_visuals(self) -> None:
        pid = self._save_header()
        self.show_error("")
        self.generate_visuals_requested.emit(pid)

    def _on_rewrite_scene(self) -> None:
        if not self.current_project_id:
            return
        sid = self.get_selected_scene_id()
        if not sid:
            QMessageBox.warning(self, "Chưa chọn cảnh", "Vui lòng chọn 1 cảnh cần viết lại lời.")
            return
        self.rewrite_scene_requested.emit(self.current_project_id, sid, "Viết súc tích, hài hước và cuốn hút hơn.")

    def _on_preview_scene_voice(self) -> None:
        txt = self.narration_edit.toPlainText().strip() or "Xin chào từ AI Video Studio!"
        self.state.preview_voice_requested.emit(
            self.state.tts_provider, self.state.tts_voice, self.state.tts_speed, txt
        )

    def _on_render_sample(self) -> None:
        pid = self._save_header()
        sid = self.get_selected_scene_id()
        if not sid:
            QMessageBox.warning(self, "Chưa có cảnh", "Vui lòng viết kịch bản trước khi dựng cảnh mẫu.")
            return
        self.render_sample_requested.emit(pid, sid)

    def _on_toggle_lock_voice(self) -> None:
        if not self.current_project_id:
            return
        proj = self.state.db.get_project(self.current_project_id)
        if not proj:
            return
        locked = 0 if proj.get("voice_locked") else 1
        self.state.db.update_project(self.current_project_id, voice_locked=locked)
        self._update_voice_lock_badge(bool(locked))
        self.state.status_message.emit(
            "info",
            "Đã duyệt mẫu và KHÓA GIỌNG! Đổi hình/tỉ lệ khung vẫn tái sử dụng bản thu cũ."
            if locked
            else "Đã mở khóa giọng đọc.",
        )

    def _open_sample_mp4(self) -> None:
        sc = self._get_selected_scene()
        p = sc.get("sample_mp4_path", "") if sc else ""
        if p and Path(p).is_file():
            os.startfile(p)
        else:
            self.state.status_message.emit("warn", "Cảnh này chưa dựng MP4 mẫu. Hãy bấm 'Dựng 1 cảnh mẫu'.")

    def _open_sample_srt(self) -> None:
        sc = self._get_selected_scene()
        p = sc.get("srt_path", "") if sc else ""
        if p and Path(p).is_file():
            os.startfile(p)
        else:
            self.state.status_message.emit("warn", "Cảnh này chưa có tệp SRT mẫu.")

    def _on_go_export(self) -> None:
        if self.current_project_id:
            self.go_export_requested.emit(self.current_project_id)

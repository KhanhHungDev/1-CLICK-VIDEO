"""Tab 1: Bảng sản xuất Video & Hình ảnh AI hàng loạt (matching HTML mockup)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import ASPECT_RATIOS, DURATIONS, STYLE_PRESETS
from app.ui.state import StudioState


class BatchView(QWidget):
    """Batch prompt queue, quick config, realtime scene strip, and per-row actions."""

    start_queue_requested = Signal()
    stop_queue_requested = Signal()
    retry_failed_requested = Signal()
    retry_single_job_requested = Signal(int)   # job_id
    delete_single_job_requested = Signal(int)  # job_id
    open_project_requested = Signal(int)       # project_id
    open_voice_dialog_requested = Signal()

    def __init__(self, state: StudioState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.ref_chars: list[str] = []
        self.ref_prods: list[str] = []
        self.ref_bgs: list[str] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # ── Top Card: Header + Prompt Input + Quick Config ──────────────────
        top_card = QFrame()
        top_card.setObjectName("Card")
        tc_lay = QVBoxLayout(top_card)
        tc_lay.setContentsMargins(14, 12, 14, 12)
        tc_lay.setSpacing(10)

        # Header row with stats + action buttons
        hdr = QHBoxLayout()
        hdr_left = QVBoxLayout()
        title = QLabel("● Bảng sản xuất Video & Hình ảnh AI hàng loạt")
        title.setObjectName("SectionTitle")
        hdr_left.addWidget(title)
        self.stats_lbl = QLabel("Tổng: 0 · Đang chạy: 0 · Hoàn tất: 0 · Lỗi: 0")
        self.stats_lbl.setObjectName("MutedText")
        hdr_left.addWidget(self.stats_lbl)
        hdr.addLayout(hdr_left)
        hdr.addStretch()

        self.btn_run_all = QPushButton("▶ Chạy tất cả")
        self.btn_run_all.setObjectName("OrangeBtn")
        self.btn_run_all.clicked.connect(self.start_queue_requested.emit)
        hdr.addWidget(self.btn_run_all)

        self.btn_stop_ai = QPushButton("■ Dừng tác vụ AI")
        self.btn_stop_ai.setObjectName("DangerBtn")
        self.btn_stop_ai.clicked.connect(self.stop_queue_requested.emit)
        hdr.addWidget(self.btn_stop_ai)

        self.btn_retry_err = QPushButton("↺ Thử lại mục lỗi")
        self.btn_retry_err.clicked.connect(self.retry_failed_requested.emit)
        hdr.addWidget(self.btn_retry_err)
        tc_lay.addLayout(hdr)

        # 2-column grid: Left = Prompts, Right = Common Config
        grid = QHBoxLayout()
        grid.setSpacing(14)

        # Left column
        left_col = QVBoxLayout()
        left_col.setSpacing(6)
        p_hdr = QHBoxLayout()
        p_lbl = QLabel("Nhập Prompt / Chủ đề hàng loạt (mỗi dòng = 1 luồng)")
        p_lbl.setStyleSheet("font-weight: 600; font-size: 12px; color: #334155; background: transparent;")
        p_hdr.addWidget(p_lbl)
        p_hdr.addStretch()
        self.stop_review_chk = QCheckBox("Dừng lại để duyệt mẫu 1 cảnh")
        self.stop_review_chk.setChecked(True)
        p_hdr.addWidget(self.stop_review_chk)
        left_col.addLayout(p_hdr)

        self.prompts_edit = QPlainTextEdit()
        self.prompts_edit.setPlaceholderText(
            "Ví dụ:\n"
            "Tại sao người xưa không bao giờ uống nước lạnh vào buổi sáng?\n"
            "3 thói quen nhỏ giúp não bộ tỉnh táo hơn cả cà phê"
        )
        self.prompts_edit.setFixedHeight(88)
        left_col.addWidget(self.prompts_edit)

        p_foot = QHBoxLayout()
        self.split_blank_chk = QCheckBox("Tách theo dòng trống")
        p_foot.addWidget(self.split_blank_chk)
        p_foot.addSpacing(8)
        p_foot.addWidget(QLabel("Nhân bản:"))
        self.dup_spin = QSpinBox()
        self.dup_spin.setRange(1, 10)
        self.dup_spin.setValue(1)
        self.dup_spin.setFixedWidth(54)
        p_foot.addWidget(self.dup_spin)
        p_foot.addStretch()

        self.btn_add_queue = QPushButton("+ Tạo luồng từ Prompt")
        self.btn_add_queue.setObjectName("AmberBtn")
        self.btn_add_queue.clicked.connect(self._add_to_queue)
        p_foot.addWidget(self.btn_add_queue)
        left_col.addLayout(p_foot)
        grid.addLayout(left_col, 1)

        # Right column: Common config subcard
        cfg_card = QFrame()
        cfg_card.setObjectName("SubCard")
        cfg_lay = QVBoxLayout(cfg_card)
        cfg_lay.setContentsMargins(12, 10, 12, 10)
        cfg_lay.setSpacing(8)

        cfg_hdr = QHBoxLayout()
        cfg_title = QLabel("Cấu hình chung cho luồng mới")
        cfg_title.setStyleSheet("font-weight: 700; font-size: 12px; color: #334155; background: transparent;")
        cfg_hdr.addWidget(cfg_title)
        cfg_hdr.addStretch()
        self.btn_quick_voice = QPushButton("🔊 Giọng đọc · Nghe thử")
        self.btn_quick_voice.setStyleSheet(
            "background: transparent; border: none; color: #c2410c; font-weight: 700; padding: 2px 4px;"
        )
        self.btn_quick_voice.clicked.connect(self.open_voice_dialog_requested.emit)
        cfg_hdr.addWidget(self.btn_quick_voice)
        cfg_lay.addLayout(cfg_hdr)

        fg = QGridLayout()
        fg.setSpacing(6)
        fg.addWidget(QLabel("Chế độ phong cách"), 0, 0)
        fg.addWidget(QLabel("Tỉ lệ khung"), 0, 1)
        fg.addWidget(QLabel("Thời lượng"), 0, 2)
        fg.addWidget(QLabel("Model viết lời"), 0, 3)

        self.style_combo = QComboBox()
        for preset in STYLE_PRESETS:
            self.style_combo.addItem(preset["name"], preset["id"])
        fg.addWidget(self.style_combo, 1, 0)

        self.ratio_combo = QComboBox()
        self.ratio_combo.addItems(ASPECT_RATIOS)
        fg.addWidget(self.ratio_combo, 1, 1)

        self.duration_combo = QComboBox()
        self.duration_combo.addItems(DURATIONS)
        self.duration_combo.setCurrentText("60s")
        fg.addWidget(self.duration_combo, 1, 2)

        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        fg.addWidget(self.model_combo, 1, 3)
        cfg_lay.addLayout(fg)

        ref_row = QHBoxLayout()
        self.btn_ref_char = QPushButton("+ Nhân vật (0)")
        self.btn_ref_char.clicked.connect(lambda: self._pick_ref("char"))
        self.btn_ref_prod = QPushButton("+ Sản phẩm (0)")
        self.btn_ref_prod.clicked.connect(lambda: self._pick_ref("prod"))
        self.btn_ref_bg = QPushButton("+ Bối cảnh (0)")
        self.btn_ref_bg.clicked.connect(lambda: self._pick_ref("bg"))
        ref_row.addWidget(self.btn_ref_char)
        ref_row.addWidget(self.btn_ref_prod)
        ref_row.addWidget(self.btn_ref_bg)
        ref_row.addStretch()
        t_note = QLabel("Timeout tạo hình: 4 phút")
        t_note.setObjectName("MutedText")
        ref_row.addWidget(t_note)
        cfg_lay.addLayout(ref_row)

        grid.addWidget(cfg_card, 1)
        tc_lay.addLayout(grid)
        root.addWidget(top_card)

        # ── Realtime Scene Strip Card ───────────────────────────────────────
        strip_card = QFrame()
        strip_card.setObjectName("Card")
        sc_lay = QVBoxLayout(strip_card)
        sc_lay.setContentsMargins(14, 10, 14, 10)
        sc_lay.setSpacing(6)

        sh = QHBoxLayout()
        self.strip_title_lbl = QLabel("Cảnh đã dựng xong (Cập nhật trực tiếp)")
        self.strip_title_lbl.setStyleSheet("font-weight: 700; font-size: 12px; color: #1e293b; background: transparent;")
        sh.addWidget(self.strip_title_lbl)
        self.strip_count_badge = QLabel("0 / 0 cảnh")
        self.strip_count_badge.setStyleSheet(
            "background-color: #dbeafe; color: #1d4ed8; padding: 2px 8px; border-radius: 10px; font-weight: 700; font-size: 11px;"
        )
        sh.addWidget(self.strip_count_badge)
        sh.addStretch()
        hint = QLabel("Bấm vào từng cảnh để mở xem nhanh tại Duyệt mẫu & Khóa giọng")
        hint.setObjectName("MutedText")
        sh.addWidget(hint)
        sc_lay.addLayout(sh)

        self.strip_scroll = QScrollArea()
        self.strip_scroll.setWidgetResizable(True)
        self.strip_scroll.setFixedHeight(96)
        self.strip_inner = QWidget()
        self.strip_inner.setStyleSheet("background: transparent;")
        self.strip_layout = QHBoxLayout(self.strip_inner)
        self.strip_layout.setContentsMargins(0, 0, 0, 0)
        self.strip_layout.setSpacing(8)
        self.strip_layout.setAlignment(Qt.AlignLeft)
        self.strip_scroll.setWidget(self.strip_inner)
        sc_lay.addWidget(self.strip_scroll)
        root.addWidget(strip_card)

        # ── Queue Table Card ────────────────────────────────────────────────
        table_card = QFrame()
        table_card.setObjectName("Card")
        tb_lay = QVBoxLayout(table_card)
        tb_lay.setContentsMargins(8, 8, 8, 8)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["#", "Prompt / Chủ đề video", "Phong cách · Tỉ lệ · Model", "Trạng thái", "Thao tác"]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.table.setColumnWidth(4, 225)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.verticalHeader().setVisible(False)
        tb_lay.addWidget(self.table)
        root.addWidget(table_card, 1)

        # Sync Gemini models with StudioState
        self.state.gemini_models_changed.connect(self._sync_models)
        self.model_combo.currentTextChanged.connect(self._on_model_changed)
        self._sync_models(state.gemini_models, state.gemini_text_model)

        self.state.queue_updated.connect(self.refresh_table)
        self.refresh_table()
        self.refresh_scene_strip()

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

    def _pick_ref(self, kind: str) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Chọn ảnh tham chiếu", "", "Hình ảnh (*.png *.jpg *.jpeg *.webp)"
        )
        if not files:
            return
        if kind == "char":
            self.ref_chars.extend(files)
            self.btn_ref_char.setText(f"+ Nhân vật ({len(self.ref_chars)})")
        elif kind == "prod":
            self.ref_prods.extend(files)
            self.btn_ref_prod.setText(f"+ Sản phẩm ({len(self.ref_prods)})")
        else:
            self.ref_bgs.extend(files)
            self.btn_ref_bg.setText(f"+ Bối cảnh ({len(self.ref_bgs)})")

    def _add_to_queue(self) -> None:
        raw = self.prompts_edit.toPlainText().strip()
        if not raw:
            self.state.status_message.emit("warn", "Vui lòng nhập ít nhất 1 ý tưởng / prompt.")
            return

        if self.split_blank_chk.isChecked():
            base_items = [blk.strip() for blk in raw.split("\n\n") if blk.strip()]
        else:
            base_items = [line.strip() for line in raw.splitlines() if line.strip()]

        dup = self.dup_spin.value()
        items = base_items * dup

        style_id = self.style_combo.currentData()
        config = {
            "aspect_ratio": self.ratio_combo.currentText(),
            "duration": self.duration_combo.currentText(),
            "resolution": "1080p",
            "style_id": style_id,
            "ref_character": self.ref_chars[0] if self.ref_chars else "",
            "ref_product": self.ref_prods[0] if self.ref_prods else "",
            "ref_background": self.ref_bgs[0] if self.ref_bgs else "",
            "tts_provider": self.state.tts_provider,
            "tts_voice": self.state.tts_voice,
            "tts_speed": self.state.tts_speed,
            "gemini_text_model": self.state.gemini_text_model,
        }

        for prompt in items:
            pid = self.state.db.create_project(
                title=prompt[:60] + ("..." if len(prompt) > 60 else ""),
                prompt=prompt,
                style_id=style_id,
                aspect_ratio=config["aspect_ratio"],
                resolution="1080p",
                target_duration=config["duration"],
                ref_character_path=config["ref_character"],
                ref_product_path=config["ref_product"],
                ref_background_path=config["ref_background"],
            )
            self.state.db.add_queue_job(
                prompt=prompt,
                config=config,
                stop_for_review=self.stop_review_chk.isChecked(),
                project_id=pid,
            )

        self.prompts_edit.clear()
        self.state.queue_updated.emit()
        self.state.status_message.emit("info", f"Đã thêm {len(items)} luồng mới vào hàng đợi sản xuất.")

    def refresh_scene_strip(self, project_id: int | None = None) -> None:
        """Display completed/pending scenes of the active or latest project right inside Tab 1."""
        while self.strip_layout.count():
            item = self.strip_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        pid = project_id or self.state.current_project_id
        if not pid:
            projects = self.state.db.list_projects(limit=1)
            pid = projects[0]["id"] if projects else None
        if not pid:
            self.strip_count_badge.setText("0 / 0 cảnh")
            return

        proj = self.state.db.get_project(pid)
        scenes = self.state.db.list_scenes(pid)
        done_cnt = sum(1 for s in scenes if s.get("image_path") and Path(s["image_path"]).is_file())
        self.strip_title_lbl.setText(f"Cảnh đã dựng xong (Dự án #{pid} · {proj['title'][:40]})")
        self.strip_count_badge.setText(f"{done_cnt} / {len(scenes)} cảnh")

        for sc in scenes:
            img = sc.get("image_path") or ""
            is_done = bool(img and Path(img).is_file())
            btn = QPushButton(f"Cảnh {sc['scene_index']}\n{'✓ Xong' if is_done else 'Đang chờ...'}")
            btn.setFixedSize(128, 82)
            if is_done:
                pix = QPixmap(img).scaled(44, 62, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                btn.setIcon(pix)
                btn.setIconSize(pix.size())
                btn.setStyleSheet(
                    "background-color: #fbf6ea; border: 1px solid #fcd34d; border-radius: 8px; "
                    "color: #9a3412; font-weight: 700; text-align: left; padding: 6px;"
                )
            else:
                btn.setStyleSheet(
                    "background-color: #f8fafc; border: 1px dashed #cbd5e1; border-radius: 8px; "
                    "color: #94a3b8; font-weight: 500; padding: 6px;"
                )
            btn.clicked.connect(lambda _=False, p=pid: self.open_project_requested.emit(p))
            self.strip_layout.addWidget(btn)

    def refresh_table(self) -> None:
        jobs = self.state.db.list_queue_jobs()
        total = len(jobs)
        running = sum(1 for j in jobs if j["status"] == "running")
        done = sum(1 for j in jobs if j["status"] == "done")
        err = sum(1 for j in jobs if j["status"] == "failed")
        self.stats_lbl.setText(f"Tổng: {total} · Đang chạy: {running} · Hoàn tất: {done} · Lỗi: {err}")

        self.table.setRowCount(total)
        style_map = {p["id"]: p["name"] for p in STYLE_PRESETS}
        status_vi = {
            "queued": "Chờ xử lý",
            "running": "Đang chạy...",
            "paused_review": "Dừng chờ duyệt mẫu",
            "done": "Hoàn tất (MP4 + SRT)",
            "failed": "Lỗi",
            "stopped": "Đã dừng an toàn",
        }

        for r, job in enumerate(jobs):
            cfg = job.get("config", {})
            self.table.setRowHeight(r, 46)
            self.table.setItem(r, 0, QTableWidgetItem(str(job["id"])))
            self.table.setItem(r, 1, QTableWidgetItem(job["prompt"][:100]))
            meta = f"{style_map.get(cfg.get('style_id', ''), 'B6')} · {cfg.get('aspect_ratio', '9:16')} · {cfg.get('gemini_text_model', self.state.gemini_text_model)}"
            self.table.setItem(r, 2, QTableWidgetItem(meta))

            st_text = status_vi.get(job["status"], job["status"])
            full_err = job.get("error_message", "")
            if full_err:
                st_text = f"Lỗi: {full_err[:95]}"
            st_item = QTableWidgetItem(st_text)
            if full_err:
                st_item.setToolTip(full_err)
            self.table.setItem(r, 3, st_item)

            # Per-row action buttons: Duyệt mẫu | Thử lại (if failed) | Xóa
            act_w = QWidget()
            act_w.setStyleSheet("background: transparent;")
            act_lay = QHBoxLayout(act_w)
            act_lay.setContentsMargins(4, 4, 4, 4)
            act_lay.setSpacing(6)

            pid = job.get("project_id")
            jid = job["id"]
            btn_rev = QPushButton("Duyệt mẫu")
            btn_rev.setStyleSheet("padding: 3px 8px; font-size: 11px;")
            btn_rev.setFixedHeight(28)
            if pid:
                btn_rev.clicked.connect(lambda _=False, p=pid: self.open_project_requested.emit(int(p)))
            act_lay.addWidget(btn_rev)

            if job["status"] in ("failed", "stopped"):
                btn_ret = QPushButton("Thử lại")
                btn_ret.setObjectName("AmberBtn")
                btn_ret.setStyleSheet("padding: 3px 8px; font-size: 11px;")
                btn_ret.setFixedHeight(28)
                btn_ret.clicked.connect(lambda _=False, j=jid: self.retry_single_job_requested.emit(int(j)))
                act_lay.addWidget(btn_ret)

            btn_del = QPushButton("Xóa")
            btn_del.setObjectName("DangerSoftBtn")
            btn_del.setStyleSheet("padding: 3px 8px; font-size: 11px;")
            btn_del.setFixedHeight(28)
            btn_del.clicked.connect(lambda _=False, j=jid: self.delete_single_job_requested.emit(int(j)))
            act_lay.addWidget(btn_del)

            self.table.setCellWidget(r, 4, act_w)

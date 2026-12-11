"""Main Desktop Studio Window (PySide6) — redesigned to match HTML mockup (Crimson Sidebar + Clean White Top Bar)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME, APP_VERSION, DATA_DIR
from app.core.database import Database
from app.core.logger import get_logger
from app.ui.dialogs import ProviderModelDialog, VoiceSettingsDialog
from app.ui.state import StudioState
from app.ui.theme import STUDIO_QSS
from app.ui.views.batch_view import BatchView
from app.ui.views.export_view import ExportView
from app.ui.views.logs_view import LogsView
from app.ui.views.postprod_view import PostProdView
from app.ui.views.research_view import ResearchView
from app.ui.views.settings_view import SettingsView
from app.ui.views.short_view import ShortStudioView


class StudioMainWindow(QMainWindow):
    """Standalone Desktop Studio matching the approved HTML design."""

    pause_queue_requested = Signal(bool)

    def __init__(self, db: Database, controller=None) -> None:
        super().__init__()
        self.db = db
        self.state = StudioState(db)
        self.controller = controller
        self.logger = get_logger("ui")
        self._queue_paused = False

        self.setWindowTitle(f"AI Video Studio — {APP_NAME} v{APP_VERSION}")
        self.resize(1380, 860)
        self.setMinimumSize(1120, 720)
        self.setStyleSheet(STUDIO_QSS)

        central = QWidget()
        self.setCentralWidget(central)
        main_vbox = QVBoxLayout(central)
        main_vbox.setContentsMargins(0, 0, 0, 0)
        main_vbox.setSpacing(0)

        # ── TOP BAR (Full Width White Header) ──────────────────────────────
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(56)
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(14, 6, 14, 6)
        tb.setSpacing(10)

        logo = QLabel("AI")
        logo.setObjectName("LogoTile")
        logo.setFixedSize(34, 34)
        logo.setAlignment(Qt.AlignCenter)
        tb.addWidget(logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        t_row = QHBoxLayout()
        t_row.setSpacing(6)
        app_lbl = QLabel("AI Video Studio")
        app_lbl.setStyleSheet("font-weight: 800; font-size: 14px; color: #0f172a; background: transparent;")
        t_row.addWidget(app_lbl)
        exe_badge = QLabel("EXE Desktop")
        exe_badge.setObjectName("ExeBadge")
        t_row.addWidget(exe_badge)
        t_row.addStretch()
        title_col.addLayout(t_row)

        path_lbl = QLabel(f"Dữ liệu: {DATA_DIR}")
        path_lbl.setStyleSheet("font-size: 11px; color: #64748b; background: transparent;")
        title_col.addWidget(path_lbl)
        tb.addLayout(title_col)

        tb.addStretch()

        self.btn_voice = QPushButton()
        self.btn_voice.setObjectName("TopVoiceBtn")
        self.btn_voice.clicked.connect(self._open_voice_dialog)
        tb.addWidget(self.btn_voice)

        self.btn_gemini = QPushButton()
        self.btn_gemini.setObjectName("TopGeminiBtn")
        self.btn_gemini.clicked.connect(self._open_gemini_dialog)
        tb.addWidget(self.btn_gemini)

        self.btn_openai = QPushButton()
        self.btn_openai.setObjectName("TopOpenAIBtn")
        self.btn_openai.clicked.connect(self._open_openai_dialog)
        tb.addWidget(self.btn_openai)

        self.btn_status_pill = QPushButton("● Sẵn sàng")
        self.btn_status_pill.setObjectName("StatusPill")
        self.btn_status_pill.setToolTip("Bấm để xem trạng thái môi trường & nhật ký hệ thống")
        self.btn_status_pill.clicked.connect(lambda: self.switch_page(5))
        tb.addWidget(self.btn_status_pill)

        main_vbox.addWidget(top_bar)

        # ── LIVE PROGRESS STRIP (% + Stage + ETA — visible whenever a task runs) ─
        self.progress_bar_frame = QFrame()
        self.progress_bar_frame.setStyleSheet(
            "background-color: #fff7ed; border-bottom: 1px solid #fed7aa;"
        )
        pb_lay = QHBoxLayout(self.progress_bar_frame)
        pb_lay.setContentsMargins(14, 5, 14, 5)
        pb_lay.setSpacing(10)

        self.progress_stage_lbl = QLabel("Đang xử lý...")
        self.progress_stage_lbl.setStyleSheet("color: #9a3412; font-weight: 600; font-size: 12px; background: transparent;")
        pb_lay.addWidget(self.progress_stage_lbl, 2)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setFixedHeight(18)
        self.progress_bar.setMinimumWidth(220)
        self.progress_bar.setStyleSheet(
            "QProgressBar { background-color: #ffedd5; border: 1px solid #fdba74; border-radius: 9px; "
            "text-align: center; font-weight: 700; font-size: 11px; color: #7c2d12; }"
            "QProgressBar::chunk { background-color: #ea580c; border-radius: 8px; }"
        )
        pb_lay.addWidget(self.progress_bar, 2)

        self.progress_eta_lbl = QLabel("Dự tính: đang tính...")
        self.progress_eta_lbl.setStyleSheet("color: #c2410c; font-weight: 700; font-size: 12px; background: transparent;")
        pb_lay.addWidget(self.progress_eta_lbl)

        self.progress_bar_frame.setVisible(False)
        main_vbox.addWidget(self.progress_bar_frame)

        # ── BODY: Left Crimson Sidebar + Right Main Stack ──────────────────
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(242)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(12, 14, 12, 12)
        sb.setSpacing(4)

        ws_lbl = QLabel("KHÔNG GIAN LÀM VIỆC")
        ws_lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: rgba(254, 215, 170, 0.78); padding: 4px 8px;")
        sb.addWidget(ws_lbl)

        self._nav_buttons: list[QPushButton] = []
        nav_primary = [
            "📦  Sản xuất hàng loạt",
            "✅  Duyệt mẫu && Khóa giọng",
            "🎞  Xuất video && Safe Zone",
            "🔍  Ý tưởng && Phân tích kênh",
            "🎚  Hậu kỳ nhanh && Thư viện",
        ]
        for idx, label in enumerate(nav_primary):
            btn = QPushButton(label)
            btn.setObjectName("NavBtn")
            btn.clicked.connect(lambda _=False, i=idx: self.switch_page(i))
            sb.addWidget(btn)
            self._nav_buttons.append(btn)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: rgba(255, 255, 255, 0.14); margin: 8px 4px;")
        sb.addWidget(sep)

        nav_secondary = [
            ("🖥  Nhật ký && Môi trường", 5),
            ("⚙  Cài đặt && Bảo mật", 6),
        ]
        for label, idx in nav_secondary:
            btn = QPushButton(label)
            btn.setObjectName("NavBtn")
            btn.clicked.connect(lambda _=False, i=idx: self.switch_page(i))
            sb.addWidget(btn)
            self._nav_buttons.append(btn)

        sb.addStretch()

        # Bottom System Status Box (TRẠNG THÁI HỆ THỐNG + DPAPI 🔒 + Pause button)
        sys_box = QFrame()
        sys_box.setObjectName("SysStatusBox")
        sl = QVBoxLayout(sys_box)
        sl.setContentsMargins(12, 10, 12, 10)
        sl.setSpacing(6)

        sh = QHBoxLayout()
        st_title = QLabel("TRẠNG THÁI HỆ THỐNG")
        st_title.setStyleSheet("font-size: 11px; font-weight: 700; color: #fed7aa;")
        sh.addWidget(st_title)
        sh.addStretch()
        dpapi_lbl = QLabel("DPAPI 🔒")
        dpapi_lbl.setStyleSheet("font-size: 10px; font-weight: 700; color: #6ee7b7;")
        sh.addWidget(dpapi_lbl)
        sl.addLayout(sh)

        for k, v, col in [
            ("Luồng API Gemini", f"{db.get_setting('max_api_threads', '5')} luồng", "#ffffff"),
            ("Render FFmpeg / B6", f"{db.get_setting('max_render_threads', '1')} luồng", "#ffffff"),
            ("VieNeu-TTS (CPU)", "Offline OK", "#6ee7b7"),
        ]:
            r = QHBoxLayout()
            lk = QLabel(k)
            lk.setStyleSheet("font-size: 11px; color: rgba(255,255,255,0.78);")
            lv = QLabel(v)
            lv.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {col};")
            r.addWidget(lk)
            r.addStretch()
            r.addWidget(lv)
            sl.addLayout(r)

        self.btn_sidebar_pause = QPushButton("⏸ Tạm dừng lấy việc tiếp")
        self.btn_sidebar_pause.setObjectName("SidebarPauseBtn")
        self.btn_sidebar_pause.clicked.connect(self._toggle_pause_queue)
        sl.addWidget(self.btn_sidebar_pause)
        sb.addWidget(sys_box)

        body.addWidget(sidebar)

        # ── 7 Stacked Pages ────────────────────────────────────────────────
        self.stack = QStackedWidget()
        self.batch_view = BatchView(self.state)
        self.short_view = ShortStudioView(self.state)
        self.export_view = ExportView(self.state)
        self.research_view = ResearchView(self.state)
        self.postprod_view = PostProdView(self.state)
        self.logs_view = LogsView()
        self.settings_view = SettingsView(self.state)

        for view in [
            self.batch_view,
            self.short_view,
            self.export_view,
            self.research_view,
            self.postprod_view,
            self.logs_view,
            self.settings_view,
        ]:
            self.stack.addWidget(view)

        body.addWidget(self.stack, 1)
        main_vbox.addLayout(body, 1)

        # Cross-view navigation
        self.batch_view.open_project_requested.connect(self._open_project_in_review)
        self.batch_view.open_voice_dialog_requested.connect(self._open_voice_dialog)
        self.short_view.go_export_requested.connect(self._open_project_in_export)
        self.research_view.push_idea_to_queue_requested.connect(self._push_idea_to_queue)

        # Reactive Top Bar & status updates
        self.state.voice_changed.connect(self._refresh_top_bar_labels)
        self.state.gemini_models_changed.connect(self._refresh_top_bar_labels)
        self.state.openai_models_changed.connect(self._refresh_top_bar_labels)
        self.state.status_message.connect(self._on_status_message)
        self.state.progress_updated.connect(self._on_progress_updated)
        self.state.progress_finished.connect(self._on_progress_finished)

        self._refresh_top_bar_labels()
        self.switch_page(0)

    def bind_controller(self, controller) -> None:
        self.controller = controller
        controller.bind_window(self)

    def switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 0:
            self.batch_view.refresh_scene_strip()
        elif index == 2:
            self.export_view.refresh_projects(self.state.current_project_id)

    def _toggle_pause_queue(self) -> None:
        self._queue_paused = not self._queue_paused
        self.btn_sidebar_pause.setText(
            "▶ Tiếp tục lấy việc" if self._queue_paused else "⏸ Tạm dừng lấy việc tiếp"
        )
        self.pause_queue_requested.emit(self._queue_paused)

    def _refresh_top_bar_labels(self, *_args) -> None:
        prov = "VieNeu" if self.state.tts_provider == "vieneu" else "Edge"
        self.btn_voice.setText(f"🎤 Giọng đọc: {prov} · {self.state.tts_voice} ({self.state.tts_speed:.2f}×)")
        self.btn_gemini.setText(f"✨ Gemini: {self.state.gemini_text_model}")
        self.btn_openai.setText(f"⚙ OpenAI: {self.state.openai_text_model}")

    def _on_status_message(self, level: str, text: str) -> None:
        short_txt = text if len(text) <= 46 else text[:43] + "..."
        self.btn_status_pill.setText(f"● {short_txt.replace('&', '&&')}")
        self.btn_status_pill.setToolTip(text)
        if level == "error":
            self.btn_status_pill.setStyleSheet(
                "background-color: #fef2f2; border: 1px solid #fecaca; color: #b91c1c; border-radius: 14px; padding: 4px 12px; font-weight: 700;"
            )
        elif level == "warn":
            self.btn_status_pill.setStyleSheet(
                "background-color: #fffbeb; border: 1px solid #fde68a; color: #92400e; border-radius: 14px; padding: 4px 12px; font-weight: 700;"
            )
        else:
            self.btn_status_pill.setStyleSheet(
                "background-color: #ecfdf5; border: 1px solid #a7f3d0; color: #047857; border-radius: 14px; padding: 4px 12px; font-weight: 700;"
            )

    def _on_progress_updated(self, percent: int, stage_text: str, eta_text: str) -> None:
        self.progress_bar_frame.setVisible(True)
        self.progress_bar.setValue(max(0, min(100, int(percent))))
        self.progress_stage_lbl.setText(stage_text)
        self.progress_eta_lbl.setText(eta_text)

    def _on_progress_finished(self) -> None:
        self.progress_bar_frame.setVisible(False)
        self.progress_bar.setValue(0)

    def _open_voice_dialog(self) -> None:
        dlg = VoiceSettingsDialog(self.state, self)
        dlg.exec()
        self._refresh_top_bar_labels()

    def _open_gemini_dialog(self) -> None:
        fetcher = (
            self.controller.fetch_gemini_models
            if self.controller is not None
            else (lambda _key: ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"])
        )
        dlg = ProviderModelDialog(self.state, "gemini", fetcher, self)
        dlg.exec()
        self._refresh_top_bar_labels()

    def _open_openai_dialog(self) -> None:
        fetcher = (
            self.controller.fetch_openai_models
            if self.controller is not None
            else (lambda _key: ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"])
        )
        dlg = ProviderModelDialog(self.state, "openai", fetcher, self)
        dlg.exec()
        self._refresh_top_bar_labels()

    def _open_project_in_review(self, project_id: int) -> None:
        self.short_view.refresh_project_list(select_project_id=project_id)
        self.switch_page(1)

    def _open_project_in_export(self, project_id: int) -> None:
        self.export_view.refresh_projects(select_project_id=project_id)
        self.switch_page(2)

    def _push_idea_to_queue(self, prompt: str) -> None:
        pid = self.db.create_project(title=prompt[:60], prompt=prompt)
        self.db.add_queue_job(
            prompt=prompt,
            config={
                "aspect_ratio": "9:16",
                "duration": "60s",
                "resolution": "1080p",
                "style_id": "b6_meme_story",
                "gemini_text_model": self.state.gemini_text_model,
            },
            stop_for_review=True,
            project_id=pid,
        )
        self.state.queue_updated.emit()
        self.state.status_message.emit("info", "Đã đẩy ý tưởng vào Hàng đợi sản xuất!")
        self.switch_page(0)

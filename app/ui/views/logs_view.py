"""Tab 6: Nhật ký & Môi trường (2-column layout: Env/Cost Cards Left + Dark Log Terminal Right)."""

from __future__ import annotations

import os
import webbrowser

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.config import LOG_FILE_PATH
from app.core.env_check import COST_DISCLOSURE, check_environment
from app.core.logger import subscribe_ui_logs


class LogsView(QWidget):
    """Tab 6 matching HTML mockup: Environment & Cost Transparency + Live Redacted Dark Log."""

    _log_signal = Signal(str, str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(14)

        # ── Left Column: Environment Status & Cost Transparency ────────────
        env_card = QFrame()
        env_card.setObjectName("Card")
        ec_lay = QVBoxLayout(env_card)
        ec_lay.setContentsMargins(16, 14, 16, 14)
        ec_lay.setSpacing(10)

        eh = QHBoxLayout()
        et = QLabel("Trạng thái Môi trường & Minh bạch Chi phí")
        et.setObjectName("SectionTitle")
        eh.addWidget(et)
        eh.addStretch()
        btn_recheck = QPushButton("Kiểm tra lại")
        btn_recheck.clicked.connect(self.refresh_env)
        eh.addWidget(btn_recheck)
        ec_lay.addLayout(eh)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.env_container = QWidget()
        self.env_container.setStyleSheet("background: transparent;")
        self.env_layout = QVBoxLayout(self.env_container)
        self.env_layout.setContentsMargins(0, 0, 0, 0)
        self.env_layout.setSpacing(6)
        self.env_layout.setAlignment(Qt.AlignTop)
        scroll.setWidget(self.env_container)
        ec_lay.addWidget(scroll, 1)
        root.addWidget(env_card, 1)

        # ── Right Column: Dark Terminal Log Viewer ─────────────────────────
        log_card = QFrame()
        log_card.setStyleSheet("background-color: #0f172a; border-radius: 12px;")
        lc_lay = QVBoxLayout(log_card)
        lc_lay.setContentsMargins(16, 14, 16, 14)
        lc_lay.setSpacing(8)

        lh = QHBoxLayout()
        lt = QLabel("NHẬT KÝ HỆ THỐNG (Ẩn khóa API tự động)")
        lt.setStyleSheet("color: #94a3b8; font-weight: 700; font-size: 11px; background: transparent;")
        lh.addWidget(lt)
        lh.addStretch()
        lp = QLabel("app/data/logs/studio.log")
        lp.setStyleSheet("color: #64748b; font-size: 11px; background: transparent;")
        lh.addWidget(lp)

        btn_open = QPushButton("Mở tệp")
        btn_open.setStyleSheet(
            "background: #1e293b; color: #e2e8f0; border: 1px solid #334155; padding: 3px 8px; border-radius: 6px; font-size: 11px;"
        )
        btn_open.clicked.connect(lambda: os.startfile(str(LOG_FILE_PATH)) if LOG_FILE_PATH.exists() else None)
        lh.addWidget(btn_open)
        lc_lay.addLayout(lh)

        self.log_box = QPlainTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumBlockCount(2000)
        self.log_box.setStyleSheet(
            "background-color: #0f172a; color: #e2e8f0; border: none; "
            "font-family: Consolas, monospace; font-size: 12px;"
        )
        lc_lay.addWidget(self.log_box, 1)
        root.addWidget(log_card, 1)

        if LOG_FILE_PATH.exists():
            try:
                lines = LOG_FILE_PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
                self.log_box.setPlainText("\n".join(lines))
            except Exception:
                pass

        self._log_signal.connect(self._append_line, Qt.QueuedConnection)
        subscribe_ui_logs(lambda lvl, msg: self._log_signal.emit(lvl, msg))
        self.refresh_env()

    def _append_line(self, _level: str, line: str) -> None:
        self.log_box.appendPlainText(line)

    def refresh_env(self) -> None:
        while self.env_layout.count():
            item = self.env_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for st in check_environment():
            row = QFrame()
            if st.ready:
                row.setStyleSheet("background-color: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 8px;")
            else:
                row.setStyleSheet("background-color: #fffbeb; border: 1px solid #fde68a; border-radius: 8px;")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 6, 10, 6)

            lbl = QLabel(f"<b>{st.name}</b> — {st.cost_note}")
            lbl.setStyleSheet("color: #1e293b; font-size: 12px; background: transparent;")
            lbl.setToolTip(st.location)
            rl.addWidget(lbl, 1)

            if st.ready:
                ok_lbl = QLabel("Sẵn sàng ✓")
                ok_lbl.setStyleSheet("color: #047857; font-weight: 700; font-size: 11px; background: transparent;")
                rl.addWidget(ok_lbl)
            else:
                btn = QPushButton("Thiếu · Tải cài")
                btn.setObjectName("AmberBtn")
                btn.setFixedHeight(24)
                url = st.install_url
                btn.clicked.connect(lambda _=False, u=url: webbrowser.open(u))
                rl.addWidget(btn)
            self.env_layout.addWidget(row)

        # Cost disclosure cards (blue)
        cost_hdr = QLabel("Minh bạch chi phí theo dịch vụ:")
        cost_hdr.setStyleSheet("font-weight: 700; color: #1e293b; margin-top: 8px; background: transparent;")
        self.env_layout.addWidget(cost_hdr)

        for item in COST_DISCLOSURE:
            c_row = QFrame()
            c_row.setStyleSheet("background-color: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px;")
            cl = QVBoxLayout(c_row)
            cl.setContentsMargins(10, 6, 10, 6)
            cl.setSpacing(2)
            t1 = QLabel(f"<b>{item['service']}</b> — <span style='color:#1d4ed8'>{item['cost']}</span>")
            t1.setStyleSheet("font-size: 12px; color: #1e293b; background: transparent;")
            t2 = QLabel(item["step"])
            t2.setWordWrap(True)
            t2.setStyleSheet("font-size: 11px; color: #475569; background: transparent;")
            cl.addWidget(t1)
            cl.addWidget(t2)
            self.env_layout.addWidget(c_row)

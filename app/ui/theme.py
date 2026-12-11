"""Light-Clean Studio QSS Theme matching the HTML mockup (Warm Crimson Sidebar + Orange/Red Accents)."""

STUDIO_QSS = """
QMainWindow, QWidget {
    background-color: #f1f5f9;
    color: #1e293b;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

/* ── Top Bar ─────────────────────────────────────────────────────────────── */
QFrame#TopBar {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
}

QLabel#LogoTile {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #f97316, stop:1 #dc2626);
    color: #ffffff;
    font-weight: 800;
    font-size: 13px;
    border-radius: 8px;
}

QLabel#ExeBadge {
    background-color: #ffedd5;
    color: #c2410c;
    font-size: 10px;
    font-weight: 700;
    padding: 2px 6px;
    border-radius: 4px;
}

QPushButton#TopVoiceBtn {
    background-color: #fff7ed;
    border: 1px solid #fed7aa;
    color: #9a3412;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#TopVoiceBtn:hover { background-color: #ffedd5; }

QPushButton#TopGeminiBtn {
    background-color: #eff6ff;
    border: 1px solid #bfdbfe;
    color: #1e40af;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#TopGeminiBtn:hover { background-color: #dbeafe; }

QPushButton#TopOpenAIBtn {
    background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    color: #334155;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#TopOpenAIBtn:hover { background-color: #f1f5f9; }

QPushButton#StatusPill {
    background-color: #ecfdf5;
    border: 1px solid #a7f3d0;
    color: #047857;
    border-radius: 14px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 700;
}
QPushButton#StatusPill:hover { background-color: #d1fae5; }

/* ── Warm Crimson Sidebar ────────────────────────────────────────────────── */
QFrame#Sidebar {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #6b1d14, stop:0.5 #7c2318, stop:1 #52150e);
    border: none;
}

QFrame#Sidebar QLabel {
    background: transparent;
    color: #fed7aa;
}

QPushButton#NavBtn {
    text-align: left;
    padding: 9px 12px;
    border: none;
    border-radius: 8px;
    background-color: transparent;
    color: #fed7aa;
    font-size: 13px;
    font-weight: 500;
}
QPushButton#NavBtn:hover {
    background-color: rgba(255, 255, 255, 0.09);
    color: #ffffff;
}
QPushButton#NavBtn[active="true"] {
    background-color: rgba(255, 255, 255, 0.18);
    color: #ffffff;
    font-weight: 700;
}

QFrame#SysStatusBox {
    background-color: rgba(0, 0, 0, 0.28);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 12px;
}

QPushButton#SidebarPauseBtn {
    background-color: rgba(255, 255, 255, 0.12);
    border: 1px solid rgba(255, 255, 255, 0.16);
    color: #ffffff;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#SidebarPauseBtn:hover {
    background-color: rgba(255, 255, 255, 0.22);
}

/* ── Cards & Panels ──────────────────────────────────────────────────────── */
QFrame#Card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}

QFrame#SubCard {
    background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}

QFrame#AmberCard {
    background-color: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 10px;
}

QFrame#IndigoCard {
    background-color: #eef2ff;
    border: 1px solid #c7d2fe;
    border-radius: 10px;
}

QFrame#WarningBar {
    background-color: #fffbeb;
    border: 1px solid #fcd34d;
    border-radius: 10px;
}

/* ── Buttons ─────────────────────────────────────────────────────────────── */
QPushButton {
    background-color: #f1f5f9;
    color: #334155;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px 12px;
    font-weight: 600;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #e2e8f0;
}
QPushButton:disabled {
    background-color: #f8fafc;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QPushButton#OrangeBtn {
    background-color: #ea580c;
    border: 1px solid #ea580c;
    color: #ffffff;
}
QPushButton#OrangeBtn:hover { background-color: #c2410c; }

QPushButton#AmberBtn {
    background-color: #f59e0b;
    border: 1px solid #f59e0b;
    color: #ffffff;
}
QPushButton#AmberBtn:hover { background-color: #d97706; }

QPushButton#PrimaryBtn {
    background-color: #2563eb;
    border: 1px solid #2563eb;
    color: #ffffff;
}
QPushButton#PrimaryBtn:hover { background-color: #1d4ed8; }

QPushButton#SuccessBtn {
    background-color: #059669;
    border: 1px solid #059669;
    color: #ffffff;
}
QPushButton#SuccessBtn:hover { background-color: #047857; }

QPushButton#DangerBtn {
    background-color: #dc2626;
    border: 1px solid #dc2626;
    color: #ffffff;
}
QPushButton#DangerBtn:hover { background-color: #b91c1c; }

QPushButton#DangerSoftBtn {
    background-color: #fef2f2;
    border: 1px solid #fecaca;
    color: #b91c1c;
}
QPushButton#DangerSoftBtn:hover { background-color: #fee2e2; }

QPushButton#DarkBtn {
    background-color: #1e293b;
    border: 1px solid #1e293b;
    color: #ffffff;
}
QPushButton#DarkBtn:hover { background-color: #0f172a; }

/* ── Inputs & Tables ─────────────────────────────────────────────────────── */
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #ffffff;
    color: #1e293b;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 5px 8px;
    font-size: 12px;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border-color: #ea580c;
}

QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    gridline-color: #e2e8f0;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    selection-background-color: #ffedd5;
    selection-color: #9a3412;
}
QHeaderView::section {
    background-color: #f8fafc;
    color: #475569;
    padding: 7px 8px;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    font-weight: 700;
    font-size: 12px;
}

QTabWidget::pane {
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    background-color: #ffffff;
}
QTabBar::tab {
    background-color: #e2e8f0;
    color: #475569;
    padding: 7px 14px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    margin-right: 4px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #ea580c;
    color: #ffffff;
}

QLabel#SectionTitle {
    font-size: 15px;
    font-weight: 700;
    color: #0f172a;
    background: transparent;
}

QLabel#MutedText {
    font-size: 11px;
    color: #64748b;
    background: transparent;
}

QLabel#BadgeOk {
    background-color: #d1fae5;
    color: #065f46;
    padding: 3px 10px;
    border-radius: 10px;
    font-weight: 700;
    font-size: 11px;
}

QLabel#BadgeWarn {
    background-color: #fef3c7;
    color: #92400e;
    padding: 3px 10px;
    border-radius: 10px;
    font-weight: 700;
    font-size: 11px;
}

QLabel#BadgeErr {
    background-color: #fee2e2;
    color: #991b1b;
    padding: 4px 10px;
    border-radius: 8px;
    font-weight: 600;
    font-size: 12px;
}

QScrollArea {
    background: transparent;
    border: none;
}
"""

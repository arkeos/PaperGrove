"""Tema visual (claro, sóbrio, com um acento azul)."""

ACCENT = "#2457c5"

STYLESHEET = f"""
* {{ font-size: 10pt; }}
QMainWindow, QWidget {{ background: #f6f7f9; color: #1f2430; }}
QToolBar#options {{ background: #fbfcfd; padding: 2px 6px; }}
QToolBar {{ background: #ffffff; border: none; border-bottom: 1px solid #e1e4ea; padding: 6px; spacing: 6px; }}
QToolBar QLabel, QToolBar QCheckBox, QToolBar QWidget#spacer {{ background: transparent; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid #9aa2b1; border-radius: 3px; background: #ffffff; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QToolBar QToolButton {{ padding: 5px 9px; border: 1px solid transparent; border-radius: 6px; }}
QToolBar QToolButton:focus {{ border-color: {ACCENT}; }}
QToolBar QToolButton:hover {{ background: #eef2fb; }}
QToolBar QToolButton:disabled {{ color: #9aa2b1; }}
QLineEdit, QPlainTextEdit {{ background: #ffffff; border: 1px solid #d5d9e2; border-radius: 6px; padding: 5px 7px; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {ACCENT}; }}
QPushButton {{ background: #ffffff; border: 1px solid #d5d9e2; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover, QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #9aa2b1; }}
QComboBox:disabled, QSpinBox:disabled, QCheckBox:disabled, QLineEdit:disabled {{ color: #9aa2b1; }}
QCheckBox::indicator:checked:disabled {{ background: #a9b8dc; border-color: #a9b8dc; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: 1px solid {ACCENT}; font-weight: 600; padding: 7px 15px; }}
QPushButton#primary:focus {{ border: 2px solid #13306e; padding: 6px 14px; }}
QPushButton#primary:hover {{ background: #1c47a6; }}
QPushButton#primary:disabled {{ background: #a9b8dc; border-color: #a9b8dc; }}
QListWidget#groups {{ background: #ffffff; border: none; border-right: 1px solid #e1e4ea; padding: 6px; }}
QListWidget#groups::item {{ padding: 10px; border-radius: 8px; margin: 2px 0; }}
QListWidget#groups::item:selected {{ background: #e5ecfb; color: #13306e; }}
QListWidget#groups::item:hover:!selected {{ background: #f1f3f7; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ padding: 8px 14px; background: transparent; border: none; color: #5b6475; max-width: 320px; }}
QTabBar::tab:selected {{ color: {ACCENT}; border-bottom: 2px solid {ACCENT}; font-weight: 600; }}
QTableView {{ background: #ffffff; alternate-background-color: #f9fafc; border: 1px solid #e1e4ea; border-radius: 8px;
              selection-background-color: #dfe8fb; selection-color: #13306e; }}
QHeaderView::section {{ background: #ffffff; border: none; border-bottom: 1px solid #e1e4ea; padding: 6px; font-weight: 600; color: #5b6475; }}
QLabel#panelTitle {{ font-size: 13pt; font-weight: 600; padding: 4px 0; }}
QLabel#hint {{ color: #6b7385; }}
QLabel#welcome {{ color: #3a4150; }}
QLabel#placeholder {{ color: #8a92a3; }}
QScrollArea {{ border: none; }}
QProgressBar {{ border: none; background: #e1e4ea; border-radius: 3px; height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QSplitter::handle {{ background: #e1e4ea; width: 1px; }}
QStatusBar {{ background: #ffffff; border-top: 1px solid #e1e4ea; color: #5b6475; }}
"""

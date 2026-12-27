"""Tema visual (claro, sóbrio, com um acento azul)."""

import re
from pathlib import Path

ACCENT = "#2457c5"
BORDER = "#80889a"  # contorno dos controlos: 3,3:1 sobre o fundo (referência: 3:1)
MUTED = "#646c7e"  # texto secundário: mais de 4,5:1 sobre o fundo
_ASSETS = (Path(__file__).resolve().parent.parent / "assets").as_posix()

STYLESHEET = f"""
* {{ font-size: 10pt; }}
QMainWindow, QWidget {{ background: #f6f7f9; color: #1f2430; }}
QToolBar#options {{ background: #fbfcfd; padding: 2px 6px; }}
QToolBar {{ background: #ffffff; border: none; border-bottom: 1px solid #e1e4ea; padding: 6px; spacing: 6px; }}
QToolBar QLabel, QToolBar QCheckBox, QToolBar QWidget#spacer {{ background: transparent; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {BORDER}; border-radius: 3px; background: #ffffff; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url("{_ASSETS}/check.png"); }}
QCheckBox:focus {{ color: {ACCENT}; }}
QComboBox, QSpinBox {{ background: #ffffff; border: 1px solid {BORDER}; border-radius: 6px; padding: 3px 6px; }}
QComboBox:focus, QSpinBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox::down-arrow {{ image: url("{_ASSETS}/down.png"); width: 12px; height: 12px; }}
QSpinBox {{ padding-right: 18px; }}
QSpinBox::up-button, QSpinBox::down-button {{ border: none; width: 16px; background: transparent; }}
QSpinBox::up-arrow {{ image: url("{_ASSETS}/up.png"); width: 9px; height: 9px; }}
QSpinBox::down-arrow {{ image: url("{_ASSETS}/down.png"); width: 9px; height: 9px; }}
QSpinBox#page {{ padding-right: 6px; }}
QSpinBox QLineEdit {{ border: none; padding: 0; background: transparent; }}
QToolBar QToolButton {{ padding: 5px 9px; border: 1px solid transparent; border-radius: 6px; }}
QToolBar QToolButton:focus {{ border-color: {ACCENT}; }}
QToolBar QToolButton:hover {{ background: #eef2fb; }}
QToolBar QToolButton:disabled {{ color: #9aa2b1; }}
QToolBar QToolButton[pending="true"] {{ background: {ACCENT}; color: #ffffff; }}
QLineEdit, QPlainTextEdit {{ placeholder-text-color: {MUTED}; background: #ffffff; border: 1px solid {BORDER}; border-radius: 6px; padding: 5px 7px; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {ACCENT}; }}
QPushButton {{ background: #ffffff; border: 1px solid {BORDER}; border-radius: 6px; padding: 6px 12px; }}
QPushButton:hover, QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #9aa2b1; border-color: #c9ced8; }}
PreviewPanel QToolButton {{ background: #ffffff; border: 1px solid {BORDER}; border-radius: 6px; padding: 4px 8px; }}
PreviewPanel QToolButton:hover, PreviewPanel QToolButton:focus {{ border-color: {ACCENT}; }}
PreviewPanel QToolButton:disabled {{ color: #9aa2b1; border-color: #c9ced8; }}
QComboBox:disabled, QSpinBox:disabled, QCheckBox:disabled, QLineEdit:disabled {{ color: #9aa2b1; }}
QCheckBox::indicator:checked:disabled {{ background: #a9b8dc; border-color: #a9b8dc; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: 1px solid {ACCENT}; font-weight: 600; padding: 7px 15px; }}
QPushButton#primary:focus {{ border: 2px solid #13306e; padding: 6px 14px; }}
QPushButton#primary:hover {{ background: #1c47a6; }}
QPushButton#primary:disabled {{ background: #a9b8dc; border-color: #a9b8dc; }}
QPushButton#results {{ text-align: left; margin: 6px 6px 0 6px; }}
QPushButton#results:checked {{ background: #e5ecfb; color: #13306e; border-color: {ACCENT}; }}
QListWidget#groups {{ background: #ffffff; border: none; border-right: 1px solid #e1e4ea; border-radius: 0; padding: 6px; outline: 0; }}
QListWidget#groups::item {{ padding: 10px; border: 1px solid transparent; border-radius: 8px; margin: 2px 0; }}
QListWidget#groups::item:selected {{ background: #e5ecfb; color: #13306e; }}
QListWidget#groups::item:selected:focus {{ border-color: {ACCENT}; }}
QListWidget#groups::item:hover:!selected {{ background: #f1f3f7; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ padding: 8px 14px; background: transparent; border: none; color: #5b6475; max-width: 320px; }}
QTabBar::tab:selected {{ color: {ACCENT}; border-bottom: 2px solid {ACCENT}; font-weight: 600; }}
QTreeView, QListWidget {{ background: #ffffff; alternate-background-color: #f9fafc; border: 1px solid #e1e4ea;
             border-radius: 8px; selection-background-color: #dfe8fb; selection-color: #13306e; }}
QTreeView::item {{ padding: 3px 0; }}
QTreeView::item:selected {{ background: #dfe8fb; color: #13306e; }}
QTreeView:focus, QListWidget:focus, QTableView:focus {{ border-color: {ACCENT}; }}
QTableView {{ background: #ffffff; alternate-background-color: #f9fafc; border: 1px solid #e1e4ea; border-radius: 8px;
              selection-background-color: #dfe8fb; selection-color: #13306e; }}
QHeaderView::section {{ background: #ffffff; border: none; border-bottom: 1px solid #e1e4ea; padding: 6px; font-weight: 600; color: #5b6475; }}
QLabel#panelTitle {{ font-size: 13pt; font-weight: 600; padding: 4px 0; }}
QLabel#hint {{ color: {MUTED}; }}
QLabel#welcome {{ color: #3a4150; }}
QLabel#placeholder {{ color: {MUTED}; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
QScrollBar::handle {{ background: {BORDER}; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical {{ min-height: 28px; }}
QScrollBar::handle:horizontal {{ min-width: 28px; }}
QScrollBar::handle:hover {{ background: #5b6475; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QWidget#banner {{ background: #fff4d6; border-bottom: 1px solid #d9a514; }}
QWidget#banner QLabel {{ background: transparent; color: #4a3800; }}
QProgressBar {{ border: none; background: #e1e4ea; border-radius: 3px; height: 6px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QSplitter::handle {{ background: #e1e4ea; width: 1px; }}
QStatusBar {{ background: #ffffff; border-top: 1px solid #e1e4ea; color: #5b6475; }}
"""


def stylesheet(rtl: bool = False) -> str:
    """O tema; nas línguas da direita para a esquerda, com os lados trocados."""
    if not rtl:
        return STYLESHEET
    swap = {"left": "right", "right": "left"}
    mirrored = re.sub(r"\b(padding|border)-(left|right)(?=:)", lambda m: f"{m[1]}-{swap[m[2]]}", STYLESHEET)
    # Sem isto, os botões com menu ficavam sem a seta.
    return mirrored + f"""
QPushButton::menu-indicator {{ image: url("{_ASSETS}/down.png"); width: 10px; height: 10px;
                              subcontrol-origin: padding; subcontrol-position: center right; right: 4px; }}
"""

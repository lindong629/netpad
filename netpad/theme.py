"""主题配色：参考豆包桌面端的柔和中性色 + 低饱和语法色。

浅色：暖白面板、浅灰工作区、靛蓝强调色，尽量少用纯黑纯白对比。
深色：近黑的蓝灰底、分层面板、柔和彩色关键字，长时间看配置不刺眼。
"""

import os
import sys

def asset_path(name: str) -> str:
    """返回资源文件的绝对路径；打包后优先查 _MEIPASS。"""
    roots = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")]
    base = getattr(sys, "_MEIPASS", "")
    if base:
        roots.append(os.path.join(base, "assets"))
    for root in roots:
        path = os.path.join(root, name)
        if os.path.exists(path):
            return path
    return ""


def _asset_url(name: str) -> str:
    path = asset_path(name)
    return 'url("' + path.replace("\\", "/") + '")' if path else "none"


LIGHT = {
    "name": "浅色",
    "bg": "#FFFFFF",
    "fg": "#3F3F3F",
    "sel_bg": "#DDE3EA",
    "sel_fg": "#1F2328",
    "caret": "#3E6B9E",
    "caret_line": "#F5F7FA",
    "margin_bg": "#F1F3F5",
    "margin_fg": "#B3B9C1",
    "margin_line": "#E3E6EA",
    "fold_bg": "#ECEEF1",
    "fold_fg": "#9BA1A9",
    "indent": "#E1E5EA",
    "whitespace": "#C3C9D1",
    "edge": "#E2E6EA",
    "brace_good": "#1F8A5B",
    "brace_bad": "#D64545",
    "ui_bg": "#EBEDEF",
    "ui_panel": "#FFFFFF",
    "ui_border": "#CDD2D9",
    "ui_text": "#404040",
    "ui_accent": "#3E6B9E",
    "ui_hover": "#DFE3E8",
    "tab_rule": "#B8C0CA",
    "tab_text": "#737373",
    "tab_close": "tab-close.png",
    "tab_close_hover": "tab-close-hover.png",
    "chevron": "chevron-down.png",
    "lex": {
        "default": "#3F3F3F",
        "keyword": "#2E5FC0",
        "keyword2": "#8250C4",
        "builtin": "#0B7285",
        "comment": "#8A919C",
        "string": "#0E8A62",
        "number": "#B25E09",
        "operator": "#6B7280",
        "func": "#1F6FD0",
        "cls": "#2B3A55",
        "decorator": "#A05A00",
        "identifier": "#3F3F3F",
        "ip": "#C0392B",
        "prompt": "#7A5AF8",
        "error": "#D64545",
        "tag": "#1A7F4B",
        "attr": "#6E4AC9",
        "value": "#0A5C9B",
    },
}

DARK = {
    "name": "深色",
    "bg": "#1B1D21",
    "fg": "#E4E7EC",
    "sel_bg": "#2E3A5C",
    "sel_fg": "#FFFFFF",
    "caret": "#8FA6FF",
    "caret_line": "#22252B",
    "margin_bg": "#17191C",
    "margin_fg": "#6F7682",
    "margin_line": "#24272C",
    "fold_bg": "#202329",
    "fold_fg": "#6F7682",
    "indent": "#2A2E35",
    "whitespace": "#474D57",
    "edge": "#2B2F36",
    "brace_good": "#56C08D",
    "brace_bad": "#F0736B",
    "ui_bg": "#161719",
    "ui_panel": "#1D1F23",
    "ui_border": "#2A2D33",
    "ui_text": "#E4E7EC",
    "ui_accent": "#6C8CFF",
    "ui_hover": "#262A31",
    "tab_rule": "#6C8CFF",
    "tab_text": "#7A828E",
    "tab_close": "tab-close-dark.png",
    "tab_close_hover": "tab-close-hover-dark.png",
    "chevron": "chevron-down-dark.png",
    "lex": {
        "default": "#E4E7EC",
        "keyword": "#93A9FF",
        "keyword2": "#C7A4FF",
        "builtin": "#63D4E0",
        "comment": "#7A828E",
        "string": "#8FD9A8",
        "number": "#E8B06A",
        "operator": "#B4BAC4",
        "func": "#7CC7FF",
        "cls": "#EAEDF2",
        "decorator": "#E8B06A",
        "identifier": "#E4E7EC",
        "ip": "#FFA36B",
        "prompt": "#C7A4FF",
        "error": "#FF7A70",
        "tag": "#8FD9A8",
        "attr": "#C7A4FF",
        "value": "#9CCBFF",
    },
}

THEMES = {"light": LIGHT, "dark": DARK}


def qss(p: dict) -> str:
    """根据配色生成界面样式表（圆角、轻边框、豆包式中性界面）。"""
    return f"""
QWidget {{ background: {p['ui_bg']}; color: {p['ui_text']}; font-size: 13px; }}
QMainWindow, QDialog {{ background: {p['ui_bg']}; }}
QMenuBar {{ background: {p['ui_bg']}; border: none; padding: 3px 6px; }}
QMenuBar::item {{ padding: 5px 10px; background: transparent; border-radius: 6px; }}
QMenuBar::item:selected {{ background: {p['ui_hover']}; }}
QMenu {{ background: {p['ui_panel']}; border: 1px solid {p['ui_border']}; border-radius: 8px; padding: 6px; }}
QMenu::item {{ padding: 7px 26px 7px 22px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p['ui_hover']}; }}
QMenu::separator {{ height: 1px; background: {p['ui_border']}; margin: 5px 10px; }}
QToolBar {{ background: {p['ui_bg']}; border: none; border-bottom: 1px solid {p['ui_border']};
    spacing: 4px; padding: 5px 8px; }}
QToolBar::separator {{ width: 1px; background: {p['ui_border']}; margin: 3px 6px; }}

QWidget#findPanel {{ background: {p['ui_bg']}; border-top: 1px solid {p['ui_border']}; }}
QPushButton#findBtn {{ padding: 5px 10px; }}
QLabel#findStatus {{ color: {p['ui_text']}; font-size: 12px; padding-left: 2px; }}
QToolButton {{ background: transparent; border: none; border-radius: 8px; padding: 5px 9px; color: {p['ui_text']}; }}
QToolButton:hover {{ background: {p['ui_hover']}; }}
QToolButton:pressed {{ background: {p['ui_border']}; }}
QToolButton:checked {{ background: {p['ui_accent']}; color: #FFFFFF; }}
QToolButton::menu-indicator {{ image: none; }}
QTabWidget::pane {{ border: none; background: {p['ui_panel']}; }}
QTabBar {{ background: {p['ui_bg']}; border-bottom: 1px solid {p['ui_border']}; }}
QTabBar::tab {{ background: {p['ui_bg']}; color: {p['tab_text']}; border: none;
    border-right: 1px solid {p['ui_border']}; padding: 5px 7px; margin: 0; border-radius: 0; }}
QTabBar::tab:selected {{ background: {p['ui_panel']}; color: {p['ui_text']};
    border-bottom: 2px solid {p['tab_rule']}; }}
QTabBar::tab:hover:!selected {{ background: {p['ui_hover']}; }}
QToolButton#tabClose {{ background: transparent; border: none; padding: 0; margin: 0; border-radius: 5px; }}
QToolButton#tabClose:hover {{ background: rgba(229, 72, 77, 0.14); }}
QToolButton#tabClose:pressed {{ background: rgba(229, 72, 77, 0.24); }}
QStatusBar {{ background: {p['ui_bg']}; border-top: 1px solid {p['ui_border']}; }}
QStatusBar::item {{ border: none; }}
QLabel#statusCell {{ padding: 3px 9px; color: {p['ui_text']}; font-size: 12px; }}
QLineEdit, QSpinBox, QComboBox, QFontComboBox, QPlainTextEdit {{
    background: {p['ui_panel']}; border: 1px solid {p['ui_border']}; border-radius: 8px;
    padding: 5px 8px; selection-background-color: {p['ui_accent']}; selection-color: #FFFFFF; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QFontComboBox:focus {{ border: 1px solid {p['ui_accent']}; }}

QComboBox::drop-down {{ subcontrol-origin: border; subcontrol-position: center right; width: 20px; border: none; background: transparent; }}
QComboBox::down-arrow {{ image: {_asset_url(p["chevron"])}; width: 14px; height: 14px; }}
QPushButton {{ background: {p['ui_panel']}; border: 1px solid {p['ui_border']}; border-radius: 8px;
    padding: 6px 16px; }}
QPushButton:hover {{ background: {p['ui_hover']}; border-color: {p['ui_accent']}; }}
QPushButton:pressed {{ background: {p['ui_border']}; }}
QPushButton#primary {{ background: {p['ui_accent']}; color: #FFFFFF; border: none; }}
QPushButton#primary:hover {{ background: {p['ui_accent']}; }}
QCheckBox, QRadioButton {{ spacing: 7px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 15px; height: 15px; }}
QGroupBox {{ border: 1px solid {p['ui_border']}; border-radius: 10px; margin-top: 10px; padding-top: 8px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 5px; color: {p['ui_text']}; }}
QListWidget, QTreeWidget, QTableWidget {{ background: {p['ui_panel']}; border: 1px solid {p['ui_border']};
    border-radius: 8px; }}
QSplitter::handle {{ background: {p['ui_border']}; }}
QScrollBar:vertical {{ background: transparent; width: 11px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p['ui_border']}; min-height: 30px; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical:hover {{ background: {p['ui_accent']}; }}
QScrollBar:horizontal {{ background: transparent; height: 11px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {p['ui_border']}; min-width: 30px; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:horizontal:hover {{ background: {p['ui_accent']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {p['ui_panel']}; color: {p['ui_text']}; border: 1px solid {p['ui_border']};
    border-radius: 6px; padding: 5px 8px; }}
"""

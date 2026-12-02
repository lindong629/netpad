"""NetPad 主窗口：菜单、工具栏、多标签、查找替换、会话恢复。"""

from __future__ import annotations

import json
import os

from . import __version__

from PyQt6.QtCore import QEvent, QSettings, QSize, Qt, QTimer, QUrl
from PyQt6.QtGui import QAction, QActionGroup, QDesktopServices, QFont, QIcon, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabBar,
    QTabWidget,
    QTextBrowser,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from PyQt6 import sip
from PyQt6.Qsci import QsciScintilla

from . import backups, jsontools, lexers
from .docio import ENCODINGS, read_text_file, write_text_file
from .editor import Editor
from .finder import FindPanel
from .lexers import LANGUAGES, LANG_ORDER, detect_language
from .theme import THEMES, asset_path, qss

ORG = "NetPad"
APP = "NetPad"
MAX_RECENT = 12


class TabCloseButton(QToolButton):
    """标签关闭键：始终显示，悬停时换成红色图标。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._normal = QIcon()
        self._hover = QIcon()

    def set_icons(self, normal: QIcon, hover: QIcon) -> None:
        self._normal = normal
        self._hover = hover
        self.setIcon(normal)

    def enterEvent(self, event) -> None:
        if not self._hover.isNull():
            self.setIcon(self._hover)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.setIcon(self._normal)
        super().leaveEvent(event)

DEFAULTS = {
    "font_family": "",
    "font_size": 13,
    "tab_width": 4,
    "use_spaces": True,
    "theme": "light",
    "wrap": False,
    "line_numbers": True,
    "show_whitespace": False,
    "show_eol": False,
    "folding": True,
    "indent_guides": True,
    "auto_indent": True,
    "auto_detect": True,
    "restore_session": True,
    "snapshot": True,
    "recent": [],
    "session": "",
    "geometry": "",
    "center_migrated": False,
}

EOL_LABELS = {"crlf": "Windows (CRLF)", "lf": "Unix (LF)", "cr": "Mac (CR)"}
EOL_MODES = {
    "crlf": QsciScintilla.EolMode.EolWindows,
    "lf": QsciScintilla.EolMode.EolUnix,
    "cr": QsciScintilla.EolMode.EolMac,
}


def load_settings() -> dict:
    store = QSettings(ORG, APP)
    values = dict(DEFAULTS)
    for key, default in DEFAULTS.items():
        value = store.value(key, default)
        if isinstance(default, bool):
            values[key] = str(value).lower() in ("true", "1", "yes") if not isinstance(value, bool) else value
        elif isinstance(default, int):
            try:
                values[key] = int(value)
            except (TypeError, ValueError):
                values[key] = default
        elif isinstance(default, list):
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except json.JSONDecodeError:
                    value = []
            values[key] = list(value or [])
        else:
            values[key] = value if value is not None else default
    return values


def save_settings(settings: dict) -> None:
    store = QSettings(ORG, APP)
    for key, value in settings.items():
        if isinstance(value, list):
            store.setValue(key, json.dumps(value))
        else:
            store.setValue(key, value)


def dialog_buttons() -> QDialogButtonBox:
    """返回统一使用中文按钮的确定/取消栏。"""
    box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    box.button(QDialogButtonBox.StandardButton.Ok).setText("确定")
    box.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
    return box


class PairDialog(QDialog):
    """简单双输入框对话框。"""

    def __init__(self, parent, title: str, label1: str, label2: str, v1: str = "", v2: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.edit1 = QLineEdit(v1)
        self.edit2 = QLineEdit(v2)
        form.addRow(label1, self.edit1)
        form.addRow(label2, self.edit2)
        layout.addLayout(form)
        buttons = dialog_buttons()
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, str]:
        return self.edit1.text(), self.edit2.text()


class AppendDialog(QDialog):
    """在选中行末统一追加文本。"""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("在选中行末追加")
        self.setMinimumWidth(360)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("例如：5")
        form.addRow("追加内容：", self.edit)
        root.addLayout(form)
        self.chk_space = QCheckBox("非空行自动补一个空格")
        self.chk_space.setChecked(True)
        root.addWidget(self.chk_space)
        buttons = dialog_buttons()
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def values(self) -> tuple[str, bool]:
        return self.edit.text(), self.chk_space.isChecked()


class SettingsDialog(QDialog):
    def __init__(self, parent, settings: dict):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("设置")
        self.setMinimumWidth(380)
        root = QVBoxLayout(self)
        form = QFormLayout()

        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(QFont(settings.get("font_family") or lexers.mono_font().family()))
        form.addRow("字体", self.font_combo)
        self.size_spin = QSpinBox()
        self.size_spin.setRange(9, 32)
        self.size_spin.setValue(settings.get("font_size", 13))
        form.addRow("字号", self.size_spin)
        self.tab_spin = QSpinBox()
        self.tab_spin.setRange(1, 16)
        self.tab_spin.setValue(settings.get("tab_width", 4))
        form.addRow("Tab 宽度", self.tab_spin)
        self.chk_spaces = QCheckBox("用空格代替 Tab")
        self.chk_spaces.setChecked(settings.get("use_spaces", True))
        form.addRow("", self.chk_spaces)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("浅色", "light")
        self.theme_combo.addItem("深色", "dark")
        self.theme_combo.setCurrentIndex(0 if settings.get("theme") == "light" else 1)
        form.addRow("主题", self.theme_combo)
        root.addLayout(form)

        self.checks = {}
        for key, text in (
            ("line_numbers", "显示行号"),
            ("wrap", "自动换行"),
            ("folding", "代码折叠"),
            ("indent_guides", "缩进参考线"),
            ("show_whitespace", "显示空白字符"),
            ("show_eol", "显示换行符"),
            ("auto_indent", "自动缩进"),
            ("auto_detect", "打开文件时自动识别语言"),
            ("restore_session", "启动时恢复上次的标签页"),
            ("snapshot", "退出时保留未保存内容（下次启动恢复）"),
        ):
            chk = QCheckBox(text)
            chk.setChecked(bool(settings.get(key, DEFAULTS[key])))
            self.checks[key] = chk
            root.addWidget(chk)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def result_settings(self) -> dict:
        out = {
            "font_family": self.font_combo.currentFont().family(),
            "font_size": self.size_spin.value(),
            "tab_width": self.tab_spin.value(),
            "use_spaces": self.chk_spaces.isChecked(),
            "theme": self.theme_combo.currentData(),
        }
        for key, chk in self.checks.items():
            out[key] = chk.isChecked()
        return out


class MainWindow(QMainWindow):
    def __init__(self, files: list[str] | None = None):
        super().__init__()
        self.settings = load_settings()
        self.palette_key = self.settings.get("theme", "light")
        self.palette = THEMES.get(self.palette_key, THEMES["light"])
        lexers.set_current_palette(self.palette)
        lexers.FONT_FAMILY = self.settings.get("font_family") or ""
        self._untitled = 0
        self._closing_all = False

        self.setWindowTitle("NetPad")
        self.setMinimumSize(640, 420)
        self.resize(1280, 820)
        self._build_central()
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        self._build_statusbar()
        self.apply_theme(self.palette_key, persist=False)
        self._restore_geometry()

        opened = 0
        for path in files or []:
            if os.path.isfile(path):
                self.open_path(path)
                opened += 1
        if not opened:
            self._restore_session()

        self._snapshot_timer = QTimer(self)
        self._snapshot_timer.setInterval(20000)
        self._snapshot_timer.timeout.connect(self._autosave_snapshot)
        if self.settings.get("restore_session", True):
            self._snapshot_timer.start()

    # ------------------------------------------------------------------ 构建
    def _build_central(self) -> None:
        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.tabs = QTabWidget(self)
        # 用自绘 QToolButton 作关闭键：macOS 原生关闭键只在悬停时出现，且 QSS 下容易消失
        self.tabs.setTabsClosable(False)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.tabBarDoubleClicked.connect(lambda i: self.close_tab(i) if i >= 0 else None)
        self.tabs.tabBar().installEventFilter(self)
        layout.addWidget(self.tabs, 1)

        self.find_panel = FindPanel(self.current_editor, self)
        self.find_panel.setVisible(False)
        layout.addWidget(self.find_panel)
        self.setCentralWidget(central)
        self.setAcceptDrops(True)
        # 编辑器/页签等子控件会先吃掉拖放事件，只靠窗口自身收不到 Finder 拖入的文件
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    def _build_actions(self) -> None:
        A = self._action

        self.act_new = A("新建", self.new_file, "Ctrl+N")
        self.act_open = A("打开…", self.open_dialog, "Ctrl+O")
        self.act_reload = A("重新载入", self.reload_current, "Ctrl+Shift+R")
        self.act_save = A("保存", self.save_current, "Ctrl+S")
        self.act_save_as = A("另存为…", lambda: self.save_current(save_as=True), "Ctrl+Shift+S")
        self.act_save_all = A("全部保存", self.save_all, "Ctrl+Shift+Alt+S")
        self.act_close_tab = A("关闭标签页", self.close_current_tab, "Ctrl+W")
        self.act_close_all = A("关闭全部", self.close_all_tabs)
        self.act_print = A("打印…", self.print_current, "Ctrl+P")
        self.act_exit = A("退出", self.close, "Ctrl+Q")

        self.act_undo = A("撤销", self._undo, "Ctrl+Z")
        self.act_redo = A("重做", self._redo, "Ctrl+Shift+Z")
        self.act_cut = A("剪切", lambda: self._call("cut"), "Ctrl+X")
        self.act_copy = A("复制", lambda: self._call("copy"), "Ctrl+C")
        self.act_paste = A("粘贴", lambda: self._call("paste"), "Ctrl+V")
        self.act_select_all = A("全选", lambda: self._call("selectAll"), "Ctrl+A")
        self.act_duplicate = A("复制当前行", lambda: self._call("duplicate_line"), "Ctrl+D")
        self.act_delete_line = A("删除当前行", lambda: self._call("delete_line"), "Ctrl+Shift+K")
        self.act_cut_line = A("剪切当前行", lambda: self.current_editor() and self.current_editor().SendScintilla(QsciScintilla.SCI_LINECUT), "Ctrl+L")
        self.act_move_up = A("上移行", lambda: self._call("move_lines", True), "Ctrl+Shift+Up")
        self.act_move_down = A("下移行", lambda: self._call("move_lines", False), "Ctrl+Shift+Down")
        self.act_join = A("合并行", lambda: self._call("join_lines"), "Ctrl+J")
        self.act_comment = A("行注释 / 取消注释", self.toggle_comment, "Ctrl+/")
        self.act_upper = A("转大写", lambda: self._call("convert_case", "upper"), "Ctrl+Shift+U")
        self.act_lower = A("转小写", lambda: self._call("convert_case", "lower"), "Ctrl+U")
        self.act_title = A("首字母大写", lambda: self._call("convert_case", "title"))
        self.act_trim = A("去除行尾空白", lambda: self._call("strip_trailing_spaces"), "Ctrl+Shift+T")
        self.act_trim_lead = A("去除行首空白", lambda: self._call("strip_leading_spaces"))
        self.act_tabs_to_spaces = A("Tab 转空格", lambda: self._call("tabs_to_spaces", self.settings["tab_width"]))
        self.act_spaces_to_tabs = A("空格转 Tab", lambda: self._call("spaces_to_tabs", self.settings["tab_width"]))
        self.act_goto = A("转到行…", self.goto_line, "Ctrl+G")
        self.act_autocomplete = A("单词补全", self.auto_complete, "Ctrl+Shift+Space")
        self.act_bookmark = A("切换书签", lambda: self._call("toggle_bookmark"), "Ctrl+F2")
        self.act_bookmark_next = A("下一个书签", lambda: self._call("goto_next_bookmark", True), "F2")
        self.act_bookmark_prev = A("上一个书签", lambda: self._call("goto_next_bookmark", False), "Shift+F2")

        self.act_find = A("查找…", lambda: self.show_find(False), "Ctrl+F")
        self.act_replace = A("替换…", lambda: self.show_find(True), "Ctrl+H")
        self.act_find_next = A("查找下一个", lambda: self.find_panel.find_next(True), "F3")
        self.act_find_prev = A("查找上一个", lambda: self.find_panel.find_next(False), "Shift+F3")

        self.act_col_mode = A("列块模式", self.toggle_column_mode, "Ctrl+Shift+A", checkable=True)
        self.act_col_left = A("在列选区左侧插入文本…", lambda: self.column_insert("before"))
        self.act_col_right = A("在列选区右侧插入文本…", lambda: self.column_insert("after"))
        self.act_col_delete = A("删除列选区", lambda: self.column_delete())
        self.act_col_replace = A("替换列选区…", self.column_replace)
        self.act_col_fill = A("用字符填充列选区…", self.column_fill)
        self.act_col_multicaret = A("列选区转多光标", lambda: self.column_multicaret(), "Ctrl+Shift+M")
        self.act_col_copy = A("复制列选区文本", self.column_copy, "Ctrl+Shift+C")

        self.act_sort = A("排序（升序）", lambda: self._call("sort_lines", False), "Ctrl+Alt+1")
        self.act_sort_desc = A("排序（降序）", lambda: self._call("sort_lines", True), "Ctrl+Alt+2")
        self.act_dedupe = A("删除重复行", lambda: self._call("dedupe_lines"), "Ctrl+Alt+3")
        self.act_reverse = A("反转行顺序", lambda: self._call("reverse_lines"))
        self.act_remove_empty = A("删除空行", self.remove_empty_lines, "Ctrl+Alt+4")
        self.act_numbering = A("添加行号…", self.add_line_numbers)
        self.act_affix = A("批量加前缀 / 后缀…", self.add_affix)
        self.act_append_lines = A("在选中行末追加…", self.append_lines, "Ctrl+Shift+E")
        self.act_json_format = A("格式化 JSON", self.json_format, "Ctrl+Alt+J")
        self.act_json_minify = A("压缩 JSON", self.json_minify, "Ctrl+Alt+M")
        self.act_filter_keep = A("只保留包含关键字的行…", lambda: self.filter_lines(False))
        self.act_filter_drop = A("删除包含关键字的行…", lambda: self.filter_lines(True))
        self.act_align_eq = A("按 = 对齐", lambda: self._call("align_by", "="))
        self.act_align_colon = A("按 : 对齐", lambda: self._call("align_by", ":"))
        self.act_align_space = A("按空格对齐", lambda: self._call("align_by", " "))

        self.act_wrap = self._action("自动换行", self.toggle_wrap, "Ctrl+Alt+W", checkable=True)
        self.act_wrap.setChecked(bool(self.settings.get("wrap", False)))
        self.act_zoom_in = A("放大", lambda: self._call("zoom_in"), "Ctrl+=")
        self.act_zoom_out = A("缩小", lambda: self._call("zoom_out"), "Ctrl+-")
        self.act_zoom_reset = A("恢复默认字号", lambda: self._call("zoom_reset"), "Ctrl+0")
        self.act_fullscreen = A("全屏", self.toggle_fullscreen, "F11")
        self.act_settings = A("设置…", self.open_settings, "Ctrl+,")
        self.act_shortcuts = A("快捷键一览", self.show_shortcuts, "F1")
        self.act_about = A("关于 NetPad", self.show_about)

        self.act_prev_tab = A("上一个标签页", lambda: self.switch_tab(-1), "Ctrl+Shift+Tab")
        self.act_next_tab = A("下一个标签页", lambda: self.switch_tab(1), "Ctrl+Tab")
        self.act_tab_numbers = [
            A(f"切换到标签页 {i}", lambda _checked=False, idx=i: self.select_tab_index(idx), f"Alt+{i}")
            for i in range(1, 10)
        ]
        # 即使焦点在 Scintilla 编辑区，也由应用级快捷键接管标签切换。
        for act in [self.act_prev_tab, self.act_next_tab, *self.act_tab_numbers]:
            act.setShortcutContext(Qt.ShortcutContext.ApplicationShortcut)

    def _action(self, text, slot=None, shortcut=None, checkable=False) -> QAction:
        act = QAction(text, self)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
            act.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        if checkable:
            act.setCheckable(True)
            act.toggled.connect(slot)
        elif slot:
            act.triggered.connect(slot)
        return act

    def _build_menus(self) -> None:
        bar = self.menuBar()

        m_file = bar.addMenu("文件(&F)")
        for act in (self.act_new, self.act_open, None, self.act_save, self.act_save_as, self.act_save_all,
                    None, self.act_reload, None, self.act_close_tab, self.act_close_all, None,
                    self.act_print, None, self.act_exit):
            m_file.addSeparator() if act is None else m_file.addAction(act)

        self.recent_menu = m_file.addMenu("最近打开")
        self._rebuild_recent()

        self.enc_menu = m_file.addMenu("文档编码")
        self.enc_group = QActionGroup(self)
        for label, key in ENCODINGS:
            act = QAction(label, self, checkable=True)
            act.setData(key)
            act.triggered.connect(lambda _c=False, k=key: self.set_encoding(k))
            self.enc_group.addAction(act)
            self.enc_menu.addAction(act)

        self.eol_menu = m_file.addMenu("换行符")
        self.eol_group = QActionGroup(self)
        for key, label in EOL_LABELS.items():
            act = QAction(label, self, checkable=True)
            act.setData(key)
            act.triggered.connect(lambda _c=False, k=key: self.set_eol(k))
            self.eol_group.addAction(act)
            self.eol_menu.addAction(act)

        m_edit = bar.addMenu("编辑(&E)")
        for act in (self.act_undo, self.act_redo, None, self.act_cut, self.act_copy, self.act_paste,
                    self.act_select_all, None, self.act_duplicate, self.act_delete_line, self.act_cut_line,
                    None, self.act_move_up, self.act_move_down, self.act_join, None,
                    self.act_comment, None, self.act_upper, self.act_lower, self.act_title,
                    None, self.act_trim, self.act_trim_lead, self.act_tabs_to_spaces, self.act_spaces_to_tabs,
                    None, self.act_bookmark, self.act_bookmark_next, self.act_bookmark_prev):
            m_edit.addSeparator() if act is None else m_edit.addAction(act)

        m_search = bar.addMenu("搜索(&S)")
        for act in (self.act_find, self.act_replace, None, self.act_find_next, self.act_find_prev,
                    None, self.act_goto, self.act_autocomplete):
            m_search.addSeparator() if act is None else m_search.addAction(act)

        m_col = bar.addMenu("列工具(&C)")
        m_col.addAction(self.act_col_mode)
        m_col.addSeparator()
        for act in (self.act_col_left, self.act_col_right, self.act_col_delete, self.act_col_replace,
                    self.act_col_fill, self.act_col_copy, self.act_col_multicaret):
            m_col.addAction(act)
        m_col.addSeparator()
        m_col.addAction(self.act_align_eq)
        m_col.addAction(self.act_align_colon)
        m_col.addAction(self.act_align_space)

        m_line = bar.addMenu("行工具(&L)")
        for act in (self.act_sort, self.act_sort_desc, self.act_dedupe, self.act_reverse,
                    self.act_remove_empty, None, self.act_numbering, self.act_affix,
                    self.act_append_lines, None,
                    self.act_filter_keep, self.act_filter_drop):
            m_line.addSeparator() if act is None else m_line.addAction(act)

        m_json = bar.addMenu("JSON(&J)")
        m_json.addAction(self.act_json_format)
        m_json.addAction(self.act_json_minify)

        m_view = bar.addMenu("视图(&V)")
        self.theme_group = QActionGroup(self)
        self.act_theme_light = QAction("浅色主题", self, checkable=True)
        self.act_theme_dark = QAction("深色主题", self, checkable=True)
        for act, key in ((self.act_theme_light, "light"), (self.act_theme_dark, "dark")):
            act.triggered.connect(lambda _c=False, k=key: self.apply_theme(k))
            self.theme_group.addAction(act)
            m_view.addAction(act)
        m_view.addSeparator()
        for act in (self.act_wrap, None, self.act_zoom_in, self.act_zoom_out, self.act_zoom_reset,
                    self.act_fullscreen, None, self.act_prev_tab, self.act_next_tab):
            m_view.addSeparator() if act is None else m_view.addAction(act)
        m_view.addSeparator()
        for act in self.act_tab_numbers:
            m_view.addAction(act)

        self.lang_menu = bar.addMenu("语言(&N)")
        self.lang_group = QActionGroup(self)
        self.act_lang_auto = QAction("自动检测", self)
        self.act_lang_auto.triggered.connect(self.auto_detect_language)
        self.lang_menu.addAction(self.act_lang_auto)
        self.lang_menu.addSeparator()
        self.lang_actions = {}
        for key in LANG_ORDER:
            act = QAction(LANGUAGES[key]["name"], self, checkable=True)
            act.setData(key)
            act.triggered.connect(lambda _c=False, k=key: self.set_language(k))
            self.lang_group.addAction(act)
            self.lang_menu.addAction(act)
            self.lang_actions[key] = act

        m_help = bar.addMenu("帮助(&H)")
        for act in (self.act_shortcuts, self.act_settings, None, self.act_about):
            m_help.addSeparator() if act is None else m_help.addAction(act)

    def _build_toolbar(self) -> None:
        tb = QToolBar("主工具栏", self)
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        for act in (self.act_new, self.act_open, self.act_save, None, self.act_undo, self.act_redo,
                    None, self.act_find, self.act_replace, None, self.act_col_mode, self.act_wrap,
                    None, self.act_upper, self.act_lower):
            if act is None:
                tb.addSeparator()
            else:
                tb.addAction(act)
        tb.addSeparator()
        self.lang_combo = QComboBox()
        self.lang_combo.setMinimumWidth(150)
        for key in LANG_ORDER:
            self.lang_combo.addItem(LANGUAGES[key]["name"], key)
        self.lang_combo.currentIndexChanged.connect(self._on_lang_combo)
        tb.addWidget(self.lang_combo)
        self.addToolBar(tb)
        self.toolbar = tb

    def _build_statusbar(self) -> None:
        bar = self.statusBar()
        self.lbl_pos = QLabel("行 1, 列 1")
        self.lbl_sel = QLabel("")
        self.lbl_len = QLabel("")
        self.lbl_enc = QLabel("UTF-8")
        self.lbl_eol = QLabel("LF")
        self.lbl_mode = QLabel("插入")
        self.lbl_zoom = QLabel("100%")
        for lbl in (self.lbl_pos, self.lbl_sel, self.lbl_len):
            lbl.setObjectName("statusCell")
            bar.addWidget(lbl)
        for lbl in (self.lbl_enc, self.lbl_eol, self.lbl_mode, self.lbl_zoom):
            lbl.setObjectName("statusCell")
            bar.addPermanentWidget(lbl)

    # ------------------------------------------------------------------ 主题 / 设置
    def apply_theme(self, key: str, persist: bool = True) -> None:
        self.palette_key = key if key in THEMES else "light"
        self.palette = THEMES[self.palette_key]
        lexers.set_current_palette(self.palette)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(qss(self.palette))
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, Editor):
                ed.apply_theme(self.palette)
                btn = getattr(ed, "_tab_close_button", None)
                if btn is not None:
                    normal, hover = self._tab_close_icons()
                    btn.set_icons(normal, hover)
        if persist:
            self.settings["theme"] = self.palette_key
            save_settings(self.settings)
        self.act_theme_light.setChecked(self.palette_key == "light")
        self.act_theme_dark.setChecked(self.palette_key == "dark")

    def open_settings(self) -> None:
        dlg = SettingsDialog(self, self.settings)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_values = dlg.result_settings()
        changed_font = (new_values.get("font_family") != self.settings.get("font_family")
                        or new_values.get("font_size") != self.settings.get("font_size"))
        self.settings.update(new_values)
        save_settings(self.settings)
        lexers.FONT_FAMILY = self.settings.get("font_family") or ""
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, Editor):
                ed.apply_settings(self.settings)
                if changed_font:
                    ed.set_language(ed.lang, force=True)
        self.apply_theme(self.settings["theme"], persist=False)

    # ------------------------------------------------------------------ 编辑器
    def current_editor(self) -> Editor | None:
        widget = self.tabs.currentWidget()
        return widget if isinstance(widget, Editor) else None

    def _call(self, method: str, *args):
        ed = self.current_editor()
        if ed is None:
            return None
        return getattr(ed, method)(*args)

    def _tab_close_icons(self) -> tuple[QIcon, QIcon]:
        size = QSize(14, 14)
        normal = QIcon()
        hover = QIcon()
        path = asset_path(self.palette["tab_close"])
        path_hover = asset_path(self.palette["tab_close_hover"])
        if path:
            normal.addFile(path, size, QIcon.Mode.Normal, QIcon.State.Off)
        if path_hover:
            hover.addFile(path_hover, size, QIcon.Mode.Normal, QIcon.State.Off)
        return normal, hover

    def _install_tab_close(self, ed: Editor) -> None:
        """给标签右侧装一个常显的关闭按钮。"""
        index = self.tabs.indexOf(ed)
        if index < 0:
            return
        btn = TabCloseButton(self.tabs.tabBar())
        btn.setObjectName("tabClose")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        normal, hover = self._tab_close_icons()
        btn.set_icons(normal, hover)
        btn.setIconSize(QSize(14, 14))
        btn.setFixedSize(16, 16)
        btn.setToolTip("关闭标签页")
        btn.clicked.connect(lambda _=False, e=ed: self._close_tab_widget(e))
        self.tabs.tabBar().setTabButton(index, QTabBar.ButtonPosition.RightSide, btn)
        ed._tab_close_button = btn

    def _close_tab_widget(self, ed: Editor) -> None:
        index = self.tabs.indexOf(ed)
        if index >= 0:
            self.close_tab(index)

    # ------------------------------------------------------------------ 页签右键
    def make_tab_menu(self, index: int) -> QMenu:
        """页签右键菜单：重命名、打开所在目录、复制文件路径。"""
        ed = self.tabs.widget(index)
        menu = QMenu(self)
        act_rename = menu.addAction("重命名…")
        act_dir = menu.addAction("打开当前目录")
        act_copy = menu.addAction("复制文件路径")
        menu.addSeparator()
        act_close = menu.addAction("关闭标签页")
        has_path = isinstance(ed, Editor) and bool(ed.path)
        act_rename.setEnabled(has_path)
        act_dir.setEnabled(has_path)
        act_copy.setEnabled(has_path)
        act_rename.triggered.connect(lambda: self.rename_tab(index))
        act_dir.triggered.connect(lambda: self.open_tab_dir(index))
        act_copy.triggered.connect(lambda: self.copy_tab_path(index))
        act_close.triggered.connect(lambda: self.close_tab(index))
        return menu

    def rename_tab(self, index: int) -> bool:
        ed = self.tabs.widget(index)
        if not isinstance(ed, Editor) or not ed.path:
            self.statusBar().showMessage("未保存的文件没有可重命名的路径", 3000)
            return False
        name = os.path.basename(ed.path)
        text, ok = QInputDialog.getText(self, "重命名文件", "新文件名：", text=name)
        if not ok:
            return False
        return self.rename_tab_to(index, text)

    def rename_tab_to(self, index: int, new_name: str) -> bool:
        """把页签对应的磁盘文件改名，并同步页签、路径和最近打开记录。"""
        ed = self.tabs.widget(index)
        if not isinstance(ed, Editor) or not ed.path:
            return False
        name = new_name.strip()
        if not name or name in (".", "..") or "/" in name or "\\" in name:
            QMessageBox.warning(self, "重命名文件", "文件名不能为空，也不能包含路径分隔符。")
            return False
        old = ed.path
        target = os.path.join(os.path.dirname(old), name)
        if os.path.abspath(target) == os.path.abspath(old):
            return True
        if os.path.exists(target):
            QMessageBox.warning(self, "重命名文件", f"“{name}”已经存在，请换一个名字。")
            return False
        try:
            os.rename(old, target)
        except OSError as exc:
            QMessageBox.warning(self, "重命名文件", f"重命名失败：{exc}")
            return False
        ed.path = target
        self._update_tab_title(ed)
        recent = list(self.settings.get("recent") or [])
        if old in recent:
            recent[recent.index(old)] = target
            self.settings["recent"] = recent
            save_settings(self.settings)
        self.statusBar().showMessage(f"已重命名为 {name}", 3000)
        return True

    def open_tab_dir(self, index: int) -> bool:
        ed = self.tabs.widget(index)
        if not isinstance(ed, Editor) or not ed.path:
            return False
        folder = os.path.dirname(ed.path)
        if not os.path.isdir(folder):
            return False
        return QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def copy_tab_path(self, index: int) -> bool:
        ed = self.tabs.widget(index)
        if not isinstance(ed, Editor) or not ed.path:
            return False
        QApplication.clipboard().setText(ed.path)
        self.statusBar().showMessage("已复制文件路径", 3000)
        return True

    def new_editor(self, title: str, text: str, lang: str, path: str | None = None,
                   encoding: str = "utf-8", eol: str = "lf") -> Editor:
        ed = Editor(self.palette, self.settings, self)
        ed.path = path
        ed.encoding = encoding
        ed.eol_key = eol
        ed.setEolMode(EOL_MODES[eol])
        ed.setText(text)
        ed.setModified(False)
        # setText 会把光标留在文件末尾，打开时应该看到开头
        ed.setCursorPosition(0, 0)
        ed.setFirstVisibleLine(0)
        ed.scroll_to_left()
        ed.set_language(lang)
        ed.modificationChanged.connect(lambda _m, e=ed: self._on_modified(e))
        ed.cursorPositionChanged.connect(self._update_status)
        ed.textChanged.connect(self._update_status)
        ed.zoomChanged.connect(lambda _z: self._update_status())
        ed.rectModeChanged.connect(self._on_rect_mode)
        ed.appendRequested.connect(self.append_lines)
        ed.jsonFormatRequested.connect(self.json_format)
        ed.jsonMinifyRequested.connect(self.json_minify)
        ed.filesDropped.connect(self.open_paths)
        self.tabs.addTab(ed, title)
        self._install_tab_close(ed)
        self.tabs.setCurrentWidget(ed)
        self._update_tab_title(ed)
        return ed

    def new_file(self) -> Editor:
        self._untitled += 1
        return self.new_editor(f"新建 {self._untitled}", "", "text")

    def _update_tab_title(self, ed: Editor) -> None:
        index = self.tabs.indexOf(ed)
        if index < 0:
            return
        name = os.path.basename(ed.path) if ed.path else self.tabs.tabText(index).replace(" •", "")
        mark = " •" if ed.isModified() else ""
        self.tabs.setTabText(index, name + mark)
        self.tabs.setTabToolTip(index, ed.path or name)
        self.setWindowTitle(f"{name}{mark} - NetPad")

    def _on_modified(self, ed: Editor) -> None:
        self._update_tab_title(ed)
        self._update_status()

    def _on_tab_changed(self, _index: int) -> None:
        self._update_status()
        ed = self.current_editor()
        self.act_col_mode.blockSignals(True)
        self.act_col_mode.setChecked(ed.column_mode() if ed else False)
        self.act_col_mode.blockSignals(False)
        self._sync_language_combo()
        if ed:
            for act in self.enc_group.actions():
                act.setChecked(act.data() == ed.encoding)
            for act in self.eol_group.actions():
                act.setChecked(act.data() == ed.eol_key)

    def _on_rect_mode(self, on: bool) -> None:
        if self.sender() is self.current_editor():
            self.act_col_mode.setChecked(on)

    def _sync_language_combo(self) -> None:
        ed = self.current_editor()
        lang = ed.lang if ed else "text"
        index = self.lang_combo.findData(lang)
        if index >= 0 and index != self.lang_combo.currentIndex():
            self.lang_combo.blockSignals(True)
            self.lang_combo.setCurrentIndex(index)
            self.lang_combo.blockSignals(False)
        for key, act in self.lang_actions.items():
            act.setChecked(key == lang)

    def _on_lang_combo(self, _index: int) -> None:
        key = self.lang_combo.currentData()
        if key:
            self.set_language(key)

    # ------------------------------------------------------------------ 状态栏
    def _update_status(self) -> None:
        ed = self.current_editor()
        if ed is None:
            self.lbl_pos.setText("行 1, 列 1")
            self.lbl_sel.setText("")
            self.lbl_len.setText("")
            return
        line, index = ed.getCursorPosition()
        self.lbl_pos.setText(f"行 {line + 1}, 列 {index + 1}")
        if ed.is_rect_selection():
            rect = ed.rect_bounds()
            sel = f"列选 {rect.line_count} 行 × {rect.col_count} 列"
        elif ed.hasSelectedText():
            l0, i0, l1, i1 = ed.getSelection()
            chars = len(ed.selectedText())
            sel = f"选中 {chars} 字符 / {l1 - l0 + 1} 行"
        else:
            sel = ""
        self.lbl_sel.setText(sel)
        self.lbl_len.setText(f"长度 {len(ed.text())}")
        self.lbl_enc.setText(dict((k, v) for v, k in ENCODINGS).get(ed.encoding, ed.encoding))
        self.lbl_eol.setText(ed.eol_key.upper())
        try:
            self.lbl_mode.setText("覆盖" if ed.overwriteMode() else "插入")
        except AttributeError:
            self.lbl_mode.setText("插入")
        self.lbl_zoom.setText(f"{100 + ed.current_zoom() * 5}%")

    # ------------------------------------------------------------------ 文件
    def open_dialog(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "打开文件", "",
            "所有文件 (*);;文本与配置 (*.txt *.log *.cfg *.conf *.ini *.yml *.yaml);;"
            "Python (*.py);;Shell (*.sh *.bash);;网络配置 (*.cfg *.conf *.txt)",
        )
        for path in paths:
            self.open_path(path)

    def open_path(self, path: str) -> Editor | None:
        path = os.path.abspath(path)
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, Editor) and ed.path and os.path.abspath(ed.path) == path:
                self.tabs.setCurrentIndex(i)
                return ed
        try:
            text, encoding, eol = read_text_file(path)
        except OSError as exc:
            QMessageBox.warning(self, "打开失败", f"无法读取文件：\n{path}\n\n{exc}")
            return None
        lang = detect_language(path, text) if self.settings.get("auto_detect", True) else "text"
        ed = self.new_editor(os.path.basename(path), text, lang, path, encoding, eol)
        try:
            ed.file_mtime = os.path.getmtime(path)
        except OSError:
            ed.file_mtime = None
        self._add_recent(path)
        self._update_status()
        self._sync_language_combo()
        return ed

    def _add_recent(self, path: str) -> None:
        recent = [p for p in self.settings.get("recent", []) if os.path.abspath(p) != os.path.abspath(path)]
        recent.insert(0, os.path.abspath(path))
        self.settings["recent"] = recent[:MAX_RECENT]
        save_settings(self.settings)
        self._rebuild_recent()

    def _rebuild_recent(self) -> None:
        self.recent_menu.clear()
        items = self.settings.get("recent", [])
        if not items:
            act = self.recent_menu.addAction("（暂无记录）")
            act.setEnabled(False)
            return
        for path in items[:MAX_RECENT]:
            act = self.recent_menu.addAction(os.path.basename(path))
            act.setToolTip(path)
            act.triggered.connect(lambda _c=False, p=path: self.open_path(p) if os.path.exists(p) else
                                  QMessageBox.warning(self, "文件不存在", p))
        self.recent_menu.addSeparator()
        self.recent_menu.addAction("清空最近记录", self.clear_recent)

    def clear_recent(self) -> None:
        self.settings["recent"] = []
        save_settings(self.settings)
        self._rebuild_recent()

    def save_current(self, save_as: bool = False) -> bool:
        ed = self.current_editor()
        if ed is None:
            return False
        return self.save_editor(ed, save_as)

    def save_editor(self, ed: Editor, save_as: bool = False) -> bool:
        if save_as or not ed.path:
            path, _ = QFileDialog.getSaveFileName(self, "保存文件", ed.path or "",
                                                  "所有文件 (*);;文本 (*.txt);;配置文件 (*.cfg *.conf);;"
                                                  "Python (*.py);;Shell (*.sh);;YAML (*.yml)")
            if not path:
                return False
            ed.path = path
        try:
            write_text_file(ed.path, ed.text(), ed.encoding, ed.eol_key)
        except OSError as exc:
            QMessageBox.critical(self, "保存失败", f"无法写入文件：\n{ed.path}\n\n{exc}")
            return False
        ed.setModified(False)
        try:
            ed.file_mtime = os.path.getmtime(ed.path)
        except OSError:
            ed.file_mtime = None
        if save_as or not ed.lang or ed.lang == "text":
            ed.set_language(detect_language(ed.path, ed.text()))
        self._update_tab_title(ed)
        self._add_recent(ed.path)
        self.statusBar().showMessage(f"已保存：{ed.path}", 4000)
        self._sync_language_combo()
        return True

    def save_all(self) -> None:
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, Editor) and ed.isModified():
                if not self.save_editor(ed):
                    return

    def reload_current(self) -> None:
        ed = self.current_editor()
        if ed is None or not ed.path:
            return
        if ed.isModified():
            res = QMessageBox.question(self, "重新载入", "当前文件有未保存的修改，确定放弃修改并重新载入？")
            if res != QMessageBox.StandardButton.Yes:
                return
        try:
            text, encoding, eol = read_text_file(ed.path)
        except OSError as exc:
            QMessageBox.warning(self, "重新载入失败", str(exc))
            return
        ed.encoding, ed.eol_key = encoding, eol
        ed.setEolMode(EOL_MODES[eol])
        ed.setText(text)
        ed.setModified(False)
        try:
            ed.file_mtime = os.path.getmtime(ed.path)
        except OSError:
            ed.file_mtime = None
        self._update_status()

    def close_current_tab(self) -> None:
        index = self.tabs.currentIndex()
        if index >= 0:
            self.close_tab(index)

    def close_tab(self, index: int) -> bool:
        ed = self.tabs.widget(index)
        if not isinstance(ed, Editor):
            self.tabs.removeTab(index)
            return True
        if ed.isModified():
            box = QMessageBox(self)
            box.setWindowTitle("保存修改")
            box.setText(f"“{self.tabs.tabText(index).replace(' •', '')}” 有未保存的修改，是否保存？")
            box.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                   | QMessageBox.StandardButton.Cancel)
            box.setDefaultButton(QMessageBox.StandardButton.Save)
            res = box.exec()
            if res == QMessageBox.StandardButton.Cancel:
                return False
            if res == QMessageBox.StandardButton.Save and not self.save_editor(ed):
                return False
        btn = getattr(ed, "_tab_close_button", None)
        self.tabs.removeTab(index)
        if btn is not None and not sip.isdeleted(btn):
            btn.setParent(None)
            btn.deleteLater()
        ed.deleteLater()
        if self.tabs.count() == 0 and not self._closing_all:
            self.new_file()
        self._update_status()
        return True

    def close_all_tabs(self) -> None:
        self._closing_all = True
        try:
            while self.tabs.count():
                if not self.close_tab(self.tabs.count() - 1):
                    return
        finally:
            self._closing_all = False
        self.new_file()

    def print_current(self) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        try:
            from PyQt6.Qsci import QsciPrinter
            from PyQt6.QtPrintSupport import QPrintDialog, QPrinter
            printer = QsciPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setDocName(os.path.basename(ed.path or "未命名"))
            dlg = QPrintDialog(printer, self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                printer.printRange(ed)
        except Exception as exc:  # 打印失败不应影响编辑
            QMessageBox.warning(self, "打印失败", str(exc))

    # ------------------------------------------------------------------ 编码 / 语言
    def set_encoding(self, key: str) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        ed.encoding = key
        self._update_status()
        self.statusBar().showMessage(f"保存时将使用 {key} 编码", 3000)

    def set_eol(self, key: str) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        ed.eol_key = key
        ed.setEolMode(EOL_MODES[key])
        self._update_status()
        for act in self.eol_group.actions():
            act.setChecked(act.data() == key)

    def set_language(self, key: str) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        ed.set_language(key)
        self._sync_language_combo()
        self._update_status()

    def auto_detect_language(self) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        ed.set_language(detect_language(ed.path, ed.text()))
        self._sync_language_combo()

    # ------------------------------------------------------------------ 查找
    def show_find(self, replace: bool = False) -> None:
        self.find_panel.setVisible(True)
        self.find_panel.focus_find(replace)
        if not replace:
            self.find_panel.replace_edit.clear()

    def goto_line(self) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        line, _ = ed.getCursorPosition()
        value, ok = QInputDialog.getInt(self, "转到行", "行号：", line + 1, 1, ed.lines(), 1)
        if ok:
            ed.setCursorPosition(value - 1, 0)
            ed.ensureLineVisible(value - 1)
            ed.setFocus()

    def auto_complete(self) -> None:
        ed = self.current_editor()
        if ed is not None:
            ed.autoCompleteFromDocument()

    def toggle_comment(self) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        ed.toggle_comment(ed.comment_token())

    # ------------------------------------------------------------------ 列工具
    def toggle_column_mode(self, on: bool) -> None:
        ed = self.current_editor()
        if ed is None:
            self.act_col_mode.setChecked(False)
            return
        ed.set_column_mode(on)
        self.statusBar().showMessage(
            "列块模式已开启：鼠标拖动即可选择列；Alt/Option+拖动随时可用" if on else "列块模式已关闭", 4000)

    def _require_rect(self) -> Editor | None:
        ed = self.current_editor()
        if ed is None:
            return None
        if not ed.is_rect_selection():
            QMessageBox.information(self, "列选区", "请先按住 Option/Alt 用鼠标拖出一块列选区，\n"
                                                    "或开启“列块模式”后用鼠标拖动选择。")
            return None
        return ed

    def column_insert(self, where: str) -> None:
        ed = self._require_rect()
        if ed is None:
            return
        text, ok = QInputDialog.getText(self, "列插入", "要插入的文本（每行都会插入）：")
        if ok and text:
            ed.column_insert(text, where)

    def column_delete(self) -> None:
        ed = self._require_rect()
        if ed is not None:
            ed.column_delete()

    def column_replace(self) -> None:
        ed = self._require_rect()
        if ed is None:
            return
        text, ok = QInputDialog.getText(self, "替换列选区", "用下面的文本替换整块列选区：")
        if ok:
            ed.column_replace(text)

    def column_fill(self) -> None:
        ed = self._require_rect()
        if ed is None:
            return
        text, ok = QInputDialog.getText(self, "填充列选区", "填充字符（单个字符）：", text="-")
        if ok and text:
            ed.column_fill(text[0])

    def column_multicaret(self) -> None:
        ed = self._require_rect()
        if ed is not None:
            ed.column_to_multicaret()
            self.statusBar().showMessage("已转成多光标：现在输入的文字会同时写入每一行", 5000)

    def column_copy(self) -> None:
        ed = self._require_rect()
        if ed is None:
            return
        text = ed.rect_selected_text()
        QApplication.clipboard().setText(text)
        self.statusBar().showMessage(f"已复制列选区（{len(text.splitlines())} 行）", 4000)

    # ------------------------------------------------------------------ 行工具
    def remove_empty_lines(self) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        block = ed.selected_block()
        if not block:
            return
        l0, l1, lines = block
        ed.replace_line_block(l0, l1, [ln for ln in lines if ln.strip()])

    def add_line_numbers(self) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        dlg = PairDialog(self, "添加行号", "起始编号：", "数字位数（0 表示不补零）：", "1", "0")
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        start_text, pad_text = dlg.values()
        try:
            start = int(start_text or 1)
            pad = int(pad_text or 0)
        except ValueError:
            QMessageBox.warning(self, "输入有误", "起始编号和位数需要是数字。")
            return
        ed.add_line_numbers(start=start, zero_pad=pad)

    def append_lines(self) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        dlg = AppendDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        text, add_space = dlg.values()
        if not text:
            return
        count = ed.append_to_lines(text, add_space)
        self.statusBar().showMessage(
            f"已在 {count} 行末尾追加“{text}”" if count else "没有可追加的非空行", 3000)

    def json_format(self) -> None:
        self._json_transform(minify=False)

    def json_minify(self) -> None:
        self._json_transform(minify=True)

    def _json_transform(self, minify: bool) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        selected = ed.hasSelectedText()
        source = ed.selectedText() if selected else ed.text()
        if not source.strip():
            self.statusBar().showMessage("没有可处理的 JSON 内容", 3000)
            return
        start_line, start_col, _, _ = ed.getSelection()
        try:
            indent = int(self.settings.get("tab_width", 4))
            formatted = (jsontools.minify_json(source) if minify
                         else jsontools.pretty_json(source, indent=indent))
        except jsontools.JSONFormatError as exc:
            QMessageBox.warning(self, "JSON 处理失败", f"{exc}\n\n请检查重复键或 NaN/Infinity。")
            return
        except json.JSONDecodeError as exc:
            line = start_line + exc.lineno if selected else exc.lineno
            col = (start_col + exc.colno if selected and exc.lineno == 1 else exc.colno)
            where = "选区" if selected else "文档"
            QMessageBox.warning(
                self, "JSON 处理失败",
                f"{where}第 {line} 行、第 {col} 列：\n{exc.msg}")
            return

        ed.beginUndoAction()
        if not selected:
            ed.selectAll()
        ed.replaceSelectedText(formatted)
        ed.endUndoAction()
        ed.setModified(True)
        ed.setCursorPosition(start_line if selected else 0, start_col if selected else 0)
        action = "压缩" if minify else "格式化"
        lines = formatted.count("\n") + 1
        self.statusBar().showMessage(f"已{action} JSON（{lines} 行）", 3000)

    def add_affix(self) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        dlg = PairDialog(self, "批量加前缀 / 后缀", "前缀：", "后缀：")
        if dlg.exec() == QDialog.DialogCode.Accepted:
            prefix, suffix = dlg.values()
            if prefix or suffix:
                ed.add_affix(prefix, suffix)

    def filter_lines(self, invert: bool) -> None:
        ed = self.current_editor()
        if ed is None:
            return
        text, ok = QInputDialog.getText(self, "按关键字筛选行",
                                        "删除包含该关键字的行：" if invert else "只保留包含该关键字的行：")
        if ok and text:
            ed.filter_lines(text, invert=invert)

    # ------------------------------------------------------------------ 视图
    def toggle_wrap(self, on: bool) -> None:
        self.settings["wrap"] = bool(on)
        save_settings(self.settings)
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, Editor):
                ed.set_wrap(on)

    def toggle_fullscreen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def switch_tab(self, step: int) -> None:
        count = self.tabs.count()
        if count:
            self.tabs.setCurrentIndex((self.tabs.currentIndex() + step) % count)

    def select_tab_index(self, number: int) -> None:
        """按 1 开始的标签序号直接切换；超出范围时不动作。"""
        if 1 <= number <= self.tabs.count():
            self.tabs.setCurrentIndex(number - 1)
            editor = self.current_editor()
            if editor is not None:
                editor.setFocus()

    def _undo(self) -> None:
        ed = self.current_editor()
        if ed is not None:
            ed.undo()

    def _redo(self) -> None:
        ed = self.current_editor()
        if ed is not None:
            ed.redo()

    # ------------------------------------------------------------------ 会话
    def _doc_state(self, ed: Editor, title: str) -> dict:
        line, col = ed.getCursorPosition()
        dirty = ed.isModified()
        bid = backups.write_backup(ed.text()) if dirty else ""
        return {
            "title": title,
            "path": ed.path or "",
            "lang": getattr(ed, "lang", "text"),
            "encoding": ed.encoding,
            "eol": ed.eol_key,
            "modified": dirty,
            "backup": bid,
            "cursor": [line, col],
            "first": ed.firstVisibleLine(),
        }

    def _save_session(self) -> None:
        snapshot = bool(self.settings.get("snapshot", True))
        docs, keep, active = [], set(), 0
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if not isinstance(ed, Editor):
                continue
            title = self.tabs.tabText(i).replace(" •", "")
            if ed.isModified() and not snapshot:
                continue
            doc = self._doc_state(ed, title)
            if doc["backup"]:
                keep.add(doc["backup"])
            if i == self.tabs.currentIndex():
                active = len(docs)
            docs.append(doc)
        backups.prune(keep)
        self.settings["session"] = json.dumps({"docs": docs, "active": active, "version": 2})
        save_settings(self.settings)

    def _restore_doc(self, doc: dict) -> Editor | None:
        title = str(doc.get("title") or "未命名")
        path = doc.get("path") or None
        lang = doc.get("lang") or "text"
        encoding = doc.get("encoding") or "utf-8"
        eol = doc.get("eol") or "lf"
        text = backups.read_backup(doc.get("backup") or "")
        if text is None:
            if path and os.path.exists(path):
                return self.open_path(path)
            return None
        ed = self.new_editor(os.path.basename(path) if path else title, text, lang,
                             path if path and os.path.exists(path) else None, encoding, eol)
        ed.mark_modified()
        try:
            line, _col = doc.get("cursor") or (0, 0)
            # 只恢复行，不恢复列：光标留在行首，重新打开时看到的是行首内容，
            # 而不是因为光标在行尾把整行横向滚到最右边。
            ed.setCursorPosition(int(line), 0)
            ed.setFirstVisibleLine(int(doc.get("first") or 0))
            ed.scroll_to_left()
        except (TypeError, ValueError):
            pass
        return ed

    def _restore_session(self) -> None:
        raw = self.settings.get("session") or ""
        if not self.settings.get("restore_session", True) or not raw:
            self.new_file()
            return
        docs: list[dict] = []
        active = 0
        try:
            data = json.loads(raw)
            if isinstance(data, dict) and data.get("docs"):
                docs = [d for d in data["docs"] if isinstance(d, dict)]
                active = int(data.get("active", 0))
            else:
                paths = [p for p in data.get("files", []) if os.path.exists(p)]
                docs = [{"path": p, "title": os.path.basename(p), "modified": False} for p in paths]
                active = int(data.get("active", 0))
        except (json.JSONDecodeError, ValueError, TypeError, AttributeError):
            docs = []
        restored = 0
        for doc in docs:
            if self._restore_doc(doc) is not None:
                restored += 1
        if restored:
            self.tabs.setCurrentIndex(min(active, self.tabs.count() - 1))
        else:
            self.new_file()

    def _autosave_snapshot(self) -> None:
        if not self.settings.get("restore_session", True):
            return
        if any(isinstance(self.tabs.widget(i), Editor) and self.tabs.widget(i).isModified()
               for i in range(self.tabs.count())):
            self._save_session()

    def _restore_geometry(self) -> None:
        geo = self.settings.get("geometry")
        if geo and self.settings.get("center_migrated"):
            try:
                if self.restoreGeometry(bytes.fromhex(geo)):
                    return
            except ValueError:
                pass
        # 没有历史位置，或从旧版本升级（旧位置尚未经过“居中”标记）：首次居中一次
        self._center_on_screen()
        self.settings["center_migrated"] = True

    def _center_on_screen(self) -> None:
        """首次启动没有历史位置时，居中显示在主屏幕。"""
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        # 小屏（如 1280×800）上默认 1280×820 放不下，先按可用区域收一点
        target_w = min(self.width(), max(720, int(avail.width() * 0.92)))
        target_h = min(self.height(), max(520, int(avail.height() * 0.92)))
        self.resize(target_w, target_h)
        frame = self.frameGeometry()
        frame.moveCenter(avail.center())
        self.move(frame.topLeft())

    def closeEvent(self, event) -> None:
        if self.settings.get("snapshot", True):
            # Notepad++ 式：退出不打断，改动写进备份，下次启动原样恢复
            self.settings["geometry"] = self.saveGeometry().toHex().data().decode()
            self._save_session()
            save_settings(self.settings)
            event.accept()
            return

        dirty, names = [], []
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, Editor) and ed.isModified():
                dirty.append(ed)
                names.append(os.path.basename(ed.path) if ed.path else self.tabs.tabText(i).replace(" •", ""))
        if dirty:
            text = "以下文件有未保存的修改：\n\n" + "\n".join(f"· {n}" for n in names[:12])
            if len(names) > 12:
                text += f"\n… 等 {len(names)} 个文件"
            box = QMessageBox(self)
            box.setWindowTitle("退出 NetPad")
            box.setText(text)
            box.setInformativeText("是否保存全部修改？")
            box.setStandardButtons(QMessageBox.StandardButton.SaveAll | QMessageBox.StandardButton.Discard
                                   | QMessageBox.StandardButton.Cancel)
            res = box.exec()
            if res == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if res == QMessageBox.StandardButton.SaveAll:
                for ed in dirty:
                    if not self.save_editor(ed):
                        event.ignore()
                        return
        self.settings["geometry"] = self.saveGeometry().toHex().data().decode()
        self._save_session()
        save_settings(self.settings)
        event.accept()

    # ------------------------------------------------------------------ 外部改动
    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            QTimer.singleShot(0, self._check_external_changes)

    def _check_external_changes(self) -> None:
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if not isinstance(ed, Editor) or not ed.path:
                continue
            try:
                mtime = os.path.getmtime(ed.path)
            except OSError:
                continue
            if getattr(ed, "file_mtime", None) is None:
                ed.file_mtime = mtime
                continue
            if mtime <= ed.file_mtime:
                continue
            ed.file_mtime = mtime
            try:
                text, encoding, eol = read_text_file(ed.path)
            except OSError:
                continue
            if ed.isModified():
                res = QMessageBox.question(
                    self, "文件已被外部修改",
                    f"“{os.path.basename(ed.path)}” 在磁盘上被修改过，当前编辑内容尚未保存。\n是否载入磁盘上的新版本？")
                if res != QMessageBox.StandardButton.Yes:
                    continue
                if ed.isModified():
                    continue
            ed.encoding, ed.eol_key = encoding, eol
            ed.setEolMode(EOL_MODES[eol])
            ed.setText(text)
            ed.setModified(False)
            self._update_status()

    def eventFilter(self, obj, event) -> bool:
        # Windows 的 Alt+数字 在不同输入法/键盘布局下可能不会走 QAction 快捷键，
        # 这里做一次按键级兜底；即使 QAction 已触发，也是切到同一序号，不会重复跳。
        if event.type() == QEvent.Type.KeyPress:
            mods = event.modifiers()
            if mods & Qt.KeyboardModifier.AltModifier and not (
                    mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
                            | Qt.KeyboardModifier.MetaModifier)):
                key = event.key()
                if Qt.Key.Key_1 <= key <= Qt.Key.Key_9:
                    self.select_tab_index(int(key) - int(Qt.Key.Key_1) + 1)
                    return True
        # 应用级兜底：文件拖到编辑区、页签或工具栏时，子控件不会把 Drop 冒泡给窗口
        if event.type() == QEvent.Type.FileOpen:
            path = event.file()
            if path and os.path.isfile(path):
                self.open_path(path)
                return True
        if event.type() in (QEvent.Type.DragEnter, QEvent.Type.DragMove):
            if event.mimeData().hasUrls():
                event.acceptProposedAction()
                return True
        elif event.type() == QEvent.Type.Drop:
            if event.mimeData().hasUrls():
                self.open_dropped(event.mimeData())
                event.acceptProposedAction()
                return True
        if obj is self.tabs.tabBar():
            if event.type() == QEvent.Type.MouseButtonPress \
                    and event.button() == Qt.MouseButton.MiddleButton:
                index = self.tabs.tabBar().tabAt(event.position().toPoint())
                if index >= 0:
                    self.close_tab(index)
                    return True
            if event.type() == QEvent.Type.ContextMenu:
                index = self.tabs.tabBar().tabAt(event.pos())
                if index >= 0:
                    self.make_tab_menu(index).exec(event.globalPos())
                    return True
        return super().eventFilter(obj, event)

    # ------------------------------------------------------------------ 拖放
    def event(self, event) -> bool:
        # macOS 把文件拖到 Dock 图标时走 FileOpen，而不是窗口 Drop
        if event.type() == QEvent.Type.FileOpen:
            path = event.file()
            if path and os.path.isfile(path):
                self.open_path(path)
                return True
        return super().event(event)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def open_paths(self, paths) -> int:
        """依次打开文件路径，返回成功打开的数量。"""
        opened = 0
        for path in paths:
            if path and os.path.isfile(path) and self.open_path(path) is not None:
                opened += 1
        return opened

    def open_dropped(self, mime) -> int:
        """打开拖入的本地文件，返回成功打开的数量。"""
        return self.open_paths([url.toLocalFile() for url in mime.urls()])

    def dropEvent(self, event) -> None:
        self.open_dropped(event.mimeData())
        event.acceptProposedAction()

    # ------------------------------------------------------------------ 帮助
    def show_shortcuts(self) -> None:
        text = """<h3>NetPad 快捷键</h3>
<table cellpadding=4>
<tr><td><b>文件</b></td><td></td></tr>
<tr><td>Ctrl/⌘ + N</td><td>新建</td></tr>
<tr><td>Ctrl/⌘ + O</td><td>打开</td></tr>
<tr><td>Ctrl/⌘ + S</td><td>保存</td></tr>
<tr><td>Ctrl/⌘ + Shift + S</td><td>另存为</td></tr>
<tr><td>Ctrl/⌘ + W</td><td>关闭标签页</td></tr>
<tr><td>Ctrl + Tab</td><td>切换到下一个标签页</td></tr>
<tr><td>Ctrl + Shift + Tab</td><td>切换到上一个标签页</td></tr>
<tr><td>Alt + 1…9</td><td>直接切换到对应序号的标签页</td></tr>
<tr><td><b>列编辑（重点）</b></td><td></td></tr>
<tr><td>Alt / Option + 鼠标拖动</td><td>矩形列选区</td></tr>
<tr><td>Ctrl/⌘ + Shift + A</td><td>列块模式开关（开启后直接拖动即选列）</td></tr>
<tr><td>Ctrl/⌘ + Shift + M</td><td>列选区转多光标（多行同时输入）</td></tr>
<tr><td>Ctrl/⌘ + 鼠标左键</td><td>增加一个光标（多光标）</td></tr>
<tr><td>Alt + Shift + 方向键</td><td>键盘扩展列选区</td></tr>
<tr><td>Ctrl/⌘ + Shift + C</td><td>复制列选区文本</td></tr>
<tr><td><b>编辑</b></td><td></td></tr>
<tr><td>Ctrl/⌘ + D</td><td>复制当前行</td></tr>
<tr><td>Ctrl/⌘ + Shift + K</td><td>删除当前行</td></tr>
<tr><td>Ctrl/⌘ + L</td><td>剪切当前行</td></tr>
<tr><td>Ctrl/⌘ + Shift + ↑ / ↓</td><td>上移 / 下移当前行</td></tr>
<tr><td>Ctrl/⌘ + J</td><td>合并行</td></tr>
<tr><td>Ctrl/⌘ + /</td><td>行注释 / 取消注释</td></tr>
<tr><td>Ctrl/⌘ + Shift + U / U</td><td>转大写 / 转小写</td></tr>
<tr><td>Ctrl/⌘ + Shift + T</td><td>去除行尾空白</td></tr>
<tr><td>Tab / Shift + Tab</td><td>缩进 / 反缩进（支持列选区批量缩进）</td></tr>
<tr><td><b>搜索</b></td><td></td></tr>
<tr><td>Ctrl/⌘ + F / Ctrl/⌘ + H</td><td>查找 / 替换</td></tr>
<tr><td>F3 / Shift + F3</td><td>下一个 / 上一个</td></tr>
<tr><td>Ctrl/⌘ + G</td><td>转到行</td></tr>
<tr><td>Ctrl/⌘ + Shift + 空格</td><td>单词补全</td></tr>
<tr><td><b>视图</b></td><td></td></tr>
<tr><td>Ctrl/⌘ + = / - / 0</td><td>放大 / 缩小 / 复位</td></tr>
<tr><td>Ctrl/⌘ + 鼠标滚轮</td><td>缩放</td></tr>
<tr><td>F11</td><td>全屏</td></tr>
<tr><td>Ctrl/⌘ + F2 / F2</td><td>切换书签 / 跳到下一个书签</td></tr>
</table>"""
        dlg = QDialog(self)
        dlg.setWindowTitle("快捷键一览")
        dlg.resize(560, 640)
        layout = QVBoxLayout(dlg)
        browser = QTextBrowser()
        browser.setHtml(text)
        layout.addWidget(browser)
        close = QPushButton("关闭")
        close.clicked.connect(dlg.accept)
        layout.addWidget(close)
        dlg.exec()

    def about_text(self) -> str:
        return (
            "<h3>NetPad</h3><p>面向网络工程师的跨平台文本编辑器（Notepad++ 风格）。</p>"
            "<p>基于 Python + PyQt6 + QScintilla。<br>"
            "内置 Python / YAML / Shell / Network（Cisco、华为、H3C）高亮，<br>"
            "支持 Alt+拖动矩形列选区、列选区转多光标、批量行处理。</p>"
            f"<p>当前版本：{__version__}</p>"
        )

    def show_about(self) -> None:
        QMessageBox.about(self, "关于 NetPad", self.about_text())

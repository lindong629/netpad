"""GUI / 查找替换 / 编辑功能的全量无头测试。

用法：QT_QPA_PLATFORM=offscreen python tests/test_gui.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtCore import QMimeData, QPoint, QPointF, QSettings, QUrl, Qt
from PyQt6.QtGui import QContextMenuEvent, QDragEnterEvent, QDropEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QCheckBox, QWidget

from netpad import __version__
from netpad.mainwindow import AppendDialog, MainWindow, SettingsDialog
from netpad.editor import Editor
from netpad.theme import LIGHT

results: list[tuple[str, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append(("PASS" if cond else "FAIL", name + (f"  -> {detail}" if detail and not cond else "")))


def inside(parent: QWidget, child: QWidget) -> bool:
    return parent.rect().contains(child.geometry())


def test_find_panel_layout(win: MainWindow) -> None:
    panel = win.find_panel
    win.show_find(True)
    for w in (640, 700, 800, 1000, 1280, 1440):
        for h in (480, 560, 700, 860):
            win.resize(w, h)
            QApplication.processEvents()
            if panel.width() > win.width():
                check(f"查找面板宽度适配 {w}x{h}", False, f"{panel.width()}>{win.width()}")
            controls = [panel.find_edit, panel.replace_edit, panel.btn_prev, panel.btn_next,
                        panel.btn_count, panel.btn_replace, panel.btn_replace_all, panel.btn_close,
                        panel.chk_case, panel.chk_word, panel.chk_regex, panel.chk_scope,
                        panel.chk_wrap, panel.lbl_status]
            ok = all(inside(panel, c) for c in controls)
            if not ok:
                bad = [type(c).__name__ for c in controls if not inside(panel, c)]
                check(f"查找面板控件在面板内 {w}x{h}", False, str(bad))
            pairs = [(a, b) for i, a in enumerate(controls) for b in controls[i + 1:]]
            clash = [(type(a).__name__, type(b).__name__) for a, b in pairs
                     if a.geometry().intersects(b.geometry())]
            if clash:
                check(f"查找面板控件互不遮挡 {w}x{h}", False, str(clash))
    check("查找面板选项与状态排布", panel.height() >= panel.sizeHint().height(),
          f"{panel.height()} < {panel.sizeHint().height()}")
    opts = (panel.chk_case, panel.chk_word, panel.chk_regex, panel.chk_scope, panel.chk_wrap)
    clipped = [c.text() for c in opts if c.width() < c.sizeHint().width()]
    check("选项文字完整不被裁切", not clipped, str(clipped))
    check("状态文字完整不被裁切", panel.lbl_status.width() >= panel.lbl_status.sizeHint().width(),
          f"{panel.lbl_status.width()} < {panel.lbl_status.sizeHint().width()}")


def test_find_modes(win: MainWindow) -> None:
    ed = win.current_editor()
    panel = win.find_panel
    base = "Alpha alpha ALPHA\nalpha1\nalphabet\nbeta alpha"
    ed.setText(base)
    panel.chk_case.setChecked(False)
    panel.chk_word.setChecked(False)
    panel.chk_regex.setChecked(False)
    panel.chk_scope.setChecked(False)
    panel.chk_wrap.setChecked(True)
    panel.find_edit.setText("alpha")
    check("计数：忽略大小写", panel.count_matches() == 6, str(panel.count_matches()))
    panel.chk_case.setChecked(True)
    check("计数：区分大小写", panel.count_matches() == 4, str(panel.count_matches()))
    panel.chk_word.setChecked(True)
    check("计数：全字匹配", panel.count_matches() == 2, str(panel.count_matches()))
    panel.chk_regex.setChecked(True)
    panel.chk_case.setChecked(False)
    panel.find_edit.setText(r"\balpha\b")
    check("计数：正则词边界", panel.count_matches() == 4, str(panel.count_matches()))
    panel.find_edit.setText("(")
    check("非法正则不崩溃", panel.count_matches() == 0 and panel.lbl_status.text() == "共 0 处匹配")

    # 循环查找：从文末往前包裹到第一处
    panel.chk_regex.setChecked(False)
    panel.chk_word.setChecked(False)
    panel.chk_case.setChecked(False)
    panel.find_edit.setText("alpha")
    ed.setCursorPosition(3, len("beta alpha"))
    panel.find_next(True)
    check("循环查找回绕", ed.hasSelectedText() and ed.selectedText().lower() == "alpha")
    # 反向查找
    ed.setCursorPosition(0, 0)
    panel.find_next(False)
    check("反向查找", ed.hasSelectedText() and ed.selectedText().lower() == "alpha")

    # 选区范围
    ed.setText("ip 10.0.0.1\nip 10.0.0.2\nhost 10.0.0.3")
    ed.setSelection(0, 0, 1, len("ip 10.0.0.2"))
    panel.chk_scope.setChecked(True)
    panel.find_edit.setText("10.0.0")
    panel._reset_scope()
    check("在选区中计数", panel.count_matches() == 2, str(panel.count_matches()))
    panel.chk_scope.setChecked(False)

    # 替换单个 / 全部 / 正则反向引用
    ed.setText("ip 1.2.3.4\nip 5.6.7.8")
    panel.chk_regex.setChecked(True)
    panel.find_edit.setText(r"(\d+)\.(\d+)\.(\d+)\.(\d+)")
    panel.replace_edit.setText(r"\4.\3.\2.\1")
    check("正则全部替换", panel.replace_all() == 2 and ed.text().startswith("ip 4.3.2.1"), ed.text())
    ed.setText("foo foo foo")
    panel.chk_regex.setChecked(False)
    panel.find_edit.setText("foo")
    panel.replace_edit.setText("bar")
    ed.setSelection(0, 0, 0, 3)
    panel.replace_one()
    check("替换当前一处", ed.text().startswith("bar foo foo"), ed.text())


def test_editor_extras(win: MainWindow) -> None:
    ed = win.current_editor()
    ed.setText("one\ntwo\nthree\nfour")
    # 大小写
    ed.setSelection(0, 0, 0, 3)
    ed.convert_case("upper")
    check("大写转换", ed.text().startswith("ONE"), ed.text())
    ed.setSelection(0, 0, 0, 3)
    ed.convert_case("title")
    check("首字母大写", ed.text().startswith("One"), ed.text())
    # 行操作
    ed.setText("b\na\nc")
    ed.setCursorPosition(0, 0)
    ed.duplicate_line()
    check("复制当前行", ed.text().splitlines()[:2] == ["b", "b"], ed.text())
    ed.delete_line()
    check("删除当前行", ed.text().splitlines()[:2] == ["b", "a"], ed.text())
    ed.setCursorPosition(1, 0)
    ed.move_lines(True)
    check("上移行", ed.text().splitlines()[0] == "a", ed.text())
    ed.setCursorPosition(0, 1)
    ed.join_lines()
    check("合并行（补空格）", ed.text().startswith("a b"), ed.text())
    # 清理 / 过滤 / Tab
    ed.setText("  a  \n\tb\t\n")
    ed.setSelection(0, 0, 2, 0)
    ed.strip_trailing_spaces()
    check("去行尾空格", "  a\n\tb\n" == ed.text(), repr(ed.text()))
    ed.setText("ip 1\nhost x\nip 2")
    ed.setSelection(0, 0, 2, 4)
    ed.filter_lines("ip")
    check("只保留包含 ip 的行", ed.text().splitlines() == ["ip 1", "ip 2"], ed.text())
    ed.setText("\ta\n\tb")
    ed.tabs_to_spaces(4)
    check("Tab 转空格", "\t" not in ed.text(), repr(ed.text()))
    ed.spaces_to_tabs(4)
    check("空格转 Tab（行首缩进）", ed.text() == "\ta\n\tb", repr(ed.text()))
    # 空白 / 换行符 / 缩进 / 书签 / 缩放
    ed.apply_settings(dict(win.settings, show_whitespace=True, show_eol=True,
                           indent_guides=True, folding=True))
    ed.toggle_bookmark(0)
    ed.goto_next_bookmark(False)
    ed.zoom_in(); ed.zoom_out(); ed.zoom_reset()
    check("缩放复位", ed.current_zoom() == 0, str(ed.current_zoom()))
    # 自动换行
    win.toggle_wrap(True)
    check("打开自动换行", ed.SendScintilla(ed.SCI_GETWRAPMODE) != 0)
    win.toggle_wrap(False)
    check("关闭自动换行", ed.SendScintilla(ed.SCI_GETWRAPMODE) == 0)
    # 行号 / 当前行 / 括号
    check("行号可见", ed.marginWidth(0) > 0, str(ed.marginWidth(0)))


def test_drop_caret_append(win: MainWindow, tmp: str) -> None:
    path = os.path.join(tmp, "dropped.cfg")
    open(path, "w", encoding="utf-8").write("hostname DROPPED\n")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(path)])
    ev = QDropEvent(QPointF(20, 20), Qt.DropAction.CopyAction, mime,
                    Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    check("窗口已启用拖放", win.acceptDrops())
    check("编辑器已接管文件拖放", win.current_editor().viewport().acceptDrops())
    win.dropEvent(ev)
    ed = win.current_editor()
    check("拖入文件自动打开", ed is not None and ed.path == path, ed.path if ed else "none")

    # 真实拖放的 Drop 落在编辑区子控件上，必须由应用级过滤器接管
    path2 = os.path.join(tmp, "dropped2.cfg")
    open(path2, "w", encoding="utf-8").write("hostname DROPPED2\n")
    mime2 = QMimeData()
    mime2.setUrls([QUrl.fromLocalFile(path2)])
    viewport = win.current_editor().viewport()
    enter = QDragEnterEvent(QPoint(20, 20), Qt.DropAction.CopyAction, mime2,
                            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(viewport, enter)
    check("编辑区接收拖入", enter.isAccepted())
    drop = QDropEvent(QPointF(20, 20), Qt.DropAction.CopyAction, mime2,
                      Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(viewport, drop)
    ed2 = win.current_editor()
    check("拖到编辑区也能打开文件", ed2 is not None and ed2.path == path2,
          ed2.path if ed2 else "none")

    # 直接命中编辑器视口过滤器（macOS 原生拖放实际走这里）
    path4 = os.path.join(tmp, "dropped4.cfg")
    open(path4, "w", encoding="utf-8").write("hostname DROPPED4\n")
    mime4 = QMimeData()
    mime4.setUrls([QUrl.fromLocalFile(path4)])
    drop4 = QDropEvent(QPointF(20, 20), Qt.DropAction.CopyAction, mime4,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    ed2.eventFilter(ed2.viewport(), drop4)
    ed4 = win.current_editor()
    check("编辑器视口直接接收拖入", ed4 is not None and ed4.path == path4,
          ed4.path if ed4 else "none")
    ed = ed4

    ed.setText("123\n456\n\n789")
    ed.setSelection(0, 0, 3, 3)
    n = ed.append_to_lines("5", add_space=True)
    check("批量追加：默认补空格、跳过空行", n == 3 and ed.text() == "123 5\n456 5\n\n789 5",
          f"n={n} {ed.text()!r}")
    ed.setText("a\nb")
    ed.setSelection(0, 0, 1, 1)
    n = ed.append_to_lines("_x", add_space=False)
    check("批量追加：不补空格", n == 2 and ed.text() == "a_x\nb_x", repr(ed.text()))

    win.new_file()
    ed = win.current_editor()
    ed.setText("123\n456")
    ed.setCursorPosition(0, 0)
    QApplication.processEvents()
    QTest.mouseClick(ed.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(ed.viewport().width() - 20, 5))
    check("普通点击行末右侧不进入虚拟空格",
          ed.getCursorPosition()[1] == len(ed.text(0).rstrip("\r\n")),
          str(ed.getCursorPosition()))
    check("普通模式未启用用户虚拟空间", not (ed.SendScintilla(ed.SCI_GETVIRTUALSPACEOPTIONS) & 2),
          str(ed.SendScintilla(ed.SCI_GETVIRTUALSPACEOPTIONS)))
    ed.set_column_mode(True)
    QTest.mouseClick(ed.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(ed.viewport().width() - 20, 5))
    QTest.keyClicks(ed, "5")
    first = ed.text(0)
    check("列块模式点击空白列可定位并输入", first.startswith("123") and first.rstrip().endswith("5")
          and len(first.rstrip()) > 10, repr(first))
    ed.set_column_mode(False)
    dlg = AppendDialog(win)
    dlg.show()
    QApplication.processEvents()
    check("行末追加对话框布局完整",
          all(dlg.rect().contains(c.geometry()) for c in (dlg.edit, dlg.chk_space)),
          f"{dlg.rect().getRect()}")
    dlg.close()


def test_tab_context_menu(win: MainWindow, tmp: str) -> None:
    sub = os.path.join(tmp, "rename")
    os.makedirs(sub, exist_ok=True)
    old = os.path.join(sub, "old.cfg")
    open(old, "w", encoding="utf-8").write("hostname OLD\n")
    win.open_path(old)
    idx = win.tabs.currentIndex()
    menu = win.make_tab_menu(idx)
    texts = [a.text() for a in menu.actions() if not a.isSeparator()]
    check("页签右键菜单项", texts == ["重命名…", "打开当前目录", "复制文件路径", "关闭标签页"], str(texts))
    check("已保存文件菜单可用", all(a.isEnabled() for a in menu.actions() if not a.isSeparator()))
    check("重命名成功", win.rename_tab_to(idx, "new.cfg"), "rename")
    new = os.path.join(sub, "new.cfg")
    ed = win.tabs.widget(idx)
    check("磁盘文件已改名", os.path.exists(new) and not os.path.exists(old), new)
    check("页签与路径同步", win.tabs.tabText(idx) == "new.cfg" and ed.path == new,
          f"{win.tabs.tabText(idx)} | {ed.path}")
    check("复制文件路径", win.copy_tab_path(idx) and QApplication.clipboard().text() == new,
          QApplication.clipboard().text())
    check("所在目录正确", os.path.isdir(os.path.dirname(ed.path)), ed.path)
    # 右键事件确实路由到当前页签的菜单
    bar = win.tabs.tabBar()
    point = bar.tabRect(idx).center()
    ev = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, bar.mapToGlobal(point))
    seen: list[int] = []

    class FakeMenu:
        def exec(self, _pos):
            return None

    old_factory = win.make_tab_menu
    win.make_tab_menu = lambda i: (seen.append(i), FakeMenu())[1]
    QApplication.sendEvent(bar, ev)
    win.make_tab_menu = old_factory
    check("右键落在页签上弹出菜单", seen == [idx], str(seen))
    win.new_file()
    untitled_menu = win.make_tab_menu(win.tabs.currentIndex())
    check("未保存文件禁用路径菜单", not untitled_menu.actions()[0].isEnabled()
          and not untitled_menu.actions()[1].isEnabled()
          and not untitled_menu.actions()[2].isEnabled())


def test_theme_and_tabs(win: MainWindow, tmp: str) -> None:
    win.apply_theme("dark", persist=False)
    ed = win.current_editor()
    check("切换到深色", win.palette_key == "dark")
    back = ed.SendScintilla(ed.SCI_STYLEGETBACK, 0)
    check("深色编辑区生效", back != 0xFFFFFF, hex(back))
    win.apply_theme("light", persist=False)
    back = ed.SendScintilla(ed.SCI_STYLEGETBACK, 0)
    check("切换回浅色", win.palette_key == "light" and back == 0xFFFFFF, hex(back))
    # 打开两个文件并点击标签关闭键
    a = os.path.join(tmp, "a.cfg"); b = os.path.join(tmp, "b.cfg")
    open(a, "w", encoding="utf-8").write("hostname A\n")
    open(b, "w", encoding="utf-8").write("hostname B\n")
    win.open_path(a); win.open_path(b)
    before = win.tabs.count()
    ed_b = win.tabs.widget(win.tabs.indexOf(win.tabs.widget(before - 1)))
    win.tabs.widget(before - 1)._tab_close_button.click()
    QApplication.processEvents()
    check("标签关闭按钮可关闭", win.tabs.count() == before - 1, f"{before}->{win.tabs.count()}")


def test_tab_shortcuts(win: MainWindow) -> None:
    base = win.tabs.count()
    win.new_file(); win.new_file()
    QApplication.processEvents()
    win.tabs.setCurrentIndex(base)
    check("Ctrl+Tab 切换到下一个标签", win.act_next_tab.shortcut().toString().lower() == "ctrl+tab",
          win.act_next_tab.shortcut().toString())
    win.act_next_tab.trigger(); QApplication.processEvents()
    check("下一个标签动作生效", win.tabs.currentIndex() == base + 1, str(win.tabs.currentIndex()))
    win.tabs.setCurrentIndex(0)
    ed = win.current_editor(); ed.setFocus(); QApplication.processEvents()
    QTest.keyClick(ed, Qt.Key.Key_3, Qt.KeyboardModifier.AltModifier); QApplication.processEvents()
    check("Alt+3 对应第三个标签", win.tabs.currentIndex() == 2, str(win.tabs.currentIndex()))
    QTest.keyClick(ed, Qt.Key.Key_1, Qt.KeyboardModifier.AltModifier); QApplication.processEvents()
    check("Alt+1 对应第一个标签", win.tabs.currentIndex() == 0, str(win.tabs.currentIndex()))
    check("Alt+数字快捷键为应用级", win.act_tab_numbers[0].shortcutContext() == Qt.ShortcutContext.ApplicationShortcut,
          str(win.act_tab_numbers[0].shortcutContext()))
    while win.tabs.count() > base:
        win.close_tab(win.tabs.count() - 1)


def test_about_and_version(win: MainWindow) -> None:
    html = win.about_text()
    check("关于窗口版本与程序一致", f"当前版本：{__version__}" in html, html)


def test_settings_dialog(win: MainWindow) -> None:
    dlg = SettingsDialog(win, dict(win.settings))
    dlg.show(); QApplication.processEvents()
    controls = [dlg.font_combo, dlg.size_spin, dlg.tab_spin, dlg.chk_spaces, dlg.theme_combo,
                dlg.checks["snapshot"]] + list(dlg.checks.values())
    ok = all(dlg.rect().contains(c.geometry()) for c in controls)
    check("设置对话框控件完整", ok, str([type(c).__name__ for c in controls if not dlg.rect().contains(c.geometry())]))
    check("设置对话框不超屏", dlg.height() <= max(900, dlg.sizeHint().height()), f"{dlg.height()}h")
    dlg.close()


def test_multiline_paste(win: MainWindow) -> None:
    win.new_file()
    ed = win.current_editor()
    ed.setFocus()
    ed.setText("row1\nrow2\nrow3\nrow4")
    QApplication.clipboard().setText("A\nB\nC\nD")
    ed.set_rect_selection(0, 0, 3, 4)
    win.act_paste.trigger()
    check("列选区粘贴四行（菜单/快捷键通道）", ed.text() == "A\nB\nC\nD", repr(ed.text()))
    ed.setText("row1\nrow2\nrow3\nrow4")
    ed.set_rect_selection(0, 0, 3, 4)
    QTest.keyClick(ed, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    check("列选区粘贴四行（编辑器通道）", ed.text() == "A\nB\nC\nD", repr(ed.text()))
    ed.undo()
    check("一次撤销恢复列选区原文", ed.text() == "row1\nrow2\nrow3\nrow4", repr(ed.text()))

    ed.setText("row1\nrow2\nrow3\nrow4")
    ed.set_rect_selection(0, 0, 3, 4)
    menu = ed.make_context_menu()
    act_menu = next((a for a in menu.actions() if a.text() == "粘贴（按行填充）"), None)
    check("右键菜单提供按行粘贴", act_menu is not None)
    if act_menu is not None:
        act_menu.trigger()
        check("右键菜单粘贴按行填充", ed.text() == "A\nB\nC\nD", repr(ed.text()))
    menu.deleteLater()

    ed.setText("a1\na2\na3")
    QApplication.clipboard().setText("X")
    ed.set_rect_selection(0, 1, 2, 1)
    QTest.keyClick(ed, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    check("单行数据填满整列", ed.text() == "aX1\naX2\naX3", repr(ed.text()))

    ed.setText("m1\nm2\nm3")
    ed.clear_selection()
    F = ed.SendScintilla
    F(ed.SCI_SETMULTIPLESELECTION, 1)
    F(ed.SCI_SETADDITIONALSELECTIONTYPING, 1)
    ed.setCursorPosition(0, 0)
    for ln in (1, 2):
        pos = ed.positionFromLineIndex(ln, 0)
        F(ed.SCI_ADDSELECTION, pos, pos)
    QApplication.clipboard().setText("1\n2\n3")
    QTest.keyClick(ed, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    check("多光标粘贴按光标分配", ed.text() == "1m1\n2m2\n3m3", repr(ed.text()))

    ed.setText("abc")
    ed.setSelection(0, 1, 0, 2)
    QApplication.clipboard().setText("Z")
    win.act_paste.trigger()
    check("普通单选区粘贴保持原生行为", ed.text() == "aZc", repr(ed.text()))
    ed.setText("one\ntwo\nthree")
    ed.setSelection(0, 0, 1, 3)
    QApplication.clipboard().setText("X\nY")
    win.act_paste.trigger()
    check("普通多行选区整体替换", ed.text() == "X\nY\nthree", repr(ed.text()))


def test_json_format(win: MainWindow) -> None:
    win.new_file()
    ed = win.current_editor()
    original = '{"name":"成都","n":2,"arr":[true,null]}'
    ed.setText(original)
    win.json_format()
    expected = json.dumps(json.loads(original), ensure_ascii=False, indent=4)
    check("GUI JSON 格式化", ed.text() == expected, repr(ed.text()))
    check("JSON 格式化后可撤销", ed.isUndoAvailable())
    ed.undo()
    check("撤销恢复原始 JSON", ed.text() == original, repr(ed.text()))
    ed.setText(original)
    win.json_minify()
    check("GUI JSON 压缩", ed.text() == '{"name":"成都","n":2,"arr":[true,null]}', repr(ed.text()))


def test_menus_and_actions(win: MainWindow) -> None:
    texts = [a.text() for a in win.findChildren(type(win.act_new))]
    required = ["新建", "打开…", "保存", "查找", "替换", "自动换行", "列块模式",
                "大写", "小写", "排序", "删除重复行", "行末追加",
                "格式化 JSON", "压缩 JSON", "设置…"]
    missing = [t for t in required if not any(t in x for x in texts)]
    check("关键菜单/动作存在", not missing, str(missing))
    # 语言下拉框所有项都可选中
    combo = win.lang_combo
    ok = True
    for i in range(combo.count()):
        combo.setCurrentIndex(i); QApplication.processEvents()
        if win.current_editor() is None:
            ok = False
    check("语言下拉框逐项切换", ok and combo.count() >= 10, str(combo.count()))
    data = [combo.itemData(i) for i in range(combo.count())]
    check("网络语言合并为 Network", data.count("network") == 1 and not ({"cisco", "huawei", "h3c"} & set(data)), str(data))


def test_network_language(win: MainWindow) -> None:
    win.new_file()
    ed = win.current_editor()
    ed.set_language("cisco")
    check("旧 Cisco 语言值迁移为 Network", ed.lang == "network", ed.lang)
    ed.setText("! Cisco 注释\nhostname R1")
    ed.setSelection(0, 0, 0, 1)
    check("Network 识别 Cisco 注释符", ed.comment_token() == "!", ed.comment_token())
    ed.setText("# H3C 注释\nsysname H3C1")
    ed.setSelection(0, 0, 0, 1)
    check("Network 识别 H3C 注释符", ed.comment_token() == "#", ed.comment_token())


def test_shell_highlight(win: MainWindow) -> None:
    win.new_file()
    ed = win.current_editor()
    ed.set_language("shell")
    text = '#!/bin/bash\nif [ -f /etc/passwd ]; then\n  echo "hello $USER"\nfi\n# comment\n'
    ed.setText(text)
    ed.SendScintilla(ed.SCI_COLOURISE, 0, -1)
    F = ed.SendScintilla
    default = F(ed.SCI_STYLEGETFORE, 0)
    def color_at(token: str) -> int:
        return F(ed.SCI_STYLEGETFORE, F(ed.SCI_GETSTYLEAT, text.index(token)))
    check("Shell 关键字高亮", color_at("if") != default, hex(color_at("if")))
    check("Shell 路径高亮", color_at("/etc/passwd") != default, hex(color_at("/etc/passwd")))
    check("Shell 字符串高亮", color_at('"hello') != default, hex(color_at('"hello')))
    check("Shell 注释高亮", color_at("# comment") != default, hex(color_at("# comment")))


def test_case_conversion(win: MainWindow) -> None:
    win.new_file()
    ed = win.current_editor()
    ed.setText("Hello World\nABC")
    ed.setSelection(0, 0, 0, 5)
    check("选中文字转小写", ed.convert_case("lower") and ed.text().startswith("hello"), repr(ed.text()))
    check("转换后保持选区", ed.selectedText() == "hello", repr(ed.selectedText()))
    ed.undo()
    check("大小写转换一次撤销", ed.text().startswith("Hello World"), repr(ed.text()))

    ed.setText("one\ntwo")
    ed.setSelection(1, 3, 0, 0)
    check("反向选区转大写", ed.convert_case("upper") and ed.text() == "ONE\nTWO", repr(ed.text()))
    check("多行转换后选区覆盖全文", ed.selectedText() == "ONE\nTWO", repr(ed.selectedText()))

    ed.setText("abc")
    ed.setSelection(0, 0, 0, 3)
    menu = ed.make_context_menu()
    act_upper = next((a for a in menu.actions() if a.text() == "转为大写"), None)
    check("右键菜单包含转大写", act_upper is not None and act_upper.isEnabled())
    if act_upper is not None:
        act_upper.trigger()
        check("右键转大写生效", ed.text() == "ABC", repr(ed.text()))
    menu.deleteLater()

    check("工具栏包含转大写", win.act_upper in win.toolbar.actions())
    check("工具栏包含转小写", win.act_lower in win.toolbar.actions())


def main() -> int:
    app = QApplication([])
    app.setApplicationName("NetPad"); app.setOrganizationName("NetPad")
    QSettings("NetPad", "NetPad").clear()
    tmp = tempfile.mkdtemp()
    win = MainWindow([])
    win.resize(1280, 860)
    win.show()
    win.open_path("samples/cisco-core.cfg")
    for fn, args in ((test_find_panel_layout,(win,)),(test_find_modes,(win,)),
                     (test_editor_extras,(win,)),(test_drop_caret_append,(win,tmp)),(test_tab_context_menu,(win,tmp)),(test_theme_and_tabs,(win,tmp)),
                     (test_about_and_version,(win,)),(test_settings_dialog,(win,)),(test_menus_and_actions,(win,)),(test_multiline_paste,(win,)),(test_case_conversion,(win,)),(test_network_language,(win,)),(test_shell_highlight,(win,)),(test_json_format,(win,)),(test_tab_shortcuts,(win,))):
        print("RUN", fn.__name__, flush=True)
        fn(*args)
        print("DONE", fn.__name__, flush=True)
    win.find_panel.setVisible(False)
    win.close()
    failed = [r for r in results if r[0] == "FAIL"]
    for st, name in results:
        print(f"{st}  {name}")
    print(f"\n共 {len(results)} 项，失败 {len(failed)} 项")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

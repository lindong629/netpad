"""核心功能回归测试（无界面环境运行）。

用法：QT_QPA_PLATFORM=offscreen python tests/test_core.py
"""

from __future__ import annotations

import codecs
import json
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtCore import QSettings
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from netpad import jsontools
from netpad.docio import detect_eol, read_text_file, write_text_file
from netpad.editor import Editor
from netpad.lexers import detect_language
from netpad.theme import LIGHT

results: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    results.append(("PASS" if condition else "FAIL") + f"  {name}" + (f"  -> {detail}" if detail and not condition else ""))


def test_docio(tmp: str) -> None:
    utf8 = os.path.join(tmp, "a.txt")
    write_text_file(utf8, "中文一行\n第二行\n", "utf-8-sig", "crlf")
    text, enc, eol = read_text_file(utf8)
    check("UTF-8 BOM 读写", enc == "utf-8-sig" and eol == "crlf" and text.startswith("中文一行"), f"{enc}/{eol}")

    gbk = os.path.join(tmp, "b.txt")
    with open(gbk, "wb") as fh:
        fh.write("华为设备配置\n".encode("gb18030"))
    text, enc, _ = read_text_file(gbk)
    check("GBK 识别", enc == "gb18030" and text.strip() == "华为设备配置", f"{enc} {text!r}")

    check("换行符判断 LF", detect_eol("a\nb\nc") == "lf")
    check("换行符判断 CRLF", detect_eol("a\r\nb\r\n") == "crlf")


def test_detect_language(tmp: str) -> None:
    cisco = "hostname R1\nswitchport mode trunk\nno shutdown\nip route 0.0.0.0 0.0.0.0 1.1.1.1\nend"
    hw = "sysname HW1\ninterface GigabitEthernet0/0/1\nip route-static 0.0.0.0 0.0.0.0 1.1.1.1"
    h3c = "sysname H3C1\ninterface GigabitEthernet1/0/1\n port link-mode bridge"
    check("识别 Cisco 为 Network", detect_language("/tmp/x.cfg", cisco) == "network")
    check("识别华为为 Network", detect_language("/tmp/x.cfg", hw) == "network")
    check("识别 H3C 为 Network", detect_language("/tmp/x.cfg", h3c) == "network")
    check("识别 Python 扩展名", detect_language("/tmp/a.py", "import os") == "python")
    check("识别 INI", detect_language("/tmp/a.conf", "[main]\nkey=value") == "config")


def test_json_tools() -> None:
    src = '{"name":"成都","count":2,"ok":true,"items":[1,null,"中文"]}'
    pretty = jsontools.pretty_json(src, indent=4)
    check("JSON 格式化缩进与中文", pretty.startswith('{\n    "name": "成都"') and pretty.endswith("\n}"),
          pretty)
    mini = jsontools.minify_json(src)
    check("JSON 压缩为单行", mini == '{"name":"成都","count":2,"ok":true,"items":[1,null,"中文"]}', mini)
    try:
        jsontools.pretty_json('{"a":1,"a":2}')
        dup = False
    except jsontools.JSONFormatError as exc:
        dup = "重复键" in str(exc)
    check("JSON 拒绝重复键", dup)
    try:
        jsontools.pretty_json('{"a":1,}')
        bad = False
    except json.JSONDecodeError:
        bad = True
    check("JSON 非法输入报错", bad)
    try:
        jsontools.pretty_json('{"n":1e999}')
        overflow = False
    except jsontools.JSONFormatError:
        overflow = True
    check("JSON 拒绝超范围数值", overflow)


def test_column_ops() -> None:
    ed = Editor(LIGHT, {})
    ed.setText("alpha beta\ngamma delta\nx y")
    ed.set_rect_selection(0, 0, 2, 5)
    rect = ed.rect_bounds()
    check("列选区范围", rect is not None and rect.line_count == 3 and rect.col_count == 5)
    ed.column_insert("#")
    check("列左侧插入", ed.text().startswith("#alpha beta\n#gamma delta\n#x y"), repr(ed.text()))
    ed.undo()
    ed.set_rect_selection(0, 6, 2, 10)
    ed.column_delete()
    check("删除列选区", ed.text().splitlines()[0] == "alpha ", repr(ed.text()))
    ed.undo()
    ed.set_rect_selection(0, 0, 2, 1)
    ed.column_fill("*")
    check("填充列选区", ed.text().splitlines()[0].startswith("*lpha"), repr(ed.text()))
    ed.undo()
    ed.set_rect_selection(0, 0, 2, 3)
    copied = ed.rect_selected_text()
    check("复制列文本", copied.splitlines()[0] == "alp" and len(copied.splitlines()) == 3, copied)


def test_multicaret() -> None:
    ed = Editor(LIGHT, {})
    ed.resize(600, 300)
    ed.show()
    ed.setText("aaa\nbbb\nccc")
    ed.set_rect_selection(0, 0, 2, 0)
    ed.column_to_multicaret()
    ed.setFocus()
    QTest.keyClicks(ed, "@")
    check("列选区转多光标输入", ed.text() == "@aaa\n@bbb\n@ccc", repr(ed.text()))


def test_line_ops() -> None:
    ed = Editor(LIGHT, {})
    ed.setText("b\na\nc\na")
    ed.setSelection(0, 0, 3, 1)
    ed.sort_lines()
    check("排序", ed.text().splitlines() == ["a", "a", "b", "c"], ed.text())
    ed.dedupe_lines()
    check("去重", ed.text().splitlines() == ["a", "b", "c"], ed.text())
    ed.reverse_lines()
    check("反转", ed.text().splitlines() == ["c", "b", "a"], ed.text())
    ed.setSelection(0, 0, 2, 1)
    ed.add_line_numbers(start=1, zero_pad=2, sep=" ")
    check("行号", ed.text().splitlines()[0] == "01 c", ed.text())
    ed.undo()
    ed.setSelection(0, 0, 2, 1)
    ed.add_affix(prefix="[", suffix="]")
    check("前后缀", ed.text().splitlines()[0] == "[c]", ed.text())
    ed.undo()
    ed.setSelection(0, 0, 2, 1)
    ed.toggle_comment("#")
    check("行注释", ed.text().splitlines()[0] == "# c", ed.text())
    ed.toggle_comment("#")
    check("取消注释", ed.text().splitlines()[0] == "c", ed.text())
    ed.setText("a = 1\nlong_key = 2")
    ed.setSelection(0, 0, 1, 11)
    ed.align_by("=")
    check("按 = 对齐", ed.text().splitlines()[0].index("=") == ed.text().splitlines()[1].index("="), ed.text())


def test_finder() -> None:
    QSettings("NetPad", "NetPad").clear()
    from netpad.mainwindow import MainWindow

    win = MainWindow([])
    ed = win.current_editor()
    ed.setText("ip 10.1.2.3\nip 10.4.5.6\nhost 192.168.1.1")
    win.find_panel.setVisible(True)
    panel = win.find_panel
    panel.find_edit.setText("ip")
    hits = [panel.find_next(True) for _ in range(3)]
    check("逐次查找", all(hits), str(hits))
    panel.chk_regex.setChecked(False)
    panel.replace_edit.setText("route")
    check("全部替换", panel.replace_all() == 2 and "route" in ed.text(), ed.text())
    panel.chk_regex.setChecked(True)
    panel.find_edit.setText(r"(\d+)\.(\d+)\.(\d+)\.(\d+)")
    panel.replace_edit.setText(r"\4.\3.\2.\1")
    check("正则反向引用替换", panel.replace_all() == 3 and ed.text().startswith("route 3.2.1.10"), ed.text())
    ed.setModified(False)
    win.close()


def test_mainwindow_files(tmp: str) -> None:
    from netpad.mainwindow import MainWindow

    path = os.path.join(tmp, "core.cfg")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("hostname CORE\nswitchport mode trunk\nno shutdown\n")
    win = MainWindow([])
    ed = win.open_path(path)
    check("打开文件并识别 Network", ed is not None and ed.lang == "network", str(ed and ed.lang))
    win.tabs.setTabText(0, "renamed")
    ed.setText(ed.text() + "!\n")
    check("修改标记", win.tabs.tabText(win.tabs.indexOf(ed)).endswith("•"),
          win.tabs.tabText(win.tabs.indexOf(ed)))
    out = os.path.join(tmp, "core-out.cfg")
    ed.path = out
    check("保存文件", win.save_editor(ed) and os.path.exists(out))
    text, enc, eol = read_text_file(out)
    check("保存内容正确", text.startswith("hostname CORE") and enc == "utf-8", f"{enc} {len(text)}")
    ed.setModified(False)
    win.close()


def main() -> int:
    app = QApplication([])
    tmp = tempfile.mkdtemp()
    test_docio(tmp)
    test_detect_language(tmp)
    test_json_tools()
    test_column_ops()
    test_multicaret()
    test_line_ops()
    test_finder()
    test_mainwindow_files(tmp)

    failed = [r for r in results if r.startswith("FAIL")]
    for line in results:
        print(line)
    print(f"\n共 {len(results)} 项，失败 {len(failed)} 项")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

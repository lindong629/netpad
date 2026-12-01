"""查找 / 替换面板（Notepad++ 风格，停靠在窗口底部）。"""

from __future__ import annotations

import re

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class FindPanel(QWidget):
    closed = pyqtSignal()

    def __init__(self, get_editor, parent: QWidget | None = None):
        super().__init__(parent)
        self.get_editor = get_editor
        self._scope: tuple[int, int, int, int] | None = None
        self._scope_end: tuple[int, int] | None = None
        self._build_ui()

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.setObjectName("findPanel")
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 7, 10, 7)
        root.setSpacing(5)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("查找："))
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("输入要查找的内容，支持正则")
        self.find_edit.setClearButtonEnabled(True)
        self.find_edit.setMinimumWidth(70)
        row1.addWidget(self.find_edit, 1)
        self.btn_prev = QPushButton("上一个")
        self.btn_next = QPushButton("下一个")
        self.btn_count = QPushButton("计数")
        for b in (self.btn_prev, self.btn_next, self.btn_count):
            b.setObjectName("findBtn")
            b.setMinimumWidth(52)
        row1.addWidget(self.btn_prev)
        row1.addWidget(self.btn_next)
        row1.addWidget(self.btn_count)
        root.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("替换为："))
        self.replace_edit = QLineEdit()
        self.replace_edit.setPlaceholderText("替换内容，正则模式可用 \\1 反向引用")
        self.replace_edit.setMinimumWidth(70)
        row2.addWidget(self.replace_edit, 1)
        self.btn_replace = QPushButton("替换")
        self.btn_replace_all = QPushButton("全部替换")
        self.btn_close = QPushButton("关闭")
        for b in (self.btn_replace, self.btn_replace_all, self.btn_close):
            b.setObjectName("findBtn")
            b.setMinimumWidth(52)
        row2.addWidget(self.btn_replace)
        row2.addWidget(self.btn_replace_all)
        row2.addWidget(self.btn_close)
        root.addLayout(row2)

        opts = QGridLayout()
        opts.setContentsMargins(0, 2, 0, 0)
        opts.setHorizontalSpacing(16)
        opts.setVerticalSpacing(3)
        self.chk_case = QCheckBox("区分大小写")
        self.chk_word = QCheckBox("全字匹配")
        self.chk_regex = QCheckBox("正则表达式")
        self.chk_scope = QCheckBox("在选区中")
        self.chk_wrap = QCheckBox("循环查找")
        self.chk_wrap.setChecked(True)
        for col, chk in enumerate((self.chk_case, self.chk_word, self.chk_regex,
                                   self.chk_scope, self.chk_wrap)):
            chk.setMinimumWidth(chk.sizeHint().width() + 4)
            opts.addWidget(chk, 0, col)
        opts.setColumnStretch(5, 1)
        root.addLayout(opts)

        # 状态单独一行，避免和右侧选项抢宽度互相遮住
        self.lbl_status = QLabel("")
        self.lbl_status.setObjectName("findStatus")
        self.lbl_status.setMinimumWidth(0)
        self.lbl_status.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        root.addWidget(self.lbl_status)

        self.btn_next.clicked.connect(lambda: self.find_next(True))
        self.btn_prev.clicked.connect(lambda: self.find_next(False))
        self.btn_count.clicked.connect(self.count_matches)
        self.btn_replace.clicked.connect(self.replace_one)
        self.btn_replace_all.clicked.connect(self.replace_all)
        self.btn_close.clicked.connect(self.close_panel)
        self.find_edit.returnPressed.connect(lambda: self.find_next(True))
        self.find_edit.textChanged.connect(self._reset_scope)
        self.chk_scope.toggled.connect(self._reset_scope)

    # ------------------------------------------------------------------ 工具
    def focus_find(self, replace: bool = False) -> None:
        ed = self.get_editor()
        if ed is not None and ed.hasSelectedText():
            text = ed.selectedText()
            if "\n" not in text:
                self.find_edit.setText(text)
        self.find_edit.setFocus()
        self.find_edit.selectAll()
        if replace:
            self.replace_edit.setFocus()

    def close_panel(self) -> None:
        self.setVisible(False)
        self.closed.emit()
        ed = self.get_editor()
        if ed is not None:
            ed.setFocus()

    def _reset_scope(self, *_args) -> None:
        self._scope = None

    def _regex(self) -> bool:
        return self.chk_regex.isChecked()

    def _case(self) -> bool:
        return self.chk_case.isChecked()

    def _word(self) -> bool:
        return self.chk_word.isChecked()

    def _wrap(self) -> bool:
        return self.chk_wrap.isChecked()

    def _flags(self) -> int:
        return 0 if self._case() else re.IGNORECASE

    def _expand(self, matched: str, replacement: str) -> str:
        if self._regex():
            try:
                m = re.match(self.find_edit.text(), matched, self._flags())
                if m:
                    return m.expand(replacement)
            except re.error:
                return replacement
        return replacement

    # ------------------------------------------------------------------ 查找
    def find_next(self, forward: bool = True) -> bool:
        ed = self.get_editor()
        expr = self.find_edit.text()
        if ed is None or not expr:
            return False
        if self.chk_scope.isChecked():
            return self._find_in_scope(forward)

        if ed.hasSelectedText():
            l0, i0, l1, i1 = ed.getSelection()
            start = (l1, i1) if forward else (l0, i0)
        else:
            start = ed.getCursorPosition()
        ok = ed.findFirst(expr, self._regex(), self._case(), self._word(),
                          self._wrap(), forward, start[0], start[1], True, False, self._regex())
        if not ok and self._wrap():
            # 手动回到文档另一头再试一次
            start = (0, 0) if forward else (ed.lines() - 1, ed.lineLength(ed.lines() - 1))
            ok = ed.findFirst(expr, self._regex(), self._case(), self._word(),
                              False, forward, start[0], start[1], True, False, self._regex())
        self._report(ok)
        return ok

    def _find_in_scope(self, forward: bool = True) -> bool:
        ed = self.get_editor()
        expr = self.find_edit.text()
        if ed is None or not expr:
            return False
        if self._scope is None:
            if not ed.hasSelectedText():
                self.lbl_status.setText("请先在文档中选中查找范围")
                return False
            self._scope = ed.getSelection()
        l0, i0, l1, i1 = self._scope
        if forward:
            start = self._scope_end or (l0, i0)
            if start >= (l1, i1):
                if not self._wrap():
                    self._report(False)
                    return False
                start = (l0, i0)
            ed.setSelection(start[0], start[1], l1, i1)
            ok = ed.findFirstInSelection(expr, self._regex(), self._case(), self._word(), True, True, False, self._regex())
        else:
            ed.setSelection(l0, i0, l1, i1)
            ok = ed.findFirstInSelection(expr, self._regex(), self._case(), self._word(), False, True, False, self._regex())
        if ok:
            self._scope_end = ed.getSelection()[2:4]
        self._report(ok)
        return ok

    def _report(self, ok: bool) -> None:
        if ok:
            ed = self.get_editor()
            if ed is not None:
                line, index = ed.getCursorPosition()
                self.lbl_status.setText(f"已找到：第 {line + 1} 行")
        else:
            self.lbl_status.setText("未找到匹配内容")

    def count_matches(self) -> int:
        ed = self.get_editor()
        expr = self.find_edit.text()
        if ed is None or not expr:
            return 0
        if self.chk_scope.isChecked() and ed.hasSelectedText():
            text = ed.selectedText()
        else:
            text = ed.text()
        count = len(self._find_all(text, expr))
        self.lbl_status.setText(f"共 {count} 处匹配")
        return count

    def _find_all(self, text: str, expr: str) -> list[re.Match | int]:
        if self._regex():
            try:
                return list(re.finditer(expr, text, self._flags()))
            except re.error:
                return []
        needles = expr if self._case() else expr.lower()
        haystack = text if self._case() else text.lower()
        out, pos = [], 0
        word = self._word()
        while True:
            idx = haystack.find(needles, pos)
            if idx < 0:
                break
            if word and not self._is_word_boundary(haystack, idx, len(needles)):
                pos = idx + 1
                continue
            out.append(idx)
            pos = idx + max(1, len(needles))
        return out

    @staticmethod
    def _is_word_boundary(text: str, idx: int, length: int) -> bool:
        before = text[idx - 1] if idx > 0 else ""
        after = text[idx + length] if idx + length < len(text) else ""
        return not (before.isalnum() or before == "_") and not (after.isalnum() or after == "_")

    # ------------------------------------------------------------------ 替换
    def replace_one(self) -> None:
        ed = self.get_editor()
        expr = self.find_edit.text()
        replacement = self.replace_edit.text()
        if ed is None or not expr:
            return
        if ed.hasSelectedText():
            matched = ed.selectedText()
            if self._selected_matches(matched, expr):
                ed.replaceSelectedText(self._expand(matched, replacement))
                self.lbl_status.setText("已替换 1 处")
        self.find_next(True)

    def _selected_matches(self, matched: str, expr: str) -> bool:
        if self._regex():
            try:
                return re.fullmatch(expr, matched, self._flags()) is not None
            except re.error:
                return False
        if self._case():
            return matched == expr
        return matched.lower() == expr.lower()

    def replace_all(self) -> int:
        ed = self.get_editor()
        expr = self.find_edit.text()
        replacement = self.replace_edit.text()
        if ed is None or not expr:
            return 0
        if self.chk_scope.isChecked() and ed.hasSelectedText():
            old = ed.selectedText()
            new = self._replace_in_text(old, expr, replacement)
            if new != old:
                ed.replaceSelectedText(new)
            count = len(self._find_all(old, expr))
            self.lbl_status.setText(f"选区中已替换 {count} 处")
            return count

        count = 0
        line, index = 0, 0
        ed.beginUndoAction()
        try:
            while count < 50000:
                if not ed.findFirst(expr, self._regex(), self._case(), self._word(),
                                    False, True, line, index, True, False, self._regex()):
                    break
                matched = ed.selectedText()
                ed.replaceSelectedText(self._expand(matched, replacement))
                line, index = ed.getCursorPosition()
                count += 1
        finally:
            ed.endUndoAction()
        self.lbl_status.setText(f"共替换 {count} 处")
        return count

    def _replace_in_text(self, text: str, expr: str, replacement: str) -> str:
        if self._regex():
            try:
                return re.sub(expr, replacement, text, flags=self._flags())
            except re.error:
                return text
        if self._case():
            return text.replace(expr, replacement)
        return re.sub(re.escape(expr), replacement.replace("\\", "\\\\"), text, flags=re.IGNORECASE)

    # ------------------------------------------------------------------ 事件
    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close_panel()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.find_edit.hasFocus():
            self.find_next(not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            return
        super().keyPressEvent(event)

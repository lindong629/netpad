"""编辑器控件：行号、折叠、主题、矩形列选区、多光标、列/行编辑操作。"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

from PyQt6.QtCore import QEvent, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QKeyEvent, QKeySequence
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.Qsci import QsciScintilla

from . import lexers
from .lexers import LANGUAGES, apply_palette, language_comment_token, mono_font

SCI = QsciScintilla


@dataclass
class Rect:
    """矩形列选区：行 l0..l1，列 c0..c1（左闭右开，列按显示宽度计算）。"""
    l0: int
    c0: int
    l1: int
    c1: int

    @property
    def line_count(self) -> int:
        return self.l1 - self.l0 + 1

    @property
    def col_count(self) -> int:
        return self.c1 - self.c0


class Editor(QsciScintilla):
    """单文档编辑区。"""

    zoomChanged = pyqtSignal(int)
    rectModeChanged = pyqtSignal(bool)
    appendRequested = pyqtSignal()
    jsonFormatRequested = pyqtSignal()
    jsonMinifyRequested = pyqtSignal()
    filesDropped = pyqtSignal(list)

    def __init__(self, palette: dict, settings: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self.palette_conf = palette
        self.settings = dict(settings)
        self.path: str | None = None
        self.encoding = "utf-8"
        self.bom = False
        self.lang = "text"
        self.eol_key = "lf"
        self.file_mtime = None
        self._lexer = None
        self._forced_dirty = False
        # 编辑器原生就是拖放目标；在 Scintilla 处理前截获文件拖放，交给主窗口打开
        self.viewport().installEventFilter(self)

        self.setUtf8(True)
        self.setBraceMatching(SCI.BraceMatch.SloppyBraceMatch)
        self.setAutoIndent(True)
        self.setAutoCompletionSource(SCI.AutoCompletionSource.AcsDocument)
        self.setAutoCompletionThreshold(2)
        self.setAutoCompletionCaseSensitivity(False)
        self.setAutoCompletionReplaceWord(True)
        self.setWrapMode(SCI.WrapMode.WrapNone)
        self.setCaretLineVisible(True)
        self.setCaretWidth(2)
        self.setEolMode(SCI.EolMode.EolUnix)
        self.setMarginType(0, SCI.MarginType.NumberMargin)
        self.setMarginWidth(0, "000000")
        self.setMarginLineNumbers(0, True)
        self.setMarginType(1, SCI.MarginType.SymbolMargin)
        self.setMarginWidth(1, 16)
        self.markerDefine(SCI.MarkerSymbol.Circle, 0)
        self.setMarginMarkerMask(1, 0b1)
        self.setMarginType(2, SCI.MarginType.SymbolMargin)
        self.setMarginWidth(2, 14)
        self.setMarginMarkerMask(2, SCI.SC_MASK_FOLDERS)
        self.setFolding(SCI.FoldStyle.PlainFoldStyle, 2)
        self.setFoldMarginColors(QColor("#EDEFF2"), QColor("#FFFFFF"))

        # 列选择：Alt/Option + 拖动；允许光标进入行尾之外的虚拟列
        self.SendScintilla(SCI.SCI_SETRECTANGULARSELECTIONMODIFIER, 4)  # SC_ALT
        # 只给矩形列选区开虚拟空间；SCVS_USERACCESSIBLE 会让普通点击/方向键
        # 把光标停到行末空白处，输入时凭空插入空格，这里明确不启用。
        virtual = getattr(SCI, "SCVS_RECTANGULARSELECTION", 1)
        self.SendScintilla(SCI.SCI_SETVIRTUALSPACEOPTIONS, virtual)
        # 多光标
        self.SendScintilla(SCI.SCI_SETMULTIPLESELECTION, 1)
        self.SendScintilla(SCI.SCI_SETADDITIONALSELECTIONTYPING, 1)
        self.SendScintilla(SCI.SCI_SETADDITIONALSELALPHA, 110)
        self.SendScintilla(SCI.SCI_SETADDITIONALCARETSVISIBLE, 1)

        self.apply_settings(self.settings)
        self.set_language("text")
        self._rect_mode = False

    # ------------------------------------------------------------------ 外观
    def apply_theme(self, palette: dict) -> None:
        self.palette_conf = palette
        self.setPaper(QColor(palette["bg"]))
        self.setColor(QColor(palette["fg"]))
        # setPaper/setColor 不会写进 Scintilla 的 STYLE_DEFAULT，深色主题下
        # 空白区和未着色文本仍会沿用默认白底，因此显式设置再清空样式表。
        self.SendScintilla(SCI.SCI_STYLESETBACK, SCI.STYLE_DEFAULT, QColor(palette["bg"]))
        self.SendScintilla(SCI.SCI_STYLESETFORE, SCI.STYLE_DEFAULT, QColor(palette["fg"]))
        self.SendScintilla(SCI.SCI_STYLECLEARALL)
        self.setCaretForegroundColor(QColor(palette["caret"]))
        self.setCaretLineBackgroundColor(QColor(palette["caret_line"]))
        self.setSelectionBackgroundColor(QColor(palette["sel_bg"]))
        self.setSelectionForegroundColor(QColor(palette["sel_fg"]))
        self.setMarginsBackgroundColor(QColor(palette["margin_bg"]))
        self.setMarginsForegroundColor(QColor(palette["margin_fg"]))
        self.setMarginsFont(mono_font(self.settings.get("font_size", 13),
                                     self.settings.get("font_family") or None))
        self.setFoldMarginColors(QColor(palette["fold_bg"]), QColor(palette["bg"]))
        self.setMarkerBackgroundColor(QColor(palette["ui_accent"]), 0)
        self.setMarkerForegroundColor(QColor("#FFFFFF"), 0)
        self.setIndentationGuidesForegroundColor(QColor(palette["indent"]))
        self.setWhitespaceForegroundColor(QColor(palette["whitespace"]))
        self.setWhitespaceBackgroundColor(QColor(palette["bg"]))
        self.setIndicatorForegroundColor(QColor(palette["ui_accent"]))
        apply_palette(self._lexer, palette, self.lang)

        # 行号样式、折叠符号、括号匹配颜色
        self.SendScintilla(SCI.SCI_STYLESETFORE, SCI.STYLE_LINENUMBER, QColor(palette["margin_fg"]))
        self.SendScintilla(SCI.SCI_STYLESETBACK, SCI.STYLE_LINENUMBER, QColor(palette["margin_bg"]))
        for marker, color in (
            (SCI.SC_MARKNUM_FOLDER, palette["fold_fg"]),
            (SCI.SC_MARKNUM_FOLDEROPEN, palette["fold_fg"]),
            (SCI.SC_MARKNUM_FOLDEREND, palette["fold_fg"]),
            (SCI.SC_MARKNUM_FOLDEROPENMID, palette["fold_fg"]),
            (SCI.SC_MARKNUM_FOLDERMIDTAIL, palette["fold_fg"]),
            (SCI.SC_MARKNUM_FOLDERTAIL, palette["fold_fg"]),
        ):
            self.SendScintilla(SCI.SCI_MARKERSETFORE, marker, QColor(color))
            self.SendScintilla(SCI.SCI_MARKERSETBACK, marker, QColor(palette["fold_bg"]))
        self.setMatchedBraceForegroundColor(QColor(palette["brace_good"]))
        self.setMatchedBraceBackgroundColor(QColor(palette["caret_line"]))
        self.setUnmatchedBraceForegroundColor(QColor(palette["brace_bad"]))
        self.setUnmatchedBraceBackgroundColor(QColor(palette["caret_line"]))
        self.setEdgeColor(QColor(palette["edge"]))
        self.viewport().update()

    def apply_settings(self, settings: dict) -> None:
        self.settings.update(settings)
        size = self.settings.get("font_size", 13)
        font = mono_font(size, self.settings.get("font_family") or None)
        self.setFont(font)
        self.setMarginsFont(font)
        tab = self.settings.get("tab_width", 4)
        self.setTabWidth(tab)
        self.setIndentationsUseTabs(not self.settings.get("use_spaces", True))
        self.setIndentationWidth(0 if not self.settings.get("use_spaces", True) else tab)
        self.setIndentationGuides(self.settings.get("indent_guides", True))
        self.set_wrap(bool(self.settings.get("wrap", False)))
        self.setMarginLineNumbers(0, self.settings.get("line_numbers", True))
        self.setMarginWidth(0, "000000" if self.settings.get("line_numbers", True) else 0)
        ws = SCI.WhitespaceVisibility.WsVisible if self.settings.get("show_whitespace", False) \
            else SCI.WhitespaceVisibility.WsInvisible
        self.setWhitespaceVisibility(ws)
        self.setEolVisibility(self.settings.get("show_eol", False))
        self.setFolding(SCI.FoldStyle.PlainFoldStyle if self.settings.get("folding", True)
                        else SCI.FoldStyle.NoFoldStyle, 2)
        self.setMarginWidth(2, 14 if self.settings.get("folding", True) else 0)
        self.setAutoIndent(self.settings.get("auto_indent", True))
        self.apply_theme(self.palette_conf)

    def scroll_to_left(self) -> None:
        self.SendScintilla(SCI.SCI_SETXOFFSET, 0)

    def set_wrap(self, on: bool) -> None:
        self.settings["wrap"] = bool(on)
        self.setWrapMode(SCI.WrapMode.WrapWord if on else SCI.WrapMode.WrapNone)
        if on:
            self.setWrapVisualFlags(SCI.WrapVisualFlag.WrapFlagByText)
            self.setWrapIndentMode(SCI.WrapIndentMode.WrapIndentSame)

    def isModified(self) -> bool:
        """恢复自备份的缓冲区需要保持“未保存”状态，Scintilla 的 setModified 在
        某些空撤销栈场景下不生效，这里补一个显式标记。"""
        return self._forced_dirty or super().isModified()

    def setModified(self, modified: bool) -> None:
        self._forced_dirty = False
        super().setModified(modified)

    def mark_modified(self) -> None:
        self._forced_dirty = True
        self.modificationChanged.emit(True)

    def set_language(self, lang: str, force: bool = False) -> None:
        lang = {"cisco": "network", "huawei": "network", "h3c": "network"}.get(lang, lang)
        if lang not in LANGUAGES:
            lang = "text"
        if not force and lang == self.lang and self._lexer is not None:
            return
        self.lang = lang
        factory = LANGUAGES[lang]["make"]
        lexer = factory()
        self._lexer = lexer
        if lexer is None:
            self.setLexer(None)
        else:
            apply_palette(lexer, self.palette_conf, lang)
            self.setLexer(lexer)
        self.apply_theme(self.palette_conf)

    @property
    def lexer_obj(self):
        return self._lexer

    # ------------------------------------------------------------------ 选区
    def is_rect_selection(self) -> bool:
        return bool(self.SendScintilla(SCI.SCI_SELECTIONISRECTANGLE))

    def rect_bounds(self) -> Rect | None:
        if not self.is_rect_selection():
            return None
        F = self.SendScintilla
        anchor = F(SCI.SCI_GETRECTANGULARSELECTIONANCHOR)
        caret = F(SCI.SCI_GETRECTANGULARSELECTIONCARET)
        l0 = self.lineIndexFromPosition(anchor)[0]
        c0 = F(SCI.SCI_GETCOLUMN, anchor) + F(SCI.SCI_GETRECTANGULARSELECTIONANCHORVIRTUALSPACE)
        l1 = self.lineIndexFromPosition(caret)[0]
        c1 = F(SCI.SCI_GETCOLUMN, caret) + F(SCI.SCI_GETRECTANGULARSELECTIONCARETVIRTUALSPACE)
        if l0 > l1:
            l0, l1 = l1, l0
        if c0 > c1:
            c0, c1 = c1, c0
        return Rect(l0, c0, l1, c1)

    def set_rect_selection(self, l0: int, c0: int, l1: int, c1: int) -> None:
        F = self.SendScintilla
        F(SCI.SCI_SETSELECTIONMODE, SCI.SC_SEL_RECTANGLE)
        i0, pad0 = self._col_to_index(l0, c0)
        i1, pad1 = self._col_to_index(l1, c1)
        F(SCI.SCI_SETRECTANGULARSELECTIONANCHOR, self.positionFromLineIndex(l0, i0))
        F(SCI.SCI_SETRECTANGULARSELECTIONANCHORVIRTUALSPACE, pad0)
        F(SCI.SCI_SETRECTANGULARSELECTIONCARET, self.positionFromLineIndex(l1, i1))
        F(SCI.SCI_SETRECTANGULARSELECTIONCARETVIRTUALSPACE, pad1)

    def clear_selection(self) -> None:
        self.SendScintilla(SCI.SCI_SETSELECTIONMODE, SCI.SC_SEL_STREAM)
        self.SendScintilla(SCI.SCI_CLEARSELECTIONS)
        self.setSelection(0, 0, 0, 0)

    def selected_line_range(self) -> tuple[int, int]:
        """返回流式选区覆盖的行范围（含末行，仅当末行有选中内容时包含）。"""
        if self.hasSelectedText():
            l0, i0, l1, i1 = self.getSelection()
        else:
            line, index = self.getCursorPosition()
            return line, line
        if l1 > l0 and i1 == 0:
            l1 -= 1
        return l0, max(l0, l1)

    def _col_to_index(self, line: int, col: int) -> tuple[int, int]:
        """把显示列转换成行内字符下标；返回 (下标, 需要补齐的空格数)。"""
        text = self.text(line).rstrip("\r\n")
        tab = max(1, self.tabWidth())
        visual = 0
        for i, ch in enumerate(text):
            if visual >= col:
                return i, 0
            visual += tab - (visual % tab) if ch == "\t" else 1
        return len(text), max(0, col - visual)

    def rect_lines(self) -> list[tuple[int, str, int, int, int, int]]:
        """返回矩形选区内每行：(行号, 文本, 起始下标, 结束下标, 起始补齐, 结束补齐)。"""
        b = self.rect_bounds()
        if not b:
            return []
        out = []
        for line in range(b.l0, b.l1 + 1):
            text = self.text(line).rstrip("\r\n")
            i0, pad0 = self._col_to_index(line, b.c0)
            i1, pad1 = self._col_to_index(line, b.c1)
            if i1 < i0:
                i1 = i0
            out.append((line, text, i0, i1, pad0, pad1))
        return out

    def rect_selected_text(self) -> str:
        return "\n".join(text[i0:i1] for _l, text, i0, i1, _p0, _p1 in self.rect_lines())

    # ------------------------------------------------------------------ 列操作
    def paste_structured(self) -> bool:
        """把剪贴板按行填进矩形选区/多光标选区；普通单选区交给原生粘贴。"""
        text = QApplication.clipboard().text()
        if not text:
            return False
        lines = text.replace("\r\n", "\n").replace("\r", "\n").splitlines() or [""]
        if self.is_rect_selection():
            return self._paste_rect(lines)
        if self.SendScintilla(SCI.SCI_GETSELECTIONS) > 1:
            return self._paste_multicaret(lines)
        return False

    def paste(self) -> None:
        """覆盖 QScintilla 粘贴：列选区/多光标走按行填充。"""
        if not self.paste_structured():
            super().paste()

    def _paste_rect(self, lines: list[str]) -> bool:
        b = self.rect_bounds()
        rows = self.rect_lines()
        if not b or not rows:
            return False
        values = [lines[i % len(lines)] for i in range(len(rows))]
        self.beginUndoAction()
        try:
            for (line, _text, i0, i1, pad, _p1), value in reversed(list(zip(rows, values))):
                if i1 > i0:
                    start = self.positionFromLineIndex(line, i0)
                    self.SendScintilla(SCI.SCI_DELETERANGE, start, i1 - i0)
                insert = " " * pad + value
                if insert:
                    self._insert_at_pos(self.positionFromLineIndex(line, i0), insert)
        finally:
            self.endUndoAction()
        width = max(len(v) for v in values)
        self.set_rect_selection(b.l0, b.c0, b.l1, b.c0 + width)
        return True

    def _paste_multicaret(self, lines: list[str]) -> bool:
        F = self.SendScintilla
        count = F(SCI.SCI_GETSELECTIONS)
        ranges = []
        for i in range(count):
            start = F(SCI.SCI_GETSELECTIONNSTART, i)
            end = F(SCI.SCI_GETSELECTIONNEND, i)
            ranges.append((min(start, end), max(start, end)))
        ranges.sort()
        values = [lines[i % len(lines)] for i in range(len(ranges))]
        self.beginUndoAction()
        try:
            for (start, end), value in reversed(list(zip(ranges, values))):
                if end > start:
                    F(SCI.SCI_DELETERANGE, start, end - start)
                if value:
                    self._insert_at_pos(start, value)
        finally:
            self.endUndoAction()
        F(SCI.SCI_CLEARSELECTIONS)
        F(SCI.SCI_SETMULTIPLESELECTION, 0)
        top_start = ranges[0][0]
        end_pos = top_start + len(values[0])
        line, index = self.lineIndexFromPosition(end_pos)
        self.setCursorPosition(line, index)
        return True

    def _insert_at_pos(self, pos: int, text: str) -> None:
        self.SendScintilla(SCI.SCI_INSERTTEXT, pos, text.encode("utf-8"))

    def column_insert(self, text: str, where: str = "before") -> bool:
        """在列选区每行的左/右侧插入文本。"""
        lines = self.rect_lines()
        b = self.rect_bounds()
        if not lines or not b:
            return False
        self.beginUndoAction()
        try:
            for line, _t, i0, i1, pad0, pad1 in reversed(lines):
                if where == "before":
                    index, pad = i0, pad0
                else:
                    index, pad = i1, pad1
                text_full = " " * pad + text if pad else text
                pos = self.positionFromLineIndex(line, index)
                self._insert_at_pos(pos, text_full)
        finally:
            self.endUndoAction()
        self.set_rect_selection(b.l0, b.c0, b.l1, b.c1 if where == "before" else b.c1 + len(text))
        return True

    def column_delete(self) -> bool:
        b = self.rect_bounds()
        if not b:
            return False
        self.beginUndoAction()
        try:
            for line, _text, i0, i1, _p0, _p1 in reversed(self.rect_lines()):
                if i1 > i0:
                    start = self.positionFromLineIndex(line, i0)
                    end = self.positionFromLineIndex(line, i1)
                    self.SendScintilla(SCI.SCI_DELETERANGE, start, end - start)
        finally:
            self.endUndoAction()
        self.set_rect_selection(b.l0, b.c0, b.l1, b.c0)
        return True

    def column_replace(self, text: str) -> bool:
        b = self.rect_bounds()
        if not b:
            return False
        self.beginUndoAction()
        try:
            for line, _t, i0, i1, pad, _p1 in reversed(self.rect_lines()):
                if pad:
                    self._insert_at_pos(self.positionFromLineIndex(line, i0), " " * pad)
                if i1 > i0:
                    start = self.positionFromLineIndex(line, i0)
                    self.SendScintilla(SCI.SCI_DELETERANGE, start, i1 - i0)
                self._insert_at_pos(self.positionFromLineIndex(line, i0), text)
        finally:
            self.endUndoAction()
        self.set_rect_selection(b.l0, b.c0, b.l1, b.c0 + len(text))
        return True

    def column_fill(self, char: str) -> bool:
        b = self.rect_bounds()
        if not b:
            return False
        return self.column_replace(char * max(1, b.col_count))

    def column_to_multicaret(self) -> bool:
        """把矩形列选区拆成每行一个光标，之后输入会同时写入所有行。"""
        lines = self.rect_lines()
        if not lines:
            return False
        F = self.SendScintilla
        F(SCI.SCI_CLEARSELECTIONS)
        F(SCI.SCI_SETMULTIPLESELECTION, 1)
        F(SCI.SCI_SETADDITIONALSELECTIONTYPING, 1)
        first = lines[0]
        self.setCursorPosition(first[0], first[2])
        for line, _t, i0, _i1, _pad0, _pad1 in lines[1:]:
            pos = self.positionFromLineIndex(line, i0)
            F(SCI.SCI_ADDSELECTION, pos, pos)
        F(SCI.SCI_SCROLLCARET)
        return True

    def set_column_mode(self, on: bool) -> None:
        self._rect_mode = bool(on)
        self.SendScintilla(SCI.SCI_SETSELECTIONMODE,
                           SCI.SC_SEL_RECTANGLE if on else SCI.SC_SEL_STREAM)
        self.rectModeChanged.emit(on)

    def column_mode(self) -> bool:
        return self._rect_mode

    def selected_column(self) -> tuple[int, int]:
        line, index = self.getCursorPosition()
        return index, self.SendScintilla(SCI.SCI_GETCOLUMN, self.positionFromLineIndex(line, index))

    # ------------------------------------------------------------------ 行操作
    def duplicate_line(self) -> None:
        self.SendScintilla(SCI.SCI_LINEDUPLICATE)
        self.SendScintilla(SCI.SCI_SCROLLCARET)

    def delete_line(self) -> None:
        self.SendScintilla(SCI.SCI_LINEDELETE)

    def move_lines(self, up: bool) -> None:
        self.SendScintilla(SCI.SCI_MOVESELECTEDLINESUP if up else SCI.SCI_MOVESELECTEDLINESDOWN)

    def join_lines(self) -> None:
        """把选中的多行合并成一行（行间补一个空格）。

        不用 SCI_LINESJOIN：Qt6 无头/辅助功能模式下该原生指令会在修改通知里
        反复计算文档字符数，遇到 4～5 字符的短文档也会把界面卡死。
        """
        l0, l1 = self.selected_line_range()
        if not self.hasSelectedText():
            line, _ = self.getCursorPosition()
            if line >= self.lines() - 1:
                return
            l0, l1 = line, line + 1
        if l1 <= l0:
            return
        lines = [self.text(i).rstrip("\r\n") for i in range(l0, l1 + 1)]
        joined = lines[0].rstrip()
        for nxt in lines[1:]:
            part = nxt.strip()
            if not part:
                continue
            joined = joined + (" " if joined and not joined.endswith(" ") else "") + part
        self.replace_line_block(l0, l1, [joined])
        self.setCursorPosition(l0, 0)

    def selected_block(self) -> tuple[int, int, list[str]] | None:
        l0, l1 = self.selected_line_range()
        if l1 < l0:
            return None
        lines = [self.text(i).rstrip("\r\n") for i in range(l0, l1 + 1)]
        return l0, l1, lines

    def replace_line_block(self, l0: int, l1: int, lines: list[str]) -> None:
        start = self.positionFromLineIndex(l0, 0)
        end = self.positionFromLineIndex(l1, len(self.text(l1).rstrip("\r\n")))
        self.beginUndoAction()
        try:
            self.SendScintilla(SCI.SCI_DELETERANGE, start, end - start)
            self._insert_at_pos(start, "\n".join(lines))
        finally:
            self.endUndoAction()
        self.setSelection(l0, 0, l0 + len(lines) - 1, len(lines[-1]))

    def sort_lines(self, descending: bool = False, case_sensitive: bool = True) -> bool:
        block = self.selected_block()
        if not block:
            return False
        l0, l1, lines = block
        key = (lambda s: s) if case_sensitive else (lambda s: s.lower())
        lines.sort(key=key, reverse=descending)
        self.replace_line_block(l0, l1, lines)
        return True

    def dedupe_lines(self, case_sensitive: bool = True) -> bool:
        block = self.selected_block()
        if not block:
            return False
        l0, l1, lines = block
        seen, out = set(), []
        for line in lines:
            key = line if case_sensitive else line.lower()
            if key not in seen:
                seen.add(key)
                out.append(line)
        if not out:
            return False
        self.replace_line_block(l0, l1, out)
        return True

    def reverse_lines(self) -> bool:
        block = self.selected_block()
        if not block:
            return False
        l0, l1, lines = block
        self.replace_line_block(l0, l1, list(reversed(lines)))
        return True

    def strip_trailing_spaces(self) -> bool:
        l0, l1 = self.selected_line_range()
        lines = [self.text(i).rstrip("\r\n").rstrip() for i in range(l0, l1 + 1)]
        self.replace_line_block(l0, l1, lines)
        return True

    def strip_leading_spaces(self) -> bool:
        l0, l1 = self.selected_line_range()
        lines = [self.text(i).rstrip("\r\n").lstrip() for i in range(l0, l1 + 1)]
        self.replace_line_block(l0, l1, lines)
        return True

    def add_line_numbers(self, start: int = 1, step: int = 1, sep: str = "  ", zero_pad: int = 0) -> bool:
        block = self.selected_block()
        if not block:
            return False
        l0, l1, lines = block
        out = []
        n = start
        for line in lines:
            num = str(n).zfill(zero_pad) if zero_pad else str(n)
            out.append(f"{num}{sep}{line}")
            n += step
        self.replace_line_block(l0, l1, out)
        return True

    def append_to_lines(self, suffix: str, add_space: bool = True) -> int:
        """给选中的每一行末尾统一追加文本；空白行跳过。"""
        if not suffix:
            return 0
        if self.is_rect_selection():
            b = self.rect_bounds()
            if b is None:
                return 0
            l0, l1 = b.l0, b.l1
            lines = [self.text(i).rstrip("\r\n") for i in range(l0, l1 + 1)]
        else:
            block = self.selected_block()
            if not block:
                return 0
            l0, l1, lines = block
        out, count = [], 0
        for line in lines:
            if not line.strip():
                out.append(line)
                continue
            add = suffix if (not add_space or not line
                             or line.endswith((" ", "\t"))) else " " + suffix
            out.append(line + add)
            count += 1
        if count:
            self.replace_line_block(l0, l1, out)
        return count

    def add_affix(self, prefix: str = "", suffix: str = "") -> bool:
        block = self.selected_block()
        if not block:
            return False
        l0, l1, lines = block
        out = [f"{prefix}{line}{suffix}" for line in lines]
        self.replace_line_block(l0, l1, out)
        return True

    def filter_lines(self, keyword: str, invert: bool = False, regex: bool = False) -> bool:
        block = self.selected_block()
        if not block or not keyword:
            return False
        l0, l1, lines = block
        try:
            pat = re.compile(keyword) if regex else None
        except re.error:
            return False
        if pat:
            out = [ln for ln in lines if bool(pat.search(ln)) != invert]
        else:
            out = [ln for ln in lines if (keyword.lower() in ln.lower()) != invert]
        self.replace_line_block(l0, l1, out)
        return True

    def align_by(self, sep: str, pad: str = " ") -> bool:
        """把选中行按第一个 sep 对齐。"""
        block = self.selected_block()
        if not block:
            return False
        l0, l1, lines = block
        rows, widths = [], []
        for line in lines:
            idx = line.find(sep) if sep else -1
            if idx >= 0:
                rows.append([line[:idx].rstrip(), sep, line[idx + len(sep):].lstrip()])
                widths.append(len(line[:idx].rstrip()))
            else:
                rows.append([line, "", ""])
                widths.append(len(line))
        width = max(widths) if widths else 0
        out = []
        for left, mid, right in rows:
            if not mid:
                out.append(left)
            else:
                out.append(left.ljust(width) + pad + mid.ljust(1) + right)
        self.replace_line_block(l0, l1, out)
        return True

    def convert_case(self, mode: str) -> bool:
        """转换选中文字的大小写；保留选区，整次替换可一次撤销。"""
        had_selection = self.hasSelectedText()
        if had_selection:
            l0, i0, l1, i1 = self.getSelection()
            if (l1, i1) < (l0, i0):
                l0, i0, l1, i1 = l1, i1, l0, i0
        else:
            line, _ = self.getCursorPosition()
            l0, i0, l1, i1 = line, 0, line, len(self.text(line).rstrip("\r\n"))
            self.setSelection(l0, i0, l1, i1)
        text = self.selectedText()
        if mode == "upper":
            new = text.upper()
        elif mode == "lower":
            new = text.lower()
        elif mode == "title":
            new = text.title()
        elif mode == "camel":
            parts = re.split(r"[_\-\s]+", text.strip())
            new = parts[0].lower() + "".join(w.capitalize() for w in parts[1:]) if parts else text
        else:
            return False
        if new == text:
            return False
        self.beginUndoAction()
        try:
            self.replaceSelectedText(new)
        finally:
            self.endUndoAction()
        if "\n" in new:
            end_line = l0 + new.count("\n")
            end_idx = len(new.rsplit("\n", 1)[1])
        else:
            end_line, end_idx = l0, i0 + len(new)
        self.setSelection(l0, i0, end_line, end_idx)
        return True

    def toggle_comment(self, token: str) -> None:
        l0, l1 = self.selected_line_range()
        lines = [self.text(i).rstrip("\r\n") for i in range(l0, l1 + 1)]
        non_empty = [ln for ln in lines if ln.strip()]
        if not non_empty:
            return
        commented = all(ln.lstrip().startswith(token) for ln in non_empty)
        if commented:
            new = []
            for ln in lines:
                m = re.match(rf"(\s*){re.escape(token)}(?: )?", ln)
                new.append(m.group(1) + ln[m.end():] if m else ln)
        else:
            indent = min((len(ln) - len(ln.lstrip()) for ln in non_empty), default=0)
            new = [(ln[:indent] + token + " " + ln[indent:]) if ln.strip() else ln for ln in lines]
        self.replace_line_block(l0, l1, new)

    def tabs_to_spaces(self, width: int) -> bool:
        text = self.text()
        if "\t" not in text:
            return False
        self.beginUndoAction()
        try:
            self.setText(text.expandtabs(width))
        finally:
            self.endUndoAction()
        return True

    def spaces_to_tabs(self, width: int) -> bool:
        text = self.text()
        if "\t" in text or " " not in text:
            return False
        lines = []
        for line in text.splitlines():
            m = re.match(r"( +)", line)
            lead = m.group(1) if m else ""
            tabs = lead.count(" ") // width
            rest = " " * (len(lead) - tabs * width)
            lines.append("\t" * tabs + rest + line[len(lead):])
        self.beginUndoAction()
        try:
            self.setText("\n".join(lines))
        finally:
            self.endUndoAction()
        return True

    # ------------------------------------------------------------------ 书签
    def toggle_bookmark(self, line: int | None = None) -> None:
        if line is None:
            line, _ = self.getCursorPosition()
        markers = self.markersAtLine(line)
        if markers & 0b1:
            self.markerDelete(line, 0)
        else:
            self.markerAdd(line, 0)

    def goto_next_bookmark(self, forward: bool = True) -> None:
        line, _ = self.getCursorPosition()
        target = self.markerFindNext(line + 1, 0b1) if forward else self.markerFindPrevious(line - 1, 0b1)
        if target is None or target < 0:
            target = self.markerFindNext(0, 0b1) if forward else self.markerFindPrevious(self.lines() - 1, 0b1)
        if target is not None and target >= 0:
            self.setCursorPosition(target, 0)
            self.ensureLineVisible(target)

    # ------------------------------------------------------------------ 其它
    def zoom_in(self, steps: int = 1) -> None:
        for _ in range(steps):
            self.SendScintilla(SCI.SCI_ZOOMIN)
        self.zoomChanged.emit(self.SendScintilla(SCI.SCI_GETZOOM))

    def zoom_out(self, steps: int = 1) -> None:
        for _ in range(steps):
            self.SendScintilla(SCI.SCI_ZOOMOUT)
        self.zoomChanged.emit(self.SendScintilla(SCI.SCI_GETZOOM))

    def zoom_reset(self) -> None:
        self.SendScintilla(SCI.SCI_SETZOOM, 0)
        self.zoomChanged.emit(0)

    def current_zoom(self) -> int:
        return self.SendScintilla(SCI.SCI_GETZOOM)

    def current_indent(self) -> int:
        return self.SendScintilla(SCI.SCI_GETLINEINDENTATION, self.getCursorPosition()[0])

    def line_text(self, line: int) -> str:
        return self.text(line).rstrip("\r\n")

    def comment_token(self) -> str:
        if self.lang == "network":
            l0, l1 = self.selected_line_range()
            for line in range(l0, min(l1, self.lines() - 1) + 1):
                stripped = self.text(line).lstrip()
                if stripped.startswith("!"):
                    return "!"
                if stripped.startswith("#"):
                    return "#"
        return language_comment_token(self.lang)

    # ------------------------------------------------------------------ 事件
    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.matches(QKeySequence.StandardKey.Paste) and self.paste_structured():
            event.accept()
            return
        mods = event.modifiers()
        key = event.key()
        # Ctrl + 滚轮缩放由 wheelEvent 处理；这里补 Alt+Shift 方向键列选
        rect_map = {
            Qt.Key.Key_Down: SCI.SCI_LINEDOWNRECTEXTEND,
            Qt.Key.Key_Up: SCI.SCI_LINEUPRECTEXTEND,
            Qt.Key.Key_Left: SCI.SCI_CHARLEFTRECTEXTEND,
            Qt.Key.Key_Right: SCI.SCI_CHARRIGHTRECTEXTEND,
            Qt.Key.Key_Home: SCI.SCI_HOMERECTEXTEND,
            Qt.Key.Key_End: SCI.SCI_LINEENDRECTEXTEND,
        }
        if (mods & Qt.KeyboardModifier.AltModifier) and (mods & Qt.KeyboardModifier.ShiftModifier) \
                and key in rect_map:
            self.SendScintilla(rect_map[key])
            event.accept()
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0:
                self.zoom_in()
            elif delta < 0:
                self.zoom_out()
            event.accept()
            return
        super().wheelEvent(event)

    def mousePressEvent(self, event) -> None:
        # 普通模式点击行末右侧空白：光标必须落在最后一个字符之后；
        # 只有列块模式或按住 Alt 做矩形选区时才允许虚拟列。
        clamp = (event.button() == Qt.MouseButton.LeftButton
                 and not self._rect_mode
                 and not (event.modifiers() & Qt.KeyboardModifier.AltModifier))
        # Ctrl + 左键：添加一个额外光标（多光标编辑）
        if (event.modifiers() & Qt.KeyboardModifier.ControlModifier
                and not (event.modifiers() & Qt.KeyboardModifier.AltModifier)
                and event.button() == Qt.MouseButton.LeftButton):
            pos = self.SendScintilla(SCI.SCI_POSITIONFROMPOINTCLOSE,
                                     int(event.position().x()), int(event.position().y()))
            if pos is not None and pos >= 0:
                self.SendScintilla(SCI.SCI_SETMULTIPLESELECTION, 1)
                self.SendScintilla(SCI.SCI_SETADDITIONALSELECTIONTYPING, 1)
                self.SendScintilla(SCI.SCI_ADDSELECTION, pos, pos)
                event.accept()
                return
        super().mousePressEvent(event)
        if clamp:
            line, index = self.getCursorPosition()
            end = len(self.text(line).rstrip("\r\n"))
            if index > end:
                self.setCursorPosition(line, end)
        elif (self._rect_mode or (event.modifiers() & Qt.KeyboardModifier.AltModifier)) \
                and event.button() == Qt.MouseButton.LeftButton:
            self._rect_caret_from_click(event.position())

    def eventFilter(self, obj, event) -> bool:
        if obj is self.viewport():
            kind = event.type()
            if kind in (QEvent.Type.DragEnter, QEvent.Type.DragMove):
                if event.mimeData().hasUrls():
                    event.acceptProposedAction()
                    return True
            elif kind == QEvent.Type.Drop and event.mimeData().hasUrls():
                paths = [u.toLocalFile() for u in event.mimeData().urls()]
                paths = [p for p in paths if p and os.path.isfile(p)]
                if paths:
                    self.filesDropped.emit(paths)
                    event.acceptProposedAction()
                    return True
        return super().eventFilter(obj, event)

    def _rect_caret_from_click(self, point) -> None:
        """列块模式点击行末右侧时，把矩形光标放到对应的虚拟列。"""
        x, y = int(point.x()), int(point.y())
        pos = self.SendScintilla(SCI.SCI_POSITIONFROMPOINT, x, y)
        if pos is None or pos < 0:
            return
        line, _ = self.lineIndexFromPosition(pos)
        end_pos = self.positionFromLineIndex(line, len(self.text(line).rstrip("\r\n")))
        x_end = self.SendScintilla(SCI.SCI_POINTXFROMPOSITION, 0, end_pos)
        char_w = max(1, self.SendScintilla(SCI.SCI_TEXTWIDTH, 0, b"0"))
        if x <= x_end + char_w // 2:
            return
        extra = max(1, round((x - x_end) / char_w))
        self.SendScintilla(SCI.SCI_SETSELECTIONMODE, SCI.SC_SEL_RECTANGLE)
        self.SendScintilla(SCI.SCI_SETRECTANGULARSELECTIONANCHOR, end_pos)
        self.SendScintilla(SCI.SCI_SETRECTANGULARSELECTIONANCHORVIRTUALSPACE, extra)
        self.SendScintilla(SCI.SCI_SETRECTANGULARSELECTIONCARET, end_pos)
        self.SendScintilla(SCI.SCI_SETRECTANGULARSELECTIONCARETVIRTUALSPACE, extra)
        self.SendScintilla(SCI.SCI_SCROLLCARET)

    def make_context_menu(self):
        menu = self.createStandardContextMenu()
        std_paste = None
        paste_seq = QKeySequence(QKeySequence.StandardKey.Paste).toString()
        for act in menu.actions():
            label = act.text().replace("&", "").strip().lower()
            if act.shortcut().toString() == paste_seq or label in ("paste", "粘贴"):
                std_paste = act
                break
        multi = self.is_rect_selection() or self.SendScintilla(SCI.SCI_GETSELECTIONS) > 1
        if std_paste is not None:
            before = None
            acts = menu.actions()
            idx = acts.index(std_paste)
            if idx + 1 < len(acts):
                before = acts[idx + 1]
            menu.removeAction(std_paste)
            std_paste.deleteLater()
            act_paste = QAction("粘贴（按行填充）" if multi else "粘贴", self)
            act_paste.setShortcut(QKeySequence(QKeySequence.StandardKey.Paste))
            act_paste.triggered.connect(self.paste)
            if before is not None:
                menu.insertAction(before, act_paste)
            else:
                menu.addAction(act_paste)
        menu.addSeparator()
        act_rect = menu.addAction("列选区转多光标")
        act_rect.triggered.connect(self.column_to_multicaret)
        act_rect.setEnabled(self.is_rect_selection())
        act_dup = menu.addAction("复制当前行")
        act_dup.triggered.connect(self.duplicate_line)
        menu.addSeparator()
        act_append = menu.addAction("在选中行末追加…")
        act_append.triggered.connect(self.appendRequested.emit)
        menu.addSeparator()
        act_upper = menu.addAction("转为大写")
        act_upper.setEnabled(self.hasSelectedText())
        act_upper.triggered.connect(lambda: self.convert_case("upper"))
        act_lower = menu.addAction("转为小写")
        act_lower.setEnabled(self.hasSelectedText())
        act_lower.triggered.connect(lambda: self.convert_case("lower"))
        menu.addSeparator()
        act_json = menu.addAction("格式化 JSON")
        act_json.triggered.connect(self.jsonFormatRequested.emit)
        act_min = menu.addAction("压缩 JSON")
        act_min.triggered.connect(self.jsonMinifyRequested.emit)
        return menu

    def contextMenuEvent(self, event) -> None:
        menu = self.make_context_menu()
        menu.exec(event.globalPos())
        menu.deleteLater()

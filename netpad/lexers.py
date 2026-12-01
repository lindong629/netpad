"""语言高亮：内置 QScintilla 词法器 + 面向网络设备的自定义词法器。

支持：Python / YAML / Shell / Cisco IOS / 华为 VRP / H3C Comware，
另附 JSON、XML、INI、日志、Markdown、SQL、Batch 等常用格式。
"""

from __future__ import annotations

import re

from PyQt6.QtGui import QColor, QFont, QFontDatabase
from PyQt6.Qsci import (
    QsciLexer,
    QsciLexerCustom,
    QsciLexerBash,
    QsciLexerBatch,
    QsciLexerCPP,
    QsciLexerDiff,
    QsciLexerJSON,
    QsciLexerMarkdown,
    QsciLexerPython,
    QsciLexerSQL,
    QsciLexerXML,
    QsciLexerYAML,
)

# --------------------------------------------------------------------------- #
# 自定义词法器的样式编号
# --------------------------------------------------------------------------- #
S_TEXT = 1
S_COMMENT = 2
S_SECTION = 3
S_COMMAND = 4
S_VALUE = 5
S_STRING = 6
S_IP = 7
S_NUMBER = 8
S_PROMPT = 9
S_ALERT = 10

STYLE_NAMES = {
    S_TEXT: "普通文本",
    S_COMMENT: "注释",
    S_SECTION: "配置段 / 标题",
    S_COMMAND: "命令关键字",
    S_VALUE: "取值",
    S_STRING: "字符串",
    S_IP: "IP / MAC 地址",
    S_NUMBER: "数字",
    S_PROMPT: "设备提示符",
    S_ALERT: "告警",
}


FONT_FAMILY = ""


def mono_font(point_size: int = 13, family: str | None = None) -> QFont:
    """挑选本机可用的等宽字体。"""
    families = QFontDatabase.families()
    family = family or FONT_FAMILY
    if family and family in families:
        font = QFont(family, point_size)
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setFixedPitch(True)
        return font
    for cand in ("JetBrains Mono", "SF Mono", "Menlo", "Consolas", "Cascadia Mono",
                 "DejaVu Sans Mono", "Liberation Mono", "Courier New"):
        if cand in families:
            font = QFont(cand, point_size)
            break
    else:
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPointSize(point_size)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setFixedPitch(True)
    return font


# --------------------------------------------------------------------------- #
# 网络设备配置关键字
# --------------------------------------------------------------------------- #
_CISCO_SECTIONS = """
interface router ip ipv6 access-list route-map class-map policy-map crypto line vlan
spanning-tree aaa snmp-server ntp logging service hostname username enable banner
dial-peer voice zone object-group nat flow mpls controller track bfd key license
platform redundancy monitor archive event parameter template device
""".split()

_CISCO_COMMANDS = """
no shutdown description switchport channel-group vrrp standby network neighbor
redistribute permit deny end exit write copy show debug enable disable configure
terminal clear ping traceroute service logging snmp ntp clock hostname username
password secret banner login access list map policy class bandwidth priority queue
default information source destination route router address family version mtu
duplex speed cdp lldp dot1x radius tacacs tunnel encapsulation set match call media
vad codec compress dtmf rtp sip h323 mgcp erp stp trunk switchport port-security
""".split()

_HUAWEI_SECTIONS = """
sysname interface port vlan stp ospf bgp isis rip acl rule traffic-filter qos igmp
vrrp firewall nat dhcp dns ntp snmp syslog info-center user-interface aaa local-user
authorization authentication radius-server tacacs-server undo quit return save reset
startup import export description shutdown speed duplex mtu ip ipv6 arp mac-address
loopback null ip-pool ipv6-pool multicast pim mpls l2vpn vsi vbd ifm gvrp
""".split()

_HUAWEI_COMMANDS = """
display show undo quit return save reset startup import export description shutdown
speed duplex mtu ip address route-static default-route-static arp mac-address
loopback null ip-pool dhcp-server dns-server ntp-server snmp-agent syslog
info-center user-interface local-user authorization authentication radius-server
tacacs-server traffic-filter acl rule qos igmp vrrp firewall nat stp ospf bgp isis
rip multicast pim mpls l2vpn vsi vbd ifm gvrp poe port link-mode trunk
""".split()

_H3C_SECTIONS = """
sysname interface port link-mode vlan stp ospf bgp isis rip acl rule traffic-filter
qos igmp vrrp nat dhcp dns ntp snmp info-center user-interface aaa local-user
authorization authentication radius-server-template tacacs-server-template undo quit
return save reset startup import export description shutdown speed duplex mtu ip ipv6
arp mac-address loopback null ip-pool ipv6-pool multicast pim mpls l2vpn vsi vbd irf
mlag poe wlan ap portal security packet-filter ipsec ike sa proposal tunnel
""".split()

_H3C_COMMANDS = """
display undo quit return save reset startup import export description shutdown speed
duplex mtu ip address route-static arp mac-address loopback null ip-pool dhcp-server
dns-server ntp-service snmp-agent info-center user-interface local-user
authorization authentication radius-server-template tacacs-server-template
traffic-filter acl rule qos igmp vrrp nat stp ospf bgp isis rip multicast pim mpls
l2vpn vsi vbd irf mlag poe port link-mode trunk packet-filter ipsec ike sa proposal
""".split()

NETWORK_PROFILES = {
    "cisco": {"title": "Cisco IOS", "sections": _CISCO_SECTIONS, "commands": _CISCO_COMMANDS,
              "lang": "cisco", "comment": "!"},
    "huawei": {"title": "华为 VRP", "sections": _HUAWEI_SECTIONS, "commands": _HUAWEI_COMMANDS,
               "lang": "huawei", "comment": "#"},
    "h3c": {"title": "H3C Comware", "sections": _H3C_SECTIONS, "commands": _H3C_COMMANDS,
            "lang": "h3c", "comment": "#"},
}

_TOKEN_RE = re.compile(
    r"""
      (?P<string>"[^"\n]*"|'[^'\n]*')
    | (?P<ip>\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?:/\d{1,2})?\b)
    | (?P<mac>\b[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\b)
    | (?P<num>\b\d+(?:\.\d+)?(?:/\d+)?\b)
    | (?P<word>[A-Za-z_][\w.\-]*)
    | (?P<other>.)
    """,
    re.VERBOSE,
)

_PROMPT_RE = re.compile(r"^(\s*[<\[]\S{0,48}[>\]]\s*)")


class LineLexer(QsciLexerCustom):
    """按行分词的自定义词法器基类：子类实现 line_runs()。"""

    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        self._lang_name = name
        self._apply_theme(_current_palette())

    # ---- QsciLexerCustom 接口 ----
    def language(self) -> str:
        return self._lang_name

    def description(self, style: int) -> str:
        return STYLE_NAMES.get(style, "")

    def line_runs(self, text: str) -> list[tuple[int, int, int]]:
        return [(0, len(text), S_TEXT)] if text else []

    def styleText(self, start: int, end: int) -> None:
        editor = self.editor()
        if editor is None:
            return
        doc_len = editor.length()
        start = max(0, min(start, doc_len))
        end = max(0, min(end, doc_len))
        if start >= end:
            return
        first_line = editor.lineIndexFromPosition(start)[0]
        last_line = editor.lineIndexFromPosition(end)[0]
        for line in range(first_line, last_line + 1):
            line_start = editor.positionFromLineIndex(line, 0)
            text = editor.text(line)
            if text == "" and line_start >= doc_len:
                continue
            runs = self.line_runs(text)
            self._emit(line_start, text, runs)

    # ---- 内部 ----
    def _emit(self, line_start: int, text: str, runs: list[tuple[int, int, int]]) -> None:
        if not runs:
            return
        self.startStyling(line_start, 0x1F)
        if len(text) == len(text.encode("utf-8")):
            for pos, length, style in runs:
                if length > 0:
                    self.setStyling(length, style)
        else:
            cursor = 0
            for pos, length, style in runs:
                if pos > cursor:
                    self.setStyling(len(text[cursor:pos].encode("utf-8")), S_TEXT)
                if length > 0:
                    self.setStyling(len(text[pos:pos + length].encode("utf-8")), style)
                cursor = pos + length
            if cursor < len(text):
                self.setStyling(len(text[cursor:].encode("utf-8")), S_TEXT)

    def _apply_theme(self, palette: dict) -> None:
        lex = palette["lex"]
        colors = {
            S_TEXT: lex["default"],
            S_COMMENT: lex["comment"],
            S_SECTION: lex["keyword"],
            S_COMMAND: lex["func"],
            S_VALUE: lex["identifier"],
            S_STRING: lex["string"],
            S_IP: lex["ip"],
            S_NUMBER: lex["number"],
            S_PROMPT: lex["prompt"],
            S_ALERT: lex["error"],
        }
        font = mono_font()
        for style, color in colors.items():
            self.setColor(QColor(color), style)
            self.setPaper(QColor(palette["bg"]), style)
            self.setEolFill(True, style)
            f = QFont(font)
            if style == S_COMMENT:
                f.setItalic(True)
            if style == S_SECTION:
                f.setBold(True)
            self.setFont(f, style)
        self.setDefaultColor(QColor(lex["default"]))
        self.setDefaultPaper(QColor(palette["bg"]))
        self.setDefaultFont(font)


class NetworkLexer(LineLexer):
    """Cisco / 华为 / H3C 配置高亮。"""

    def __init__(self, vendor: str, parent=None):
        profile = NETWORK_PROFILES[vendor]
        self.vendor = vendor
        self.sections = {w.lower() for w in profile["sections"]}
        self.commands = {w.lower() for w in profile["commands"]}
        self.comment_char = profile["comment"]
        super().__init__("netpad-" + vendor, parent)

    def line_runs(self, text: str):
        if not text:
            return []
        stripped = text.lstrip()
        if not stripped:
            return [(0, len(text), S_TEXT)]
        if stripped.startswith("!") or stripped.startswith("#"):
            return [(0, len(text), S_COMMENT)]

        runs: list[tuple[int, int, int]] = []
        cursor = 0
        m = _PROMPT_RE.match(text)
        if m:
            runs.append((0, len(m.group(1)), S_PROMPT))
            cursor = len(m.group(1))

        for tok in _TOKEN_RE.finditer(text, cursor):
            kind = tok.lastgroup
            start, stop = tok.span()
            if start > cursor:
                runs.append((cursor, start - cursor, S_TEXT))
            length = stop - start
            if kind == "string":
                style = S_STRING
            elif kind in ("ip", "mac"):
                style = S_IP
            elif kind == "num":
                style = S_NUMBER
            elif kind == "word":
                low = tok.group().lower()
                if low in self.sections:
                    style = S_SECTION
                elif low in self.commands:
                    style = S_COMMAND
                elif low in ("error", "warning", "fail", "failed", "denied", "invalid"):
                    style = S_ALERT
                else:
                    style = S_VALUE
            else:
                style = S_TEXT
            runs.append((start, length, style))
            cursor = stop
        if cursor < len(text):
            runs.append((cursor, len(text) - cursor, S_TEXT))
        return _merge(runs)


class ConfigLexer(LineLexer):
    """INI / 通用配置文件：分节、键、值、注释。"""

    _SECTION_RE = re.compile(r"^\s*(\[[^\]]*\]|\S.*?\{|\})")
    _KV_RE = re.compile(r"^(\s*)([^\s=:#][^=:#]*?)\s*(=|:)\s*(.*)$")

    def __init__(self, parent=None):
        super().__init__("netpad-config", parent)

    def line_runs(self, text: str):
        if not text:
            return []
        if text.lstrip().startswith(("#", ";", "//")):
            return [(0, len(text), S_COMMENT)]
        m = self._SECTION_RE.match(text)
        if m:
            return [(m.start(1), len(m.group(1)), S_SECTION), (len(text), 0, S_TEXT)]
        m = self._KV_RE.match(text)
        if m:
            runs = []
            if m.group(2):
                runs.append((m.start(2), len(m.group(2)), S_COMMAND))
            if m.group(3):
                runs.append((m.start(3), len(m.group(3)), S_TEXT))
            if m.group(4):
                runs.append((m.start(4), len(m.group(4)), S_VALUE))
            return _merge(runs)
        return [(0, len(text), S_TEXT)]


class LogLexer(LineLexer):
    """日志文件：级别、时间戳、IP。"""

    _ALERT_RE = re.compile(r"\b(ERROR|ERR|FATAL|CRIT|CRITICAL|ALERT|FAIL|FAILED|DENIED|TIMEOUT)\b", re.I)
    _INFO_RE = re.compile(r"\b(INFO|NOTICE|DEBUG|WARN|WARNING|TRACE)\b", re.I)
    _TIME_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}|\b\d{2}:\d{2}:\d{2}\b")

    def __init__(self, parent=None):
        super().__init__("netpad-log", parent)

    def line_runs(self, text: str):
        if not text:
            return []
        runs = []
        for m in self._TIME_RE.finditer(text):
            runs.append((m.start(), len(m.group()), S_NUMBER))
        for m in self._ALERT_RE.finditer(text):
            runs.append((m.start(), len(m.group()), S_ALERT))
        for m in self._INFO_RE.finditer(text):
            runs.append((m.start(), len(m.group()), S_COMMAND))
        for tok in _TOKEN_RE.finditer(text):
            if tok.lastgroup in ("ip", "mac"):
                runs.append((tok.start(), len(tok.group()), S_IP))
            elif tok.lastgroup == "string":
                runs.append((tok.start(), len(tok.group()), S_STRING))
        runs.sort()
        out, cursor = [], 0
        for start, length, style in runs:
            if start < cursor:
                continue
            if start > cursor:
                out.append((cursor, start - cursor, S_TEXT))
            out.append((start, length, style))
            cursor = start + length
        if cursor < len(text):
            out.append((cursor, len(text) - cursor, S_TEXT))
        return _merge(out)


def _merge(runs):
    """合并相邻同一样式，并去掉空片段。"""
    out = []
    for start, length, style in runs:
        if length <= 0:
            continue
        if out and out[-1][2] == style and out[-1][0] + out[-1][1] == start:
            out[-1] = (out[-1][0], out[-1][1] + length, style)
        else:
            out.append((start, length, style))
    return out


# --------------------------------------------------------------------------- #
# 内置词法器的配色映射
# --------------------------------------------------------------------------- #
_BUILTIN_STYLE_MAP = {
    "python": {
        "Comment": "comment", "CommentBlock": "comment", "Number": "number",
        "DoubleQuotedString": "string", "SingleQuotedString": "string",
        "TripleDoubleQuotedString": "string", "TripleSingleQuotedString": "string",
        "DoubleQuotedFString": "string", "SingleQuotedFString": "string",
        "TripleDoubleQuotedFString": "string", "TripleSingleQuotedFString": "string",
        "UnclosedString": "error", "Keyword": "keyword", "ClassName": "cls",
        "FunctionMethodName": "func", "Operator": "operator", "Identifier": "identifier",
        "Decorator": "decorator", "HighlightedIdentifier": "func",
        "IndentationWarning": "error",
    },
    "bash": {
        "Comment": "comment", "Number": "number", "DoubleQuotedString": "string",
        "SingleQuotedString": "string", "Keyword": "keyword", "Identifier": "identifier",
        "Operator": "operator", "ParameterExpansion": "ip", "Scalar": "value",
        "Backticks": "value", "Error": "error", "HereDocumentDelimiter": "decorator",
        "SingleQuotedHereDocument": "string",
    },
    "yaml": {
        "Comment": "comment", "Identifier": "func", "Keyword": "keyword",
        "Number": "number", "Operator": "operator", "DocumentDelimiter": "decorator",
        "TextBlockMarker": "decorator", "SyntaxErrorMarker": "error", "Reference": "ip",
    },
    "json": {
        "Number": "number", "String": "string", "UnclosedString": "error",
        "Property": "func", "EscapeSequence": "value", "CommentLine": "comment",
        "CommentBlock": "comment", "Operator": "operator", "Keyword": "keyword",
        "Error": "error",
    },
    "xml": {"Tag": "tag", "Attribute": "attr", "HTMLComment": "comment", "CDATA": "string",
            "Entity": "ip", "HTMLValue": "value", "XMLTagEnd": "default"},
    "sql": {"Comment": "comment", "CommentLine": "comment", "Number": "number",
            "Keyword": "keyword", "Identifier": "identifier", "Operator": "operator",
            "DoubleQuotedString": "string", "SingleQuotedString": "string"},
    "properties": {"Comment": "comment", "Section": "keyword", "Key": "func",
                   "DefaultValue": "string", "Assignment": "operator"},
    "batch": {"Comment": "comment", "Keyword": "keyword", "Label": "decorator",
              "ExternalCommand": "func", "Variable": "ip", "Operator": "operator"},
    "markdown": {"Special": "decorator", "StrongEmphasisAsterisks": "keyword",
                 "StrongEmphasisUnderscores": "keyword", "EmphasisAsterisks": "string",
                 "EmphasisUnderscores": "string", "Header1": "keyword", "Header2": "keyword",
                 "Header3": "keyword", "CodeBlock": "value", "CodeBackticks": "string",
                 "Link": "func", "HorizontalRule": "operator"},
    "cpp": {"Comment": "comment", "CommentLine": "comment", "CommentDoc": "comment",
            "Number": "number", "Keyword": "keyword", "Identifier": "identifier",
            "Operator": "operator", "DoubleQuotedString": "string",
            "SingleQuotedString": "string", "PreProcessor": "decorator",
            "GlobalClass": "cls", "UnclosedString": "error"},
    "diff": {"Comment": "comment", "LineAdded": "tag", "LineRemoved": "error",
             "Header": "keyword", "Position": "number"},
}

_BOLD_STYLES = {"keyword", "cls", "tag", "Header1"}
_ITALIC_STYLES = {"comment", "decorator"}


def _style_id(lexer: QsciLexer, attr: str) -> int | None:
    """取样式编号：个别常量在 PyQt 中被枚举类型占用，需要取 value。"""
    value = getattr(lexer, attr, None)
    if isinstance(value, int):
        return value
    enum_value = getattr(value, "value", None)
    if isinstance(enum_value, int):
        return enum_value
    return None


def style_builtin_lexer(lexer: QsciLexer, palette: dict, lang: str) -> None:
    """给内置词法器套用主题配色。"""
    lex = palette["lex"]
    base_font = mono_font()
    lexer.setDefaultFont(base_font)
    lexer.setDefaultColor(QColor(lex["default"]))
    lexer.setDefaultPaper(QColor(palette["bg"]))

    mapping = _BUILTIN_STYLE_MAP.get(lang, {})
    for attr, key in mapping.items():
        style = _style_id(lexer, attr)
        if style is None:
            continue
        color = QColor(lex.get(key, lex["default"]))
        font = QFont(base_font)
        if key in _BOLD_STYLES:
            font.setBold(True)
        if key in _ITALIC_STYLES:
            font.setItalic(True)
        lexer.setColor(color, style)
        lexer.setPaper(QColor(palette["bg"]), style)
        lexer.setFont(font, style)
        lexer.setEolFill(True, style)

    # 折叠/缩进提示等辅助样式
    for attr in ("SyntaxErrorMarker", "Error"):
        style = _style_id(lexer, attr)
        if style is not None:
            lexer.setColor(QColor(lex["error"]), style)


# --------------------------------------------------------------------------- #
# 语言注册表
# --------------------------------------------------------------------------- #
def _make_lexer_class(cls, **kwargs):
    return lambda: cls(**kwargs)


LANGUAGES = {
    "text": {"name": "纯文本", "make": lambda: None, "ext": [], "comment": "#"},
    "python": {"name": "Python", "make": lambda: QsciLexerPython(), "comment": "#",
               "ext": [".py", ".pyw", ".pyi", ".pyx"]},
    "yaml": {"name": "YAML", "make": lambda: QsciLexerYAML(), "comment": "#",
             "ext": [".yaml", ".yml"]},
    "shell": {"name": "Shell / Bash", "make": lambda: QsciLexerBash(), "comment": "#",
              "ext": [".sh", ".bash", ".zsh", ".ksh", ".profile", ".bashrc", ".zshrc"]},
    "cisco": {"name": "Cisco IOS", "make": _make_lexer_class(NetworkLexer, vendor="cisco"),
              "comment": "!", "ext": [".ios", ".cisco"]},
    "huawei": {"name": "华为 VRP", "make": _make_lexer_class(NetworkLexer, vendor="huawei"),
               "comment": "#", "ext": [".vrp", ".hw"]},
    "h3c": {"name": "H3C Comware", "make": _make_lexer_class(NetworkLexer, vendor="h3c"),
            "comment": "#", "ext": [".comware", ".h3c"]},
    "config": {"name": "INI / 配置文件", "make": lambda: ConfigLexer(), "comment": "#",
               "ext": [".ini", ".cnf", ".properties"]},
    "log": {"name": "日志", "make": lambda: LogLexer(), "comment": "#",
            "ext": [".log", ".syslog"]},
    "json": {"name": "JSON", "make": lambda: QsciLexerJSON(), "comment": "//",
             "ext": [".json", ".jsonc"]},
    "xml": {"name": "XML / HTML", "make": lambda: QsciLexerXML(), "comment": "<!--",
            "ext": [".xml", ".html", ".htm", ".xhtml"]},
    "sql": {"name": "SQL", "make": lambda: QsciLexerSQL(), "comment": "--",
            "ext": [".sql"]},
    "markdown": {"name": "Markdown", "make": lambda: QsciLexerMarkdown(), "comment": "<!--",
                 "ext": [".md", ".markdown"]},
    "batch": {"name": "Windows 批处理", "make": lambda: QsciLexerBatch(), "comment": "REM",
              "ext": [".bat", ".cmd"]},
    "cpp": {"name": "C / C++", "make": lambda: QsciLexerCPP(), "comment": "//",
            "ext": [".c", ".h", ".cpp", ".hpp", ".cc"]},
    "diff": {"name": "Diff / 补丁", "make": lambda: QsciLexerDiff(), "comment": "",
             "ext": [".diff", ".patch"]},
}

LANG_ORDER = ["text", "python", "yaml", "shell", "cisco", "huawei", "h3c", "config",
              "log", "json", "xml", "sql", "markdown", "batch", "cpp", "diff"]


def language_comment_token(lang: str) -> str:
    return LANGUAGES.get(lang, {}).get("comment", "#")


_NET_BRANDS = {
    "h3c": ("h3c", "comware"),
    "huawei": ("huawei", "quidway", "华为", "vrp"),
}

_CISCO_HINTS = (
    "switchport", "no shutdown", "ip route", "line vty", "router bgp", "router ospf",
    "hostname", "interface ", "snmp-server", "service password-encryption",
    "crypto", "access-list", "spanning-tree", "end",
)


def detect_language(path: str | None, text: str) -> str:
    """先按扩展名，再按内容特征识别语言。"""
    if path:
        lower = path.lower()
        for key, info in LANGUAGES.items():
            for ext in info["ext"]:
                if lower.endswith(ext):
                    return key
    head = text[:6000]
    low = head.lower()
    stripped = head.lstrip()
    if stripped.startswith("{") and '"' in head:
        return "json"
    if stripped.startswith("<!DOCTYPE") or stripped.startswith("<?xml"):
        return "xml"
    if stripped.startswith("#!") and ("bin/sh" in low or "bin/bash" in low or "/python" in low):
        return "shell"
    for key, needles in _NET_BRANDS.items():
        if any(n in low for n in needles):
            return key
    if "port link-mode" in low:
        return "h3c"
    cisco_score = sum(1 for hint in _CISCO_HINTS if hint in low)
    if cisco_score >= 3:
        return "cisco"
    if "sysname" in low:
        return "huawei"
    if cisco_score >= 2 and "interface " in low:
        return "cisco"
    if re.search(r"^\s*\[[^\]]+\]\s*$", head, re.M) and "=" in head:
        return "config"
    return "text"


_current_palette_holder: dict = {"palette": None}


def _current_palette() -> dict:
    if _current_palette_holder["palette"] is None:
        from .theme import LIGHT
        _current_palette_holder["palette"] = LIGHT
    return _current_palette_holder["palette"]


def set_current_palette(palette: dict) -> None:
    """新建自定义词法器时使用的当前主题。"""
    _current_palette_holder["palette"] = palette


def apply_palette(lexer: QsciLexer | None, palette: dict, lang: str) -> None:
    """对任意词法器套用主题（内置走映射，自定义走自身实现）。"""
    if lexer is None:
        return
    if isinstance(lexer, LineLexer):
        lexer._apply_theme(palette)
        return
    style_builtin_lexer(lexer, palette, lang)

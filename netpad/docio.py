"""文件读写：编码探测、换行符识别与保存。"""

from __future__ import annotations

import codecs

ENCODINGS = [
    ("UTF-8", "utf-8"),
    ("UTF-8 BOM", "utf-8-sig"),
    ("GB18030 / GBK", "gb18030"),
    ("Big5", "big5"),
    ("Latin-1", "latin-1"),
]


def decode_bytes(raw: bytes) -> tuple[str, str]:
    """返回 (文本, 编码名)。"""
    if raw.startswith(codecs.BOM_UTF8):
        return raw.decode("utf-8-sig", errors="replace"), "utf-8-sig"
    if raw.startswith(codecs.BOM_UTF16_LE) or raw.startswith(codecs.BOM_UTF16_BE):
        return raw.decode("utf-16", errors="replace"), "utf-16"
    for enc in ("utf-8", "gb18030", "big5"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace"), "latin-1"


def detect_eol(text: str) -> str:
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    cr = text.count("\r") - crlf
    if crlf >= lf and crlf >= cr and crlf > 0:
        return "crlf"
    if cr > lf and cr > 0:
        return "cr"
    return "lf"


def read_text_file(path: str) -> tuple[str, str, str]:
    """读取文本文件，返回 (规范化后的文本, 编码, 换行符)。"""
    with open(path, "rb") as fh:
        raw = fh.read()
    text, encoding = decode_bytes(raw)
    eol = detect_eol(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text, encoding, eol


def write_text_file(path: str, text: str, encoding: str = "utf-8", eol: str = "lf") -> None:
    if eol == "crlf":
        payload = text.replace("\r\n", "\n").replace("\n", "\r\n")
    elif eol == "cr":
        payload = text.replace("\r\n", "\n").replace("\n", "\r")
    else:
        payload = text.replace("\r\n", "\n")
    data = payload.encode(encoding, errors="replace")
    with open(path, "wb") as fh:
        fh.write(data)

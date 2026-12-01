"""JSON 格式化与压缩。"""

from __future__ import annotations

import json
import math


class JSONFormatError(ValueError):
    """JSON 结构不合法（重复键等情况）。"""


def _reject_constant(value: str):
    raise JSONFormatError(f"不支持的数值：{value}")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise JSONFormatError(f"数值超出范围：{value}")
    return number


def _unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise JSONFormatError(f"存在重复键：{key}")
        obj[key] = value
    return obj


def loads_json(text: str):
    """严格解析 JSON：拒绝注释、重复键、NaN/Infinity。"""
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    return json.loads(
        text,
        object_pairs_hook=_unique_pairs,
        parse_constant=_reject_constant,
        parse_float=_finite_float,
    )


def pretty_json(text: str, indent: int = 4) -> str:
    """格式化 JSON，保留中文原样，不转成 \\uXXXX。"""
    indent = max(2, min(8, int(indent)))
    obj = loads_json(text)
    return json.dumps(obj, ensure_ascii=False, indent=indent)


def minify_json(text: str) -> str:
    """压缩 JSON 为单行。"""
    obj = loads_json(text)
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

"""未保存内容的临时备份仓库（Notepad++ 式“退出不保存也能恢复”）。

改动过的缓冲区在退出/定时快照时写成独立文件，会话 JSON 只记录备份编号；
下次启动按编号读回，仍标记为“未保存”，保存动作照常写回原文件。
"""
import os
import uuid

from PyQt6.QtCore import QStandardPaths


def backup_dir() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    if not base:
        base = os.path.join(os.path.expanduser("~"), ".netpad")
    path = os.path.join(base, "backups")
    os.makedirs(path, exist_ok=True)
    return path


def write_backup(text: str) -> str:
    bid = uuid.uuid4().hex
    with open(os.path.join(backup_dir(), f"{bid}.txt"), "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    return bid


def read_backup(bid: str) -> str | None:
    if not bid:
        return None
    path = os.path.join(backup_dir(), f"{bid}.txt")
    try:
        with open(path, "r", encoding="utf-8", newline="") as fh:
            return fh.read()
    except OSError:
        return None


def remove_backup(bid: str) -> None:
    if not bid:
        return
    try:
        os.remove(os.path.join(backup_dir(), f"{bid}.txt"))
    except OSError:
        pass


def prune(keep: set[str]) -> None:
    """删掉本次会话没有引用的旧备份。"""
    folder = backup_dir()
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        if not name.endswith(".txt"):
            continue
        if name[:-4] not in keep:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass

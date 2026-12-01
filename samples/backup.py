"""批量备份网络设备配置（示例）。"""
import asyncio
from pathlib import Path

DEVICES = [
    {"host": "10.10.1.1", "vendor": "cisco"},
    {"host": "10.20.1.1", "vendor": "huawei"},
    {"host": "10.30.1.1", "vendor": "h3c"},
]

COMMANDS = {
    "cisco": "show running-config",
    "huawei": "display current-configuration",
    "h3c": "display current-configuration",
}


async def backup(host: str, vendor: str, out_dir: Path) -> None:
    cmd = COMMANDS[vendor]
    # 这里换成实际的 SSH 采集逻辑
    print(f"[{vendor}] {host} -> {cmd}")
    out_dir.joinpath(f"{host}.cfg").write_text(f"# {host}\n# {cmd}\n", encoding="utf-8")


async def main() -> None:
    out_dir = Path("backup")
    out_dir.mkdir(exist_ok=True)
    await asyncio.gather(*(backup(d["host"], d["vendor"], out_dir) for d in DEVICES))


if __name__ == "__main__":
    asyncio.run(main())

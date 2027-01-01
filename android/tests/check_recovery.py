"""Verify local emulator UI captures for a pending SOS and three network states."""
import argparse
from pathlib import Path
from xml.etree import ElementTree


def check(folder: Path) -> None:
    def screen(name):
        root = ElementTree.parse(folder / (name + ".xml"))
        return "\n".join(
            item.get("text", "")
            for item in root.iter("node")
            if item.get("package") == "cn.baijiaan.dialer.lab.isolated"
        )

    def expect(name, required, absent):
        text = screen(name)
        if not all(key in text for key in required) or any(key in text for key in absent):
            raise ValueError(f"{name}: unexpected household or connection status")

    stale = ("连接待恢复", "连接中断", "检查数据线")
    expect("partial", ("实时连接", "请尽快联系家人", "跟进详情暂时无法刷新"), stale + ("求助跟进",))
    expect("normal", ("请尽快联系家人", "求助跟进"), stale + ("跟进详情暂时无法刷新",))
    expect("lost", ("连接待恢复", "检查数据线"), ("实时连接", "求助跟进"))
    expect("recovered", ("请尽快联系家人", "求助跟进"), stale)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    check(parser.parse_args().folder)
    print("PASS: stream-only SOS, restored details, disconnected and recovered")

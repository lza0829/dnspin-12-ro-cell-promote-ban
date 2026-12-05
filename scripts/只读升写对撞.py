#!/usr/bin/env python3
"""只读升写对撞：双线程同时对同一枚钉格发起升写，必须全部失败闭。

场景（对应 test_只读升写红.py）：
- 格-ro-001 由活跃钉 钉-ro-0001（声明世代 1）声明只读；
- 两条线程在屏障后同时调用升写入口；
- 期望：两次都抛「只读禁升」，格态保持 活，钉保持 钉，
  升写审计落两条拒账且钉号链都指向 钉-ro-0001 —— 无一条穿透成绿。

只依赖标准库 + 后端 app 包（app 侧仅用 sqlite，不依赖 fastapi）。
用法：python3 scripts/只读升写对撞.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
from pathlib import Path

根目录 = Path(__file__).resolve().parent.parent
后端目录 = 根目录 / "backend"
if str(后端目录) not in sys.path:
    sys.path.insert(0, str(后端目录))

# 数据落到本次运行的临时目录，绝不碰仓库 backend/data
os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="dnspin-collide-"))

from app.db import 连接  # noqa: E402
from app.modules import 析钉栈  # noqa: E402
from app.modules.只读格禁升 import (  # noqa: E402
    初始化 as 只读初始化,
    布设只读袋,
    升写,
    升写拒行,
    错码_只读禁升,
)

格号 = "格-ro-001"
钉号 = "钉-ro-0001"


def _播种() -> None:
    c = 连接()
    try:
        析钉栈.初始化(c)
        只读初始化(c)
        布设只读袋(c)
    finally:
        c.close()


def main() -> int:
    _播种()

    结果: list[tuple[str, str]] = []
    锁 = threading.Lock()
    屏障 = threading.Barrier(2)

    def  worker(线次: int) -> None:
        屏障.wait()  # 双线程同时冲进升写入口
        c = 连接()
        try:
            try:
                r = 升写(c, 格号, 程号=f"对撞-线{线次}")
                with 锁:
                    结果.append(("准", str(r)))
            except ValueError as e:
                with 锁:
                    结果.append(("拒", str(e)))
        finally:
            c.close()

    线程 = [threading.Thread(target=worker, args=(i,), name=f"升写线{i}")
            for i in (1, 2)]
    for t in 线程:
        t.start()
    for t in 线程:
        t.join(timeout=30)
    if any(t.is_alive() for t in 线程):
        print("❌ 对撞线程超时未结束")
        return 1

    # 收敛后核对现场
    c = 连接()
    try:
        格态 = c.execute(
            "SELECT 态 FROM 正缓存格 WHERE 格号=?", (格号,)
        ).fetchone()[0]
        钉行 = c.execute(
            "SELECT 钉号,钉态,声明世代 FROM 只读声明册 WHERE 格号=?",
            (格号,),
        ).fetchone()
        拒账 = 升写拒行(c, 格号)
    finally:
        c.close()

    print("== 只读升写对撞（双线程） ==")
    for i, (裁决, 信息) in enumerate(结果, 1):
        print(f"  线程{i}: 裁决={裁决} 码/结果={信息}")
    print(f"  格态={格态}")
    print(f"  钉行={dict(钉行) if 钉行 else None}")
    print(f"  拒账条数={len(拒账)}")
    for a in 拒账:
        print(f"    - 审号={a['审号']} 钉号={a['钉号']} 世代={a['声明世代']} "
              f"错码={a['错码']} 链={a['链']} 程号={a['程号']}")

    双拒 = len(结果) == 2 and all(
        裁决 == "拒" and 码 == 错码_只读禁升 for 裁决, 码 in 结果
    )
    现场干净 = (
        格态 == "活"
        and 钉行 is not None
        and 钉行["钉号"] == 钉号
        and 钉行["钉态"] == "钉"
        and 钉行["声明世代"] == 1
        and len(拒账) == 2
        and all(a["钉号"] == 钉号 and a["错码"] == 错码_只读禁升
                and a["链"] == [钉号] for a in 拒账)
    )
    if 双拒 and 现场干净:
        print("✅ 对撞失败闭成立：双线程升写全部被钉链拒绝，无穿透、无假升")
        return 0
    print("❌ 对撞穿透或现场被污染：必须双拒且钉链/格态/审计全部保持")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

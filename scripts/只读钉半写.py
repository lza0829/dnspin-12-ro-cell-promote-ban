#!/usr/bin/env python3
"""只读钉半写：构造砍半残钉 + 假已升格态，验证拉起核验「回空 + 禁假已升」。

流程：
1. 播种只读袋后，把主格 钉-ro-0001 撤成断写现场，写入 钉态='半' 残钉
   钉-ro-半-0001，并把格态翻成 '可写'（无准账 = 假已升）；
2. 收口前直接升写 → 必须 fail-closed（半写钉待收口）；
3. 拉起核验 → 残钉砍半删除（回空）、假可写回滚为 活、留钉恢复账；
4. 重新声明只读（世代回翻、接链）→ 升写重新红；再解钉 → 升写绿。

用法：python3 scripts/只读钉半写.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

根目录 = Path(__file__).resolve().parent.parent
后端目录 = 根目录 / "backend"
if str(后端目录) not in sys.path:
    sys.path.insert(0, str(后端目录))

os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="dnspin-torn-"))

from app.db import 连接  # noqa: E402
from app.modules import 析钉栈  # noqa: E402
from app.modules.只读格禁升 import (  # noqa: E402
    初始化 as 只读初始化,
    布设只读袋,
    造半写钉,
    拉起核验,
    升写,
    解钉,
    钉声明,
    查活跃钉,
    错码_半写钉待收口,
    错码_只读禁升,
)

格号 = "格-ro-001"
半钉号 = "钉-ro-半-0001"
原钉号 = "钉-ro-0001"


def main() -> int:
    c = 连接()
    try:
        析钉栈.初始化(c)
        只读初始化(c)
        布设只读袋(c)

        # ---- 1) 制造砍半现场：撤掉原世代钉，留半写残钉 + 假已升 ----
        c.execute("DELETE FROM 只读声明册 WHERE 钉号=?", (原钉号,))
        c.execute("UPDATE 正缓存格 SET 态='活' WHERE 格号=?", (格号,))
        c.commit()
        造半写钉(c, 格号, 钉号=半钉号, 假升=True)

        半行 = c.execute(
            "SELECT 钉号,钉态,格号 FROM 只读声明册 WHERE 钉态='半'"
        ).fetchall()
        格态初 = c.execute(
            "SELECT 态 FROM 正缓存格 WHERE 格号=?", (格号,)
        ).fetchone()[0]
        print("== 只读钉半写现场 ==")
        print(f"  残钉: {[dict(r) for r in 半行]}")
        print(f"  格态(假已升): {格态初}")
        assert len(半行) == 1 and 格态初 == "可写"

        # ---- 2) 收口前升写：fail-closed ----
        try:
            升写(c, 格号, 程号="半写前")
            print("❌ 半写残钉在场时升写竟成功")
            return 1
        except ValueError as e:
            print(f"  收口前升写被拒: {e}")
            assert str(e) == 错码_半写钉待收口

        # ---- 3) 拉起核验 ----
        r = 拉起核验(c)
        print(f"  拉起核验: {r}")
        残钉余 = c.execute(
            "SELECT COUNT(*) FROM 只读声明册 WHERE 钉态='半'"
        ).fetchone()[0]
        该格钉数 = c.execute(
            "SELECT COUNT(*) FROM 只读声明册 WHERE 格号=?", (格号,)
        ).fetchone()[0]
        格态收 = c.execute(
            "SELECT 态 FROM 正缓存格 WHERE 格号=?", (格号,)
        ).fetchone()[0]
        恢复账 = c.execute(
            "SELECT 处置,回滚假升 FROM 钉恢复账 WHERE 钉号=?", (半钉号,)
        ).fetchone()
        print(f"  收口后 半钉余={残钉余} 该格钉册行={该格钉数} 格态={格态收}")
        print(f"  恢复账: {dict(恢复账) if 恢复账 else None}")

        if not (r["半钉"] == 1 and r["回滚假升"] == 1
                and 残钉余 == 0 and 该格钉数 == 0 and 格态收 == "活"
                and 恢复账 is not None and 恢复账["处置"] == "砍半回空"
                and 恢复账["回滚假升"] == 1):
            print("❌ 砍半回空/禁假已升未成立")
            return 1

        # ---- 4) 水位回翻：重新声明 → 红；解钉 → 绿 ----
        新钉 = 钉声明(c, 格号, 声明由="半写脚本回翻")
        print(f"  重新声明: {新钉}")
        assert 新钉["声明世代"] == 1  # 残钉已回空，该格链从新世代起
        assert 查活跃钉(c, 格号)["钉号"] == 新钉["钉号"]
        try:
            升写(c, 格号, 程号="回翻后红")
            print("❌ 重新声明后升写未被禁")
            return 1
        except ValueError as e:
            print(f"  回翻后升写被拒: {e}")
            assert str(e) == 错码_只读禁升

        解钉(c, 钉号=新钉["钉号"])
        绿 = 升写(c, 格号, 程号="解钉后绿")
        print(f"  解钉后升写: 裁决={绿['裁决']} 格态后={绿['格态后']}")
        assert 绿["裁决"] == "准" and 绿["格态后"] == "可写"

        print("✅ 只读钉半写收口闭环成立：砍半回空 → 禁假已升 → 回翻再红 → 解钉可绿")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    raise SystemExit(main())

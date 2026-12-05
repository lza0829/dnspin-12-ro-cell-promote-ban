"""test_解钉后可升绿：揭钉（解钉）切开钉轴后，升写入口转绿。

联调切片：升写红 → 解钉 → 再升写绿，且红账/准账都留钉号链痕迹。
"""
from __future__ import annotations

import pytest

from app.modules import 只读格禁升 as ro


def test_红_解钉_绿切开验(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c

    # 1) 钉在 → 红
    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.格号)

    # 2) 揭钉：按钉号解
    解 = ro.解钉(c, 钉号=sc.钉号)
    assert 解["ok"] is True
    assert 解["钉号"] == sc.钉号
    assert 解["格号"] == sc.格号
    assert 解["声明世代"] == sc.世代
    assert 解["水位"] == "可写"

    # 唯一轴翻空：活跃钉查不到，旧钉保留为「揭」且链可溯
    assert ro.查活跃钉(c, sc.格号) is None
    旧钉 = c.execute(
        "SELECT 钉态,揭因,揭时 FROM 只读声明册 WHERE 钉号=?", (sc.钉号,)
    ).fetchone()
    assert 旧钉["钉态"] == "揭" and 旧钉["揭时"] is not None
    assert [x["钉号"] for x in ro.钉号链(c, sc.钉号)] == [sc.钉号]

    # 3) 再升写 → 绿：格态推进可写，准账不挂钉
    绿 = ro.升写(c, sc.格号, 程号="单测-揭钉后绿")
    assert 绿["ok"] is True
    assert 绿["裁决"] == "准"
    assert 绿["格态前"] == "活"
    assert 绿["格态后"] == "可写"
    assert 绿["钉号"] is None
    assert 绿["声明世代"] is None

    态 = c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (sc.格号,)
    ).fetchone()[0]
    assert 态 == "可写"

    # 审计链：一条拒（带钉号链）+ 一条准（无钉）
    拒 = ro.升写拒行(c, sc.格号)
    assert len(拒) == 1 and 拒[0]["钉号"] == sc.钉号 and 拒[0]["链"] == [sc.钉号]
    准 = c.execute(
        "SELECT * FROM 升写审计 WHERE 格号=? AND 裁决='准'", (sc.格号,)
    ).fetchall()
    assert len(准) == 1 and 准[0]["钉号"] is None and 准[0]["格态后"] == "可写"


def test_按格号解钉同样切开(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c
    r = ro.解钉(c, 格号=sc.格号)
    assert r["钉号"] == sc.钉号
    assert ro.查活跃钉(c, sc.格号) is None
    assert ro.升写(c, sc.格号)["裁决"] == "准"


def test_接口_红_解钉_绿链路(api_client):
    # 红
    r1 = api_client.post("/api/只读升写", json={"格号": "格-ro-001"})
    assert r1.status_code == 400 and r1.json()["错码"] == "只读禁升"

    # 解钉（按格号，服务端自己解析活跃钉）
    r2 = api_client.post("/api/只读解钉", json={"格号": "格-ro-001"})
    assert r2.status_code == 200, r2.text
    assert r2.json()["钉号"] == "钉-ro-0001"

    # 绿
    r3 = api_client.post("/api/只读升写", json={"格号": "格-ro-001"})
    assert r3.status_code == 200, r3.text
    j = r3.json()
    assert j["ok"] is True and j["裁决"] == "准" and j["格态后"] == "可写"

    # 核对位同步翻成无钉
    k = api_client.get("/api/只读核对").json()
    行 = next(x for x in k["格核对"] if x["格号"] == "格-ro-001")
    assert 行["只读钉有无"] is False
    assert 行["钉号"] is None
    assert 行["格态"] == "可写"

"""test_可写对照格（另袋正例，单独文件）。

可写对照袋 ``格-rw-*`` 与只读袋 ``格-ro-*`` 分键：
对照格无钉，升写必须绿；同库只读格必须仍红，证明红/绿来自钉轴而非全局开关。
"""
from __future__ import annotations

from app.modules import 只读格禁升 as ro


def test_可写对照格无钉直升绿(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c

    assert ro.查活跃钉(c, sc.对照格号) is None
    k = ro.格核对位(c, sc.对照格号)
    assert k["只读钉有无"] is False
    assert k["钉号"] is None
    assert k["声明世代"] is None
    assert k["格态"] == "活"

    r = ro.升写(c, sc.对照格号, 程号="对照正例")
    assert r["ok"] is True
    assert r["裁决"] == "准"
    assert r["格态前"] == "活"
    assert r["格态后"] == "可写"
    assert r["钉号"] is None

    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (sc.对照格号,)
    ).fetchone()[0] == "可写"
    # 对照格从无拒行
    assert ro.升写拒行(c, sc.对照格号) == []
    准 = c.execute(
        "SELECT 程号,钉号 FROM 升写审计 WHERE 格号=? AND 裁决='准'",
        (sc.对照格号,),
    ).fetchone()
    assert 准["程号"] == "对照正例" and 准["钉号"] is None


def test_同库只读格仍红_红绿分键(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c
    # 先把对照格升绿
    assert ro.升写(c, sc.对照格号)["裁决"] == "准"
    # 只读甲、乙两枚钉格依旧全红
    for 格号, 钉号 in ((sc.格号, sc.钉号), (sc.邻格号, sc.邻钉号)):
        try:
            ro.升写(c, 格号)
            raise AssertionError(f"{格号} 应被禁升")
        except ValueError as e:
            assert str(e) == "只读禁升"
        账 = ro.升写拒行(c, 格号)[0]
        assert 账["钉号"] == 钉号


def test_接口_可写对照格绿(api_client):
    r = api_client.post("/api/只读升写", json={"格号": "格-rw-001"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["ok"] is True and j["裁决"] == "准" and j["格态后"] == "可写"

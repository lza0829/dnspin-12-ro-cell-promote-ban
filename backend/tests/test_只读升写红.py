"""test_只读升写红：声明只读的钉格发起升写必须红（错码 只读禁升）。

钉含 格号 / 钉号 / 声明世代；升写入口与钉校验同成败；
无钉升写若返回绿即实现错误（本文件用「有钉必拒」把它钉死）。
"""
from __future__ import annotations

import pytest

from app.modules import 只读格禁升 as ro
from app.modules.只读格禁升 import 错码_只读禁升


def test_有钉只读格升写红且格态不动(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c

    with pytest.raises(ValueError) as  exc:
        ro.升写(c, sc.格号)
    assert str(exc.value) == 错码_只读禁升

    # 格态没有被按钮翻成可写
    态 = c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (sc.格号,)
    ).fetchone()[0]
    assert 态 == "活"

    # 钉仍是活跃声明，世代不变
    pin = ro.查活跃钉(c, sc.格号)
    assert pin is not None
    assert pin["钉号"] == sc.钉号
    assert pin["格号"] == sc.格号
    assert pin["声明世代"] == sc.世代
    assert pin["钉态"] == "钉"


def test_红账留钉号链且按格号可查(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c
    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.格号, 程号="单测-红")

    拒行 = ro.升写拒行(c, sc.格号)
    assert len(拒行) == 1
    账 = 拒行[0]
    assert 账["裁决"] == "拒"
    assert 账["错码"] == "只读禁升"
    assert 账["格号"] == sc.格号
    assert 账["钉号"] == sc.钉号          # 审计留钉号
    assert 账["声明世代"] == sc.世代      # 钉号链绑定声明世代
    assert 账["链"] == [sc.钉号]          # 钉号链快照
    assert 账["格态前"] == "活" and 账["格态后"] == "活"
    assert 账["程号"] == "单测-红"

    # 全量拒行里也能按同一格号过滤到
    assert [r["审号"] for r in ro.升写拒行(c) if r["格号"] == sc.格号] == [账["审号"]]


def test_手填钉号整拒(ro_promote_ok):
    """客户端在升写请求里手填钉号 → 整单拒绝，钉校验不采信手填值。"""
    sc = ro_promote_ok
    c = sc.c
    with pytest.raises(ValueError, match="手填钉号整拒"):
        ro.升写(c, sc.格号, 手填钉号="钉-ro-0001")

    # 即使手填的是邻格钉号也一样整拒
    with pytest.raises(ValueError, match="手填钉号整拒"):
        ro.升写(c, sc.格号, 手填钉号=sc.邻钉号)

    # 手填拒绝不产生「只读禁升」结论，钉册原样
    assert ro.查活跃钉(c, sc.格号)["钉号"] == sc.钉号


def test_空格号拒绝(ro_promote_ok):
    with pytest.raises(ValueError, match="格号必填"):
        ro.升写(ro_promote_ok.c, "   ")


def test_接口_只读升写返回400与错码(api_client):
    r = api_client.post("/api/只读升写", json={"格号": "格-ro-001"})
    assert r.status_code == 400
    体 = r.json()
    assert 体["错码"] == "只读禁升"
    assert 体["detail"] == "只读禁升"
    assert 体["ok"] is False


def test_接口_手填钉号整拒(api_client):
    r = api_client.post(
        "/api/只读升写", json={"格号": "格-ro-001", "钉号": "钉-ro-0001"}
    )
    assert r.status_code == 400
    assert r.json()["错码"] == "手填钉号整拒"


def test_接口_别名升写同成败(api_client):
    r = api_client.post("/api/升写", json={"格号": "格-ro-002"})
    assert r.status_code == 400
    assert r.json()["错码"] == "只读禁升"


def test_接口_拒行按格号查询过滤(api_client):
    api_client.post("/api/只读升写", json={"格号": "格-ro-001"})
    r = api_client.get("/api/只读拒行", params={"格号": "格-ro-001"})
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) == 1
    assert rows[0]["格号"] == "格-ro-001"
    assert rows[0]["钉号"] == "钉-ro-0001"
    assert rows[0]["链"] == ["钉-ro-0001"]
    # 邻格没有拒行
    r2 = api_client.get("/api/只读拒行", params={"格号": "格-ro-002"})
    assert r2.status_code == 200 and r2.json() == []
    # 视图把钉影挂到格上
    v = api_client.get("/api/只读格视图").json()
    甲 = next(x for x in v if x["格号"] == "格-ro-001")
    assert 甲["钉号"] == "钉-ro-0001" and 甲["只读钉有无"] is True

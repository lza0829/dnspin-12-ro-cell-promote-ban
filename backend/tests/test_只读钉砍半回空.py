"""test_只读钉砍半回空：半写钉（torn pin）拉起核验必须砍半回空、禁假已升。

夹具 ro_promote_torn 现场：
- 钉-ro-半-0001 以 钉态='半' 残留在只读声明册；
- 格-ro-001 被断写流程翻成 '可写'，但没有任何 '准' 升写审计（假已升）；
- 邻格钉 钉-ro-0002 与可写对照格保持完好。
"""
from __future__ import annotations

import pytest

from app.modules import 只读格禁升 as ro
from app.modules.只读格禁升 import 错码_半写钉待收口


def test_半写钉不是有效声明_收口前failclosed(ro_promote_torn):
    sc = ro_promote_torn
    c = sc.c

    半 = c.execute(
        "SELECT * FROM 只读声明册 WHERE 钉态='半'"
    ).fetchone()
    assert 半 is not None and 半["钉号"] == sc.半钉号
    # 活跃钉轴查不到残钉
    assert ro.查活跃钉(c, sc.格号) is None
    assert ro.格核对位(c, sc.格号)["半写钉"] == sc.半钉号

    # 格态已是假「可写」
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (sc.格号,)
    ).fetchone()[0] == "可写"

    # 未拉起收口前，升写 fail-closed（半写钉待收口），绝不放行
    with pytest.raises(ValueError, match=错码_半写钉待收口):
        ro.升写(c, sc.格号)
    账 = ro.升写拒行(c, sc.格号)[0]
    assert 账["错码"] == 错码_半写钉待收口
    assert 账["钉号"] == sc.半钉号


def test_拉起核验砍半回空并回滚假升(ro_promote_torn):
    sc = ro_promote_torn
    c = sc.c

    r = ro.拉起核验(c)
    assert r["ok"] is True
    assert r["半钉"] == 1
    assert r["回滚假升"] == 1
    assert len(r["恢复号"]) == 1

    # 回空：该格钉册一行不剩（残钉删除，不视为声明）
    assert c.execute(
        "SELECT COUNT(*) FROM 只读声明册 WHERE 格号=?", (sc.格号,)
    ).fetchone()[0] == 0
    assert ro.查活跃钉(c, sc.格号) is None

    # 禁假已升：格态从假可写回滚为活
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (sc.格号,)
    ).fetchone()[0] == "活"

    # 恢复账留痕
    复 = c.execute(
        "SELECT * FROM 钉恢复账 WHERE 钉号=?", (sc.半钉号,)
    ).fetchone()
    assert 复 is not None
    assert 复["处置"] == "砍半回空"
    assert 复["回滚假升"] == 1

    # 邻格活跃钉与对照格不受收口波及（作用域只认半钉）
    邻 = ro.查活跃钉(c, sc.邻格号)
    assert 邻 is not None and 邻["钉号"] == sc.邻钉号
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (sc.邻格号,)
    ).fetchone()[0] == "活"
    assert ro.查活跃钉(c, sc.对照格号) is None


def test_收口后水位回空_升写可绿(ro_promote_torn):
    sc = ro_promote_torn
    c = sc.c
    ro.拉起核验(c)
    绿 = ro.升写(c, sc.格号)
    assert 绿["裁决"] == "准" and 绿["格态后"] == "可写"
    # 这次是真准账，再次拉起不会把它当假升回滚
    再核 = ro.拉起核验(c)
    assert 再核["半钉"] == 0 and 再核["回滚假升"] == 0
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (sc.格号,)
    ).fetchone()[0] == "可写"


def test_合法准升的可写态不被恢复误回滚(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c
    # 对照格无钉，正规升绿（带准账）
    assert ro.升写(c, sc.对照格号)["裁决"] == "准"
    r = ro.拉起核验(c)
    assert r["半钉"] == 0 and r["回滚假升"] == 0
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (sc.对照格号,)
    ).fetchone()[0] == "可写"
    # 主红格的活跃钉也原样
    assert ro.查活跃钉(c, sc.格号)["钉号"] == sc.钉号


def test_接口_拉起核验(api_client):
    # seed 启动时已自动拉起过一次（无半钉）；接口应返回零处置
    r = api_client.post("/api/只读拉起核验")
    assert r.status_code == 200, r.text
    assert r.json()["半钉"] == 0

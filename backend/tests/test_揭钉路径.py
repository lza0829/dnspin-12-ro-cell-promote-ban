"""test_揭钉路径（单独文件）：揭钉/重声明/水位回翻的完整单元覆盖。

与 test_解钉后可升绿.py 的端到端切片分开：本文件只钉揭钉路径本身的
分支、链长与世代翻转。
"""
from __future__ import annotations

import pytest

from app.modules import 只读格禁升 as ro


def test_解钉需交格号或钉号(ro_promote_ok):
    with pytest.raises(ValueError, match="解钉需交格号或钉号"):
        ro.解钉(ro_promote_ok.c)


def test_解钉未知钉号整拒(ro_promote_ok):
    with pytest.raises(ValueError, match="钉不存在:钉-ro-9999"):
        ro.解钉(ro_promote_ok.c, 钉号="钉-ro-9999")


def test_解钉无活跃钉的格整拒(ro_promote_ok):
    sc = ro_promote_ok
    with pytest.raises(ValueError, match="无活跃钉:格-rw-001"):
        ro.解钉(sc.c, 格号=sc.对照格号)


def test_重复解钉拒绝(ro_promote_ok):
    sc = ro_promote_ok
    ro.解钉(sc.c, 钉号=sc.钉号)
    with pytest.raises(ValueError, match="钉非活跃态:揭"):
        ro.解钉(sc.c, 钉号=sc.钉号)


def test_揭钉后水位可回翻_重声明接链升世代(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c

    # 揭掉世代 1 的钉
    揭 = ro.解钉(c, 格号=sc.格号, 揭因="测试揭钉")
    assert 揭["声明世代"] == 1

    # 重新声明 → 世代 2，新钉前链接旧钉，钉号链是两环
    新 = ro.钉声明(c, sc.格号, 声明由="单测回翻")
    assert 新["ok"] is True
    assert 新["声明世代"] == 2
    assert 新["前钉号"] == sc.钉号
    assert 新["钉号链"] == [sc.钉号, 新["钉号"]]

    pin = ro.查活跃钉(c, sc.格号)
    assert pin["钉号"] == 新["钉号"]
    assert pin["声明世代"] == 2
    assert pin["前钉号"] == sc.钉号

    # 水位翻回只读：升写重新红，审计链快照为两环钉号链
    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.格号)
    账 = ro.升写拒行(c, sc.格号)[0]
    assert 账["钉号"] == 新["钉号"]
    assert 账["声明世代"] == 2
    assert 账["链"] == [sc.钉号, 新["钉号"]]

    # 再揭新钉 → 又可升绿（水位在 只读/可写 间可回翻）
    ro.解钉(c, 钉号=新["钉号"])
    assert ro.升写(c, sc.格号)["裁决"] == "准"


def test_已有活跃钉不可重复声明(ro_promote_ok):
    sc = ro_promote_ok
    with pytest.raises(ValueError, match="该格已有活跃钉"):
        ro.钉声明(sc.c, sc.格号)


def test_钉声明要求格存在(ro_promote_ok):
    with pytest.raises(ValueError, match="格不存在:格-ro-missing"):
        ro.钉声明(ro_promote_ok.c, "格-ro-missing")


def test_邻格揭钉不影响本格钉(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c
    ro.解钉(c, 格号=sc.邻格号)
    # 甲格钉仍在、仍红
    assert ro.查活跃钉(c, sc.格号)["钉号"] == sc.钉号
    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.格号)
    # 邻格已无钉，可升
    assert ro.升写(c, sc.邻格号)["裁决"] == "准"

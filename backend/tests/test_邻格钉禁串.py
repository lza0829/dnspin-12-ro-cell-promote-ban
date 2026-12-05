"""test_邻格钉禁串：邻格钉各认各号，升写校验按格号精确命中，绝不串格。

覆盖：
- 甲格被拒时审计钉号必须是甲钉；邻格被拒时是邻钉；
- 相似前缀键（格-ro-001 vs 格-ro-0010）不得 LIKE 串命中；
- 邻格的钉挡不住无钉对照格的升写；
- 旁路直接改格态顶替不了只读水位（核对位仍报钉、入口仍拒）。
"""
from __future__ import annotations

import time

import pytest

from app.modules import 只读格禁升 as ro


def test_邻格双钉各报各的钉号(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c

    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.格号)
    甲账 = ro.升写拒行(c, sc.格号)[0]
    assert 甲账["钉号"] == sc.钉号
    assert 甲账["声明世代"] == 1

    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.邻格号)
    乙账 = ro.升写拒行(c, sc.邻格号)[0]
    assert 乙账["钉号"] == sc.邻钉号
    assert 乙账["钉号"] != 甲账["钉号"]

    k甲 = ro.格核对位(c, sc.格号)
    k乙 = ro.格核对位(c, sc.邻格号)
    assert k甲["钉号"] == sc.钉号 and k甲["只读钉有无"] is True
    assert k乙["钉号"] == sc.邻钉号 and k乙["只读钉有无"] is True
    assert k甲["格号"] != k乙["格号"]


def test_相似前缀格号不串命中(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c
    # 造一个键前缀极易混淆的邻格 格-ro-0010 + 自己的钉
    ts = time.time()
    c.execute(
        "INSERT INTO 正缓存格(格号,名键,应答摘要,TTL秒,入时,态) "
        "VALUES('格-ro-0010','ro.lookalike','h',100,?, '活')",
        (ts,),
    )
    c.execute(
        "INSERT INTO 只读声明册"
        "(钉号,格号,声明世代,前钉号,钉态,声明由,钉时) "
        "VALUES('钉-ro-0010','格-ro-0010',1,NULL,'钉','test',?)",
        (ts,),
    )
    c.commit()

    # 查甲格只回甲钉
    assert ro.查活跃钉(c, "格-ro-001")["钉号"] == "钉-ro-0001"
    assert ro.查活跃钉(c, "格-ro-0010")["钉号"] == "钉-ro-0010"

    # 升写甲格，拒账链上绝不能出现 0010 的钉
    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, "格-ro-001")
    账 = ro.升写拒行(c, "格-ro-001")[0]
    assert 账["钉号"] == "钉-ro-0001"
    assert "钉-ro-0010" not in 账["链"]

    # 按格号过滤拒行：001 的拒行不含 0010
    拒001 = ro.升写拒行(c, "格-ro-001")
    assert all(r["格号"] == "格-ro-001" for r in 拒001)
    assert all(r["钉号"] != "钉-ro-0010" for r in 拒001)


def test_邻格钉挡不住无钉对照格(ro_promote_ok):
    sc = ro_promote_ok
    c = sc.c
    # 同库两枚活跃邻钉在位，对照袋格无钉 → 直升绿
    r = ro.升写(c, sc.对照格号)
    assert r["裁决"] == "准"
    assert r["格态后"] == "可写"
    assert ro.升写拒行(c, sc.对照格号) == []


def test_旁路直改格态顶替不了只读水位(ro_promote_ok):
    """模拟旁路（绕过升写入口的直接写）把钉格改成可写：

    只读水位的权威在声明册钉链，不在格态；核对位仍报有钉，升写入口仍红。
    """
    sc = ro_promote_ok
    c = sc.c
    c.execute("UPDATE 正缓存格 SET 态='可写' WHERE 格号=?", (sc.格号,))
    c.commit()

    k = ro.格核对位(c, sc.格号)
    assert k["格态"] == "可写"            # 旁路确实改了格态
    assert k["只读钉有无"] is True        # 但钉水位没被顶替
    assert k["钉号"] == sc.钉号
    assert k["声明世代"] == 1

    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.格号)
    assert ro.查活跃钉(c, sc.格号)["钉号"] == sc.钉号


def test_负缓存格不参与升写(ro_promote_ok):
    """负缓存格是另一条缓存链：即使存在负格行，升写入口也不认它。"""
    sc = ro_promote_ok
    c = sc.c
    c.execute(
        "INSERT INTO 负缓存格(格号,名键,拒因,TTL秒,入时,态) "
        "VALUES('负-ghost-1','ghost.gone','权威无答',60,?, '活')",
        (time.time(),),
    )
    c.commit()
    with pytest.raises(ValueError, match="格不存在:负-ghost-1"):
        ro.升写(c, "负-ghost-1")
    # 本袋全程不写负缓存格
    assert c.execute("SELECT COUNT(*) FROM 负缓存格").fetchone()[0] == 1

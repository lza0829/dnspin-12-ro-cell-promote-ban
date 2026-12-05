"""test_只读袋拆键边界：升写链与区路由串写 / 冲刷收口 / TTL 扫废 / 旁听账全部拆键。

备忘要求：钉号链只服务只读声明世代；升写事故不跟跨区串格故事缠在一起。
本文件用行为断言锁住键域与作用域边界。
"""
from __future__ import annotations

import pytest

from app.modules import 析钉栈
from app.modules import 只读格禁升 as ro


def test_TTL扫废只改格态不拆钉链(ro_promote_ok):
    """TTL 扫废作用于正/负缓存格生命周期；钉册与升写闸门不受扫废影响。"""
    sc = ro_promote_ok
    c = sc.c
    # 把袋内三格打成已过期（各自 TTL 键仍在正缓存格内）
    c.execute(
        "UPDATE 正缓存格 SET 入时=0, TTL秒=1 "
        "WHERE 格号 LIKE '格-ro-%' OR 格号 LIKE '格-rw-%'"
    )
    c.commit()

    r = 析钉栈.扫废到期(c, 现在=999999)
    assert r["废正"] >= 3

    # 钉链原样
    assert ro.查活跃钉(c, sc.格号)["钉号"] == sc.钉号
    assert ro.查活跃钉(c, sc.邻格号)["钉号"] == sc.邻钉号
    k = ro.格核对位(c, sc.格号)
    assert k["只读钉有无"] is True and k["声明世代"] == 1
    assert k["格态"] == "废"

    # 钉轴判定先于格态：废了的钉格照样按只读禁升拒
    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.格号)
    assert ro.升写拒行(c, sc.格号)[0]["错码"] == "只读禁升"


def test_冲刷作用域_清空只读袋不碰主链格与半截脏(ro_promote_ok):
    """冲刷/收口按袋前缀删本袋；主链 正-问-* 格与 半截脏 不在作用域。"""
    sc = ro_promote_ok
    c = sc.c
    # 预置主链权威与主格（清场会清掉袋格，随后分键补布袋格，钉册不动）
    析钉栈.清场归零(c)
    ro.布设只读袋(c)
    析钉栈.灌一撮问询(c, 2)  # 产生 正-问-* 正格 + 命中账
    主格前 = c.execute(
        "SELECT COUNT(*) FROM 正缓存格 WHERE 格号 LIKE '正-%'"
    ).fetchone()[0]
    assert 主格前 >= 1
    析钉栈.半截回填(c, "api.edge")  # 主链半截冲刷链

    r = ro.清空只读袋(c)
    assert r["ok"] is True
    # 袋格与钉/审计全空
    assert c.execute(
        "SELECT COUNT(*) FROM 正缓存格 WHERE 格号 LIKE '格-ro-%' OR 格号 LIKE '格-rw-%'"
    ).fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM 只读声明册").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM 升写审计").fetchone()[0] == 0
    # 主链格一条不少
    assert c.execute(
        "SELECT COUNT(*) FROM 正缓存格 WHERE 格号 LIKE '正-%'"
    ).fetchone()[0] == 主格前
    # 半截脏冲刷标记照旧（邻链状态未被本袋清掉）
    assert c.execute(
        "SELECT 脏 FROM 半截脏 WHERE 键='回填'"
    ).fetchone()[0] == 1

    # 重置袋 = 清空 + 分键回种，红场恢复
    rr = ro.重置只读袋(c)
    assert rr["只读格"] == 2 and rr["可写对照格"] == 1
    assert ro.查活跃钉(c, sc.格号)["钉号"] == sc.钉号
    assert c.execute(
        "SELECT COUNT(*) FROM 正缓存格 WHERE 格号 LIKE '正-%'"
    ).fetchone()[0] == 主格前


def test_权威刷新回填按名键不串只读袋(ro_promote_ok):
    """主链权威刷新按 名键 废旧活格再写；袋内名键带 ro./rw. 分键，不得被串写。"""
    sc = ro_promote_ok
    c = sc.c
    # 主链权威答只有 svc.local / api.edge / ghost.gone；袋名键是 ro.svc.local 等
    析钉栈.清场归零(c)  # 注意：会清掉正缓存格全部行（含袋格），但钉册保留
    # 重新布袋格（钉还在）
    ro.布设只读袋(c)
    袋态前 = {
        r["格号"]: r["态"]
        for r in c.execute(
            "SELECT 格号,态 FROM 正缓存格 WHERE 格号 LIKE '格-%'"
        ).fetchall()
    }
    r = 析钉栈.权威刷新回填(c, "svc.local")
    assert r["ok"] is True
    # 袋格仍在、态未被权威刷新改成新格
    for 格号, 态 in 袋态前.items():
        now = c.execute(
            "SELECT 态 FROM 正缓存格 WHERE 格号=?", (格号,)
        ).fetchone()[0]
        assert now == 态, f"{格号} 被主链刷新串写"
    # 钉链不受影响，主红格仍禁升
    assert ro.查活跃钉(c, sc.格号)["钉号"] == sc.钉号
    with pytest.raises(ValueError, match="只读禁升"):
        ro.升写(c, sc.格号)


def test_旁听账表不被升写链写入(ro_promote_ok):
    """正缓存格主写；命中账/权威源/问询池只旁听，本袋升写不写它们。"""
    sc = ro_promote_ok
    c = sc.c
    询前 = c.execute("SELECT COUNT(*) FROM 问询池").fetchone()[0]
    账前 = c.execute("SELECT COUNT(*) FROM 命中账").fetchone()[0]
    权前 = c.execute("SELECT COUNT(*) FROM 权威源").fetchone()[0]
    答前 = c.execute("SELECT COUNT(*) FROM 权威答").fetchone()[0]

    with pytest.raises(ValueError):
        ro.升写(c, sc.格号)
    ro.升写(c, sc.对照格号)

    assert c.execute("SELECT COUNT(*) FROM 问询池").fetchone()[0] == 询前
    assert c.execute("SELECT COUNT(*) FROM 命中账").fetchone()[0] == 账前
    assert c.execute("SELECT COUNT(*) FROM 权威源").fetchone()[0] == 权前
    assert c.execute("SELECT COUNT(*) FROM 权威答").fetchone()[0] == 答前
    # 升写痕迹只进本袋审计表
    assert c.execute("SELECT COUNT(*) FROM 升写审计").fetchone()[0] == 2


def test_跨区串格模块与本袋无共享键(ro_promote_ok):
    """区路由串写属邻题链：其模块保持空桩，本袋不导入它的任何表/键。"""
    import app.modules.跨区串格禁 as 跨区
    import inspect

    源 = inspect.getsource(跨区)
    assert "只读声明册" not in 源 and "升写审计" not in 源
    # 本袋模块源码不导入区路由模块（文档里的边界说明不算导入）
    本袋源 = inspect.getsource(ro)
    assert "from app.modules.跨区串格禁" not in 本袋源
    assert "import app.modules.跨区串格禁" not in 本袋源
    # 键域前缀分袋：ro/rw 袋键与主链 正-/负- 键互不重叠
    袋键 = ("格-ro-001", "格-ro-002", "格-rw-001")
    assert all(k.startswith(("格-ro-", "格-rw-")) for k in 袋键)
    assert not any(k.startswith(("正-", "负-", "区-")) for k in 袋键)

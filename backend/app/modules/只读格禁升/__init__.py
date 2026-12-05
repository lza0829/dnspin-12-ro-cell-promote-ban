"""只读格禁升：钉号链绑定只读声明世代。

唯一只读轴 —— 只读声明册（钉册）：
- 钉记录必含 格号 / 钉号 / 声明世代 / 前钉号（钉号链）。
- 钉态：``钉`` 活跃声明、``揭`` 已解钉（留链可溯）、``半`` 砍半残钉（不是有效声明）。
- 一个格号至多一条活跃钉（部分唯一索引），不存在「格行内钉」与「声明册」双轴并行。

升写入口与钉校验同成败：
- 客户端手填钉号一律整拒（钉号只由声明册按格号解析）。
- 存在 ``半`` 残钉 → fail-closed，错码 ``半写钉待收口``，先拉起核验。
- 存在活跃钉 → 拒，错码 ``只读禁升``，留升写审计（带钉号链快照），格态不动。
- 无活跃钉 → 准升，正缓存格格态推进 ``活 → 可写``，同事务留准账。

拆键边界（本袋不与邻链串写）：
- 格号键域仅 ``格-ro-*``（只读袋）与 ``格-rw-*``（可写对照袋），钉号键域仅 ``钉-*``。
- 主链（问询池/命中账/权威源/问询）只旁听，本模块不写它们；负缓存格不参与升写。
- 与 ``跨区串格禁`` 的区路由串写是另一条链，本模块不导入、不共表、不共用键。
"""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from typing import Any

from app.modules import 析钉栈

# ---- 错码（前端与脚本按此断言） -------------------------------------------------
错码_只读禁升 = "只读禁升"
错码_手填钉号 = "手填钉号整拒"
错码_半写钉待收口 = "半写钉待收口"

# ---- 键域前缀：前缀只钉 / 只读格与可写对照分键 -------------------------------
钉前缀 = "钉-"
格号前缀_RO = "格-ro-"   # 只读声明袋（有钉）
格号前缀_RW = "格-rw-"   # 可写对照袋（无钉，另袋正例）
袋格号前缀 = (格号前缀_RO, 格号前缀_RW)

# seed 分键：只读格与可写对照是两套键，绝不混插。
只读格种子: list[dict[str, str]] = [
    {"格号": "格-ro-001", "名键": "ro.svc.local", "摘要": "ro-seed-a1",
     "钉号": "钉-ro-0001", "说明": "只读甲·主红格"},
    {"格号": "格-ro-002", "名键": "ro.edge", "摘要": "ro-seed-a2",
     "钉号": "钉-ro-0002", "说明": "只读乙·邻格"},
]
可写对照种子: list[dict[str, str]] = [
    {"格号": "格-rw-001", "名键": "rw.svc.local", "摘要": "rw-seed-c1",
     "说明": "可写对照丙·无钉"},
]

DDL = """
CREATE TABLE IF NOT EXISTS 只读声明册 (
  钉号 TEXT PRIMARY KEY,
  格号 TEXT NOT NULL,
  声明世代 INTEGER NOT NULL,
  前钉号 TEXT,
  钉态 TEXT NOT NULL DEFAULT '钉',
  声明由 TEXT NOT NULL DEFAULT 'seed',
  钉时 REAL NOT NULL,
  揭时 REAL,
  揭因 TEXT,
  备注 TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_只读活跃钉
  ON 只读声明册(格号) WHERE 钉态 = '钉';
CREATE INDEX IF NOT EXISTS idx_只读册格号 ON 只读声明册(格号);

CREATE TABLE IF NOT EXISTS 升写审计 (
  审号 TEXT PRIMARY KEY,
  格号 TEXT NOT NULL,
  钉号 TEXT,
  声明世代 INTEGER,
  裁决 TEXT NOT NULL,
  错码 TEXT,
  格态前 TEXT,
  格态后 TEXT,
  链快照 TEXT NOT NULL DEFAULT '[]',
  程号 TEXT,
  时 REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_升写审格号 ON 升写审计(格号);
CREATE INDEX IF NOT EXISTS idx_升写审裁决 ON 升写审计(裁决);

CREATE TABLE IF NOT EXISTS 钉恢复账 (
  恢复号 TEXT PRIMARY KEY,
  钉号 TEXT NOT NULL,
  格号 TEXT NOT NULL,
  处置 TEXT NOT NULL,
  回滚假升 INTEGER NOT NULL DEFAULT 0,
  时 REAL NOT NULL,
  说明 TEXT
);
"""


# ---- 基础工具 -----------------------------------------------------------------
def _now() -> float:
    return time.time()


def _新审号() -> str:
    return f"审-{int(_now() * 1000)}-{uuid.uuid4().hex[:8]}"


def _新恢复号() -> str:
    return f"复-{int(_now() * 1000)}-{uuid.uuid4().hex[:8]}"


def _下一钉号(c) -> str:
    """生成 ``钉-*`` 钉号；序号取在册总数 +1，撞号则顺延（前缀只钉）。"""
    序号 = c.execute("SELECT COUNT(*) FROM 只读声明册").fetchone()[0] + 1
    while True:
        钉号 = f"{钉前缀}ro-{序号:04d}"
        if not c.execute("SELECT 1 FROM 只读声明册 WHERE 钉号=?", (钉号,)).fetchone():
            return 钉号
        序号 += 1


def 初始化(c) -> None:
    """建主链表（幂等）+ 本袋三表与索引。"""
    析钉栈.初始化(c)
    c.executescript(DDL)
    c.commit()


# ---- seed：只读格袋 / 可写对照袋分键布设 --------------------------------------
def 布设只读袋(c) -> dict[str, Any]:
    """幂等布设：只读格 + 世代 1 活跃钉；可写对照格无钉。"""
    ts = _now()
    for s in 只读格种子:
        c.execute(
            "INSERT OR IGNORE INTO 正缓存格(格号,名键,应答摘要,TTL秒,入时,态) "
            "VALUES(?,?,?,?,?,?)",
            (s["格号"], s["名键"], s["摘要"], 7200, ts - 100, "活"),
        )
        c.execute(
            "INSERT OR IGNORE INTO 只读声明册"
            "(钉号,格号,声明世代,前钉号,钉态,声明由,钉时,备注) "
            "VALUES(?,?,?,?, '钉','seed',?,?)",
            (s["钉号"], s["格号"], 1, None, ts - 90, s["说明"]),
        )
    for s in 可写对照种子:
        c.execute(
            "INSERT OR IGNORE INTO 正缓存格(格号,名键,应答摘要,TTL秒,入时,态) "
            "VALUES(?,?,?,?,?,?)",
            (s["格号"], s["名键"], s["摘要"], 7200, ts - 100, "活"),
        )
    c.commit()
    return {
        "ok": True,
        "只读格": len(只读格种子),
        "可写对照格": len(可写对照种子),
        "活跃钉": len(只读格种子),
    }


def 清空只读袋(c) -> dict[str, Any]:
    """按袋键域前缀清本袋全部数据（作用域拆键，不碰 ``正-*`` 主链格）。"""
    for 表 in ("升写审计", "钉恢复账", "只读声明册"):
        c.execute(
            f"DELETE FROM {表} WHERE 格号 LIKE ? OR 格号 LIKE ?",
            (格号前缀_RO + "%", 格号前缀_RW + "%"),
        )
    c.execute(
        "DELETE FROM 正缓存格 WHERE 格号 LIKE ? OR 格号 LIKE ?",
        (格号前缀_RO + "%", 格号前缀_RW + "%"),
    )
    c.commit()
    return {"ok": True, "清袋": True}


def 重置只读袋(c) -> dict[str, Any]:
    """清袋后按 seed 分键重布（联调一键回到红场）。"""
    清空只读袋(c)
    r = 布设只读袋(c)
    r["重置"] = True
    return r


# ---- 钉册查询：唯一轴 ---------------------------------------------------------
def 查活跃钉(c, 格号: str):
    """按格号精确取当前活跃钉（钉态='钉'）。绝不 LIKE、绝不跨格。"""
    return c.execute(
        "SELECT * FROM 只读声明册 WHERE 格号=? AND 钉态='钉' "
        "ORDER BY 声明世代 DESC LIMIT 1",
        (格号,),
    ).fetchone()


def 查半钉(c, 格号: str):
    return c.execute(
        "SELECT * FROM 只读声明册 WHERE 格号=? AND 钉态='半' LIMIT 1",
        (格号,),
    ).fetchone()


def 钉号链(c, 钉号: str) -> list[dict[str, Any]]:
    """沿前钉号回溯，返回 根 → 当前 的钉号链（每环绑定声明世代）。"""
    链: list[dict[str, Any]] = []
    见过: set[str] = set()
    cur: str | None = 钉号
    while cur and cur not in 见过:
        见过.add(cur)
        row = c.execute(
            "SELECT 钉号,格号,声明世代,前钉号,钉态 FROM 只读声明册 WHERE 钉号=?",
            (cur,),
        ).fetchone()
        if row is None:
            break
        链.append(dict(row))
        cur = row["前钉号"]
    链.reverse()
    return 链


def _链号(c, 钉号: str | None) -> list[str]:
    if not 钉号:
        return []
    return [x["钉号"] for x in 钉号链(c, 钉号)]


def 格核对位(c, 格号: str) -> dict[str, Any]:
    """核对位交付四要素：格号 / 只读钉有无 / 格态 / 声明世代（附钉号与链）。"""
    cell = c.execute("SELECT 格号,态 FROM 正缓存格 WHERE 格号=?", (格号,)).fetchone()
    pin = 查活跃钉(c, 格号)
    半 = 查半钉(c, 格号)
    return {
        "格号": 格号,
        "格在": bool(cell),
        "格态": cell["态"] if cell else "缺格",
        "只读钉有无": bool(pin),
        "钉号": pin["钉号"] if pin else None,
        "声明世代": pin["声明世代"] if pin else None,
        "半写钉": 半["钉号"] if 半 else None,
        "钉号链": _链号(c, pin["钉号"] if pin else None),
    }


def 格视图(c) -> list[dict[str, Any]]:
    """正缓存格页用：每格左挂当前活跃钉影，钉号列在前。"""
    rows = c.execute(
        """
        SELECT g.格号 AS 格号, g.名键 AS 名键, g.应答摘要 AS 应答摘要,
               g.TTL秒 AS TTL秒, g.入时 AS 入时, g.态 AS 格态,
               p.钉号 AS 钉号, p.声明世代 AS 声明世代, p.钉态 AS 钉态
        FROM 正缓存格 g
        LEFT JOIN 只读声明册 p
               ON p.格号 = g.格号 AND p.钉态 = '钉'
        ORDER BY g.入时 DESC, g.格号
        """
    ).fetchall()
    出 = []
    for r in rows:
        d = dict(r)
        d["只读钉有无"] = bool(d["钉号"])
        出.append(d)
    return 出


def 钉册视图(c) -> list[dict[str, Any]]:
    return [
        dict(r)
        for r in c.execute(
            "SELECT * FROM 只读声明册 ORDER BY 格号, 声明世代"
        ).fetchall()
    ]


def 全量核对(c) -> dict[str, Any]:
    格号集: list[str] = []
    for r in c.execute(
        "SELECT 格号 FROM 正缓存格 WHERE 格号 LIKE ? OR 格号 LIKE ? ORDER BY 格号",
        (格号前缀_RO + "%", 格号前缀_RW + "%"),
    ):
        格号集.append(r["格号"])
    for r in c.execute("SELECT DISTINCT 格号 FROM 只读声明册 ORDER BY 格号"):
        if r["格号"] not in 格号集:
            格号集.append(r["格号"])
    格核对 = [格核对位(c, g) for g in 格号集]
    return {
        "格核对": 格核对,
        "只读钉": sum(1 for x in 格核对 if x["只读钉有无"]),
        "半写钉": sum(1 for x in 格核对 if x["半写钉"]),
        "拒行": c.execute("SELECT COUNT(*) FROM 升写审计 WHERE 裁决='拒'").fetchone()[0],
        "准行": c.execute("SELECT COUNT(*) FROM 升写审计 WHERE 裁决='准'").fetchone()[0],
    }


def 只读概况(c) -> dict[str, Any]:
    清单 = [
        dict(r)
        for r in c.execute(
            "SELECT 钉号,格号,声明世代 FROM 只读声明册 "
            "WHERE 钉态='钉' ORDER BY 格号, 声明世代"
        ).fetchall()
    ]
    return {
        "活跃钉": len(清单),
        "半写钉": c.execute(
            "SELECT COUNT(*) FROM 只读声明册 WHERE 钉态='半'"
        ).fetchone()[0],
        "拒行": c.execute(
            "SELECT COUNT(*) FROM 升写审计 WHERE 裁决='拒'"
        ).fetchone()[0],
        "准行": c.execute(
            "SELECT COUNT(*) FROM 升写审计 WHERE 裁决='准'"
        ).fetchone()[0],
        "活跃清单": 清单,
    }


def 升写拒行(c, 格号: str | None = None) -> list[dict[str, Any]]:
    """只钉样张：升写拒行，可按格号过滤。"""
    if 格号:
        rows = c.execute(
            "SELECT * FROM 升写审计 WHERE 裁决='拒' AND 格号=? "
            "ORDER BY 时 DESC, 审号 DESC",
            (格号,),
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT * FROM 升写审计 WHERE 裁决='拒' ORDER BY 时 DESC, 审号 DESC"
        ).fetchall()
    出 = []
    for r in rows:
        d = dict(r)
        try:
            d["链"] = json.loads(d.pop("链快照") or "[]")
        except json.JSONDecodeError:
            d["链"] = []
            d.pop("链快照", None)
        出.append(d)
    return 出


# ---- 审计 ---------------------------------------------------------------------
def _记升写审计(
    c,
    格号: str,
    钉号: str | None,
    世代: int | None,
    裁决: str,
    错码: str | None,
    态前: str | None,
    态后: str | None,
    链号: list[str],
    程号: str | None,
) -> str:
    审号 = _新审号()
    c.execute(
        "INSERT INTO 升写审计"
        "(审号,格号,钉号,声明世代,裁决,错码,格态前,格态后,链快照,程号,时) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (
            审号, 格号, 钉号, 世代, 裁决, 错码, 态前, 态后,
            json.dumps(链号, ensure_ascii=False), 程号, _now(),
        ),
    )
    return 审号


# ---- 升写入口：与钉校验同成败 -------------------------------------------------
def 升写(
    c,
    格号: str,
    *,
    手填钉号: str | None = None,
    程号: str | None = None,
) -> dict[str, Any]:
    """把正缓存格升写为可写。声明只读且钉链有效 → 整拒（``只读禁升``）。

    钉号永远由服务端按格号从声明册解析；请求里手填钉号不参与校验，整单拒绝。
    """
    if not isinstance(格号, str) or not 格号.strip():
        raise ValueError("格号必填")
    格号 = 格号.strip()

    if 手填钉号 is not None and str(手填钉号).strip() != "":
        _记升写审计(
            c, 格号, None, None, "拒", 错码_手填钉号, None, None, [], 程号
        )
        c.commit()
        raise ValueError(错码_手填钉号)

    cell = c.execute(
        "SELECT 格号,态 FROM 正缓存格 WHERE 格号=?", (格号,)
    ).fetchone()
    if cell is None:
        # 负缓存格 / 不存在的格在本场景不参与升写
        raise ValueError(f"格不存在:{格号}")

    # 半写残钉：fail-closed，先拉起核验收口，绝不把残钉当有效声明、也绝不放行。
    半 = 查半钉(c, 格号)
    if 半 is not None:
        链号 = _链号(c, 半["钉号"])
        _记升写审计(
            c, 格号, 半["钉号"], 半["声明世代"], "拒",
            错码_半写钉待收口, cell["态"], cell["态"], 链号, 程号,
        )
        c.commit()
        raise ValueError(错码_半写钉待收口)

    # 唯一轴判定：活跃只读钉。
    pin = 查活跃钉(c, 格号)
    if pin is not None:
        链号 = _链号(c, pin["钉号"])
        _记升写审计(
            c, 格号, pin["钉号"], pin["声明世代"], "拒",
            错码_只读禁升, cell["态"], cell["态"], 链号, 程号,
        )
        c.commit()
        raise ValueError(错码_只读禁升)

    # 无钉：准升。废格不升（TTL 扫废作用域与钉轴拆键，但废格本身不可写）。
    if cell["态"] == "废":
        raise ValueError(f"格已废不可升写:{格号}")

    态前 = cell["态"]
    c.execute(
        "UPDATE 正缓存格 SET 态='可写' WHERE 格号=? AND 态!='废'",
        (格号,),
    )
    审号 = _记升写审计(
        c, 格号, None, None, "准", None, 态前, "可写", [], 程号
    )
    c.commit()
    return {
        "ok": True,
        "裁决": "准",
        "格号": 格号,
        "格态前": 态前,
        "格态后": "可写",
        "钉号": None,
        "声明世代": None,
        "审号": 审号,
    }


# ---- 解钉 / 重新声明（揭钉水位可回翻）-----------------------------------------
def 解钉(
    c,
    *,
    格号: str | None = None,
    钉号: str | None = None,
    揭因: str = "揭钉",
) -> dict[str, Any]:
    """揭钉：活跃钉转 ``揭``，水位回到可写；钉行与链保留可溯。"""
    if not 格号 and not 钉号:
        raise ValueError("解钉需交格号或钉号")
    if 钉号:
        pin = c.execute(
            "SELECT * FROM 只读声明册 WHERE 钉号=?", (钉号,)
        ).fetchone()
        if pin is None:
            raise ValueError(f"钉不存在:{钉号}")
        if pin["钉态"] != "钉":
            raise ValueError(f"钉非活跃态:{pin['钉态']}")
    else:
        pin = 查活跃钉(c, 格号)
        if pin is None:
            raise ValueError(f"无活跃钉:{格号}")

    ts = _now()
    c.execute(
        "UPDATE 只读声明册 SET 钉态='揭', 揭时=?, 揭因=? WHERE 钉号=?",
        (ts, 揭因, pin["钉号"]),
    )
    c.commit()
    return {
        "ok": True,
        "钉号": pin["钉号"],
        "格号": pin["格号"],
        "声明世代": pin["声明世代"],
        "水位": "可写",
        "揭时": ts,
    }


def 钉声明(c, 格号: str, *, 声明由: str = "接口") -> dict[str, Any]:
    """对无活跃钉的格重新声明只读：世代 +1，新钉前链接上一代（水位可回翻）。"""
    cell = c.execute("SELECT 格号 FROM 正缓存格 WHERE 格号=?", (格号,)).fetchone()
    if cell is None:
        raise ValueError(f"格不存在:{格号}")
    if 查活跃钉(c, 格号) is not None:
        raise ValueError(f"该格已有活跃钉:{格号}")
    if 查半钉(c, 格号) is not None:
        raise ValueError(错码_半写钉待收口)

    最新 = c.execute(
        "SELECT 钉号,声明世代 FROM 只读声明册 WHERE 格号=? "
        "ORDER BY 声明世代 DESC LIMIT 1",
        (格号,),
    ).fetchone()
    世代 = (最新["声明世代"] + 1) if 最新 else 1
    前钉号 = 最新["钉号"] if 最新 else None
    钉号 = _下一钉号(c)
    ts = _now()
    c.execute(
        "INSERT INTO 只读声明册"
        "(钉号,格号,声明世代,前钉号,钉态,声明由,钉时,备注) "
        "VALUES(?,?,?,?, '钉',?,?,'重新声明')",
        (钉号, 格号, 世代, 前钉号, 声明由, ts),
    )
    c.commit()
    return {
        "ok": True,
        "钉号": 钉号,
        "格号": 格号,
        "声明世代": 世代,
        "前钉号": 前钉号,
        "钉号链": _链号(c, 钉号),
    }


# ---- 半写现场模拟与拉起收口 ---------------------------------------------------
def 造半写钉(
    c,
    格号: str,
    *,
    钉号: str | None = None,
    假升: bool = True,
) -> dict[str, Any]:
    """测试/脚本用：模拟写钉中途断裂，留下 ``钉态='半'`` 残钉。

    假升=True 时同时把格态翻成 ``可写``（模拟断写流程留下的「假已升」）。
    """
    if c.execute("SELECT 格号 FROM 正缓存格 WHERE 格号=?", (格号,)).fetchone() is None:
        raise ValueError(f"格不存在:{格号}")
    if 查活跃钉(c, 格号) is not None:
        raise ValueError("该格已有活跃钉，不能再造半写")
    钉号 = 钉号 or f"{钉前缀}半-{int(_now() * 1000) % 10_0000:05d}"
    ts = _now()
    c.execute(
        "INSERT INTO 只读声明册"
        "(钉号,格号,声明世代,前钉号,钉态,声明由,钉时,备注) "
        "VALUES(?,?,?,NULL,'半','断写模拟',?,'半写残钉')",
        (钉号, 格号, 1, ts),
    )
    if 假升:
        c.execute("UPDATE 正缓存格 SET 态='可写' WHERE 格号=?", (格号,))
    c.commit()
    return {"ok": True, "钉号": 钉号, "格号": 格号, "假升": bool(假升)}


def 拉起核验(c) -> dict[str, Any]:
    """启动拉起收口：半写残钉砍半回空；假已升格态回滚（禁假已升）。

    回滚条件：格态为 ``可写`` 且本格没有任何 ``裁决='准'`` 的升写审计 ——
    正规准升在同一事务内留准账，绝不会被误回滚。
    """
    半钉 = c.execute("SELECT * FROM 只读声明册 WHERE 钉态='半'").fetchall()
    清理 = 0
    回滚假升 = 0
    恢复号: list[str] = []
    ts = _now()
    for p in 半钉:
        cell = c.execute(
            "SELECT 态 FROM 正缓存格 WHERE 格号=?", (p["格号"],)
        ).fetchone()
        有准账 = c.execute(
            "SELECT 1 FROM 升写审计 WHERE 格号=? AND 裁决='准' LIMIT 1",
            (p["格号"],),
        ).fetchone()
        回滚 = 0
        if cell is not None and cell["态"] == "可写" and 有准账 is None:
            c.execute(
                "UPDATE 正缓存格 SET 态='活' WHERE 格号=?", (p["格号"],)
            )
            回滚 = 1
            回滚假升 += 1
        恢复号_ = _新恢复号()
        c.execute(
            "INSERT INTO 钉恢复账"
            "(恢复号,钉号,格号,处置,回滚假升,时,说明) VALUES(?,?,?,?,?,?,?)",
            (恢复号_, p["钉号"], p["格号"], "砍半回空", 回滚, ts,
             "半写残钉收口删除，不视为活跃声明；假已升格态已回滚"),
        )
        c.execute("DELETE FROM 只读声明册 WHERE 钉号=?", (p["钉号"],))
        清理 += 1
        恢复号.append(恢复号_)
    c.commit()
    return {
        "ok": True,
        "半钉": 清理,
        "回滚假升": 回滚假升,
        "恢复号": 恢复号,
    }


# ---- 便于按备忘用词检索的别名 -------------------------------------------------
promote = 升写
unpin = 解钉
declare = 钉声明
recover = 拉起核验
seed_bag = 布设只读袋

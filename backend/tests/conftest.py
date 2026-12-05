"""只读禁升专测公共夹具。

- ``ro_promote_ok``：健康红场 —— 格-ro-001 带活跃钉 钉-ro-0001（世代 1），
  邻格 格-ro-002 带 钉-ro-0002，可写对照 格-rw-001 无钉。
- ``ro_promote_torn``：砍半现场 —— 主格残钉 钉-ro-半-0001（钉态='半'），
  格态被假升成 '可写' 且无准账；邻格钉与对照格保持完好。

每个夹具使用独立临时 sqlite 文件，连接随夹具关闭，互不串库。
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest

后端目录 = Path(__file__).resolve().parent.parent
if str(后端目录) not in sys.path:
    sys.path.insert(0, str(后端目录))

# 会话级独立数据目录：任何经过 app.db.连接() 的 HTTP 测试都不碰仓库 data/
os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="dnspin-ro-test-"))

from app.modules import 析钉栈  # noqa: E402
from app.modules.只读格禁升 import (  # noqa: E402
    初始化 as 只读初始化,
    布设只读袋,
    造半写钉,
)


class RO场景:
    """夹具束：连接 + 分键常量，测试按需取用。"""

    def __init__(self, c: sqlite3.Connection, **键):
        self.c = c
        self.__dict__.update(键)

    def 关闭(self) -> None:
        self.c.close()

    def __getitem__(self, key):
        return self.__dict__[key]


def _新连接(库文件: Path) -> sqlite3.Connection:
    c = sqlite3.connect(str(库文件), timeout=5.0)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA busy_timeout = 5000")
    析钉栈.初始化(c)
    只读初始化(c)
    return c


@pytest.fixture
def ro_promote_ok(tmp_path):
    c = _新连接(tmp_path / "ro_promote_ok.db")
    布设只读袋(c)
    sc = RO场景(
        c,
        场景="ro_promote_ok",
        只读格="格-ro-001",
        格号="格-ro-001",
        钉号="钉-ro-0001",
        世代=1,
        邻格="格-ro-002",
        邻格号="格-ro-002",
        邻钉号="钉-ro-0002",
        对照格="格-rw-001",
        对照格号="格-rw-001",
        对照钉号=None,
    )
    yield sc
    c.close()


@pytest.fixture
def ro_promote_torn(tmp_path):
    c = _新连接(tmp_path / "ro_promote_torn.db")
    布设只读袋(c)
    # 把主红格改造成「写钉砍半 + 假已升」的断写现场
    c.execute("DELETE FROM 只读声明册 WHERE 钉号=?", ("钉-ro-0001",))
    c.execute("UPDATE 正缓存格 SET 态='活' WHERE 格号=?", ("格-ro-001",))
    c.commit()
    造半写钉(
        c, "格-ro-001", 钉号="钉-ro-半-0001", 假升=True
    )
    sc = RO场景(
        c,
        场景="ro_promote_torn",
        只读格="格-ro-001",
        格号="格-ro-001",
        半钉号="钉-ro-半-0001",
        钉号="钉-ro-半-0001",
        世代=1,
        邻格="格-ro-002",
        邻格号="格-ro-002",
        邻钉号="钉-ro-0002",
        对照格="格-rw-001",
        对照格号="格-rw-001",
    )
    yield sc
    c.close()


@pytest.fixture
def api_client(tmp_path, monkeypatch):
    """HTTP 层客户端：把 app.db 的库路径钉到临时文件并初始化整套 seed。"""
    from fastapi.testclient import TestClient

    import app.db as dbmod
    from app import seed
    from app.main import app

    库路径 = tmp_path / "api_ro.db"
    monkeypatch.setattr(dbmod, "库路径", 库路径)
    monkeypatch.setattr(dbmod, "数据目录", tmp_path)
    seed.初始化库()
    with TestClient(app) as client:
        yield client

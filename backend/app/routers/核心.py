from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.db import 连接
from app.modules import 析钉栈
from app.modules import 只读格禁升 as 只读禁升

api = APIRouter()


class 窗体(BaseModel):
    条数: int = Field(default=3, ge=1, le=8)
    名键: str = "svc.local"
    现在: float | None = None


class 升写体(BaseModel):
    格号: str = Field(min_length=1)
    # 钉号仅用于识别「客户端手填」；服务端绝不采用，手填整拒
    钉号: str | None = None
    程号: str | None = None


class 解钉体(BaseModel):
    格号: str | None = None
    钉号: str | None = None
    揭因: str = "揭钉"


class 钉声明体(BaseModel):
    格号: str = Field(min_length=1)


def _run(fn, *a, **kw):
    c = 连接()
    try:
        return fn(c, *a, **kw)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.get("/api/健康")
def 健康():
    return {"ok": True, "名": "析钉"}


@api.get("/api/情概况")
def 情概况():
    return _run(析钉栈.情概况)


@api.get("/api/列表/{name}")
def 列表(name: str):
    return _run(析钉栈.列表, name)


@api.post("/api/清场归零")
def 清场归零():
    return _run(析钉栈.清场归零)


@api.post("/api/灌一撮问询")
def 灌一撮问询(body: 窗体):
    return _run(析钉栈.灌一撮问询, body.条数)


@api.post("/api/扫废到期")
def 扫废到期(body: 窗体):
    return _run(析钉栈.扫废到期, body.现在)


@api.post("/api/权威刷新回填")
def 权威刷新回填(body: 窗体):
    return _run(析钉栈.权威刷新回填, body.名键)


@api.post("/api/半截回填")
def 半截回填(body: 窗体):
    return _run(析钉栈.半截回填, body.名键)


@api.get("/api/析核对")
def 析核对():
    return _run(析钉栈.析核对)


# ===== 只读格禁升：钉号链绑定声明世代（独立键袋，不与区路由串写） =====


@api.get("/api/只读格视图")
def 只读格视图():
    """正缓存格页：每格左挂活跃钉影，钉号先露、与格号同屏。"""
    return _run(只读禁升.格视图)


@api.get("/api/只读钉册")
def 只读钉册():
    return _run(只读禁升.钉册视图)


@api.get("/api/只读核对")
def 只读核对():
    """核对位：格号 / 只读钉有无 / 格态 / 声明世代 + 钉号链。"""
    return _run(只读禁升.全量核对)


@api.get("/api/只读概况")
def 只读概况():
    """析情屏只读徽跟钉号走：活跃钉清单（钉号·格号·世代）。"""
    return _run(只读禁升.只读概况)


@api.get("/api/只读拒行")
def 只读拒行(格号: str | None = None):
    """只钉样张：升写拒行，可按格号过滤。"""
    return _run(只读禁升.升写拒行, 格号)


def _升写响应(body: 升写体):
    c = 连接()
    try:
        return 只读禁升.升写(
            c, body.格号, 手填钉号=body.钉号, 程号=body.程号
        )
    except ValueError as e:
        码 = str(e)
        # 400 同时带 detail 与结构化错码，前端/脚本/测试都可断言「只读禁升」
        return JSONResponse(
            status_code=400,
            content={"ok": False, "错码": 码, "detail": 码},
        )
    finally:
        c.close()


@api.post("/api/只读升写")
def 只读升写(body: 升写体):
    """升写入口：与钉校验同成败；声明只读的钉格一律红。"""
    return _升写响应(body)


@api.post("/api/升写")
def 升写别名(body: 升写体):
    """备忘用词别名入口，行为与 /api/只读升写完全一致。"""
    return _升写响应(body)


@api.post("/api/只读解钉")
def 只读解钉(body: 解钉体):
    return _run(只读禁升.解钉, 格号=body.格号, 钉号=body.钉号, 揭因=body.揭因)


@api.post("/api/只读钉声明")
def 只读钉声明(body: 钉声明体):
    """揭钉水位回翻：对无钉格重新声明，世代 +1 并接钉号链。"""
    return _run(只读禁升.钉声明, body.格号)


@api.post("/api/只读拉起核验")
def 只读拉起核验():
    """半写钉拉起收口：砍半回空、禁假已升。"""
    return _run(只读禁升.拉起核验)


@api.post("/api/只读袋重置")
def 只读袋重置():
    """只读袋按前缀清场并回种（联调红场重置，不碰主链格）。"""
    return _run(只读禁升.重置只读袋)

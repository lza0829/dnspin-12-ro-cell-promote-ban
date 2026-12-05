import React, { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";

/**
 * 只读禁升工程袋页面：
 * - 钉号与格号同屏，钉号列在前（先露只钉号）；
 * - 升写按钮走 /api/只读升写，与钉校验同成败，红错码直接上屏；
 * - 只钉样张（升写拒行）可按格号过滤；
 * - 解钉 / 重新声明 / 拉起核验 / 袋重置 覆盖揭钉与半写收口路径。
 */
export default function 只读禁升() {
  const [核对, set核对] = useState(null);
  const [钉册, set钉册] = useState([]);
  const [拒行, set拒行] = useState([]);
  const [概况, set概况] = useState(null);
  const [滤格号, set滤格号] = useState("");
  const [错, set错] = useState("");
  const [讯, set讯] = useState("");
  const [忙, set忙] = useState("");

  const 刷 = async () => {
    set错("");
    try {
      const [k, b, a, g] = await Promise.all([
        api("/api/只读核对"),
        api("/api/只读钉册"),
        api("/api/只读拒行"),
        api("/api/只读概况"),
      ]);
      set核对(k);
      set钉册(b);
      set拒行(a);
      set概况(g);
    } catch (e) {
      set错(e.message);
    }
  };

  useEffect(() => { 刷(); }, []);

  const 跑 = async (键, path, body = {}) => {
    set错("");
    set讯("");
    set忙(键);
    try {
      const r = await api(path, { method: "POST", body: JSON.stringify(body) });
      if (r && r.ok === false && r.错码) {
        set错(r.错码);
      } else {
        set讯(typeof r === "string" ? r : `已完成：${path}`);
      }
      await 刷();
    } catch (e) {
      set错(e.message);
    } finally {
      set忙("");
    }
  };

  const 升写 = (格号) => 跑(`升写-${格号}`, "/api/只读升写", { 格号 });
  const 解钉 = (格号) => 跑(`解钉-${格号}`, "/api/只读解钉", { 格号 });
  const 声明 = (格号) => 跑(`声明-${格号}`, "/api/只读钉声明", { 格号 });
  const 拉起 = () => 跑("拉起", "/api/只读拉起核验");
  const 重置 = () => {
    if (window.confirm("重置只读袋？将按 seed 分键清掉本袋钉册/审计/格并回种（不碰主链格）。")) {
      跑("重置", "/api/只读袋重置");
    }
  };

  const 过滤拒行 = useMemo(() => {
    const q = 滤格号.trim();
    if (!q) return 拒行;
    return 拒行.filter((r) => (r.格号 || "").includes(q));
  }, [拒行, 滤格号]);

  const 格行 = 核对?.格核对 || [];
  const 钉态文案 = { 钉: "活跃钉", 揭: "已揭钉", 半: "半写残钉" };

  return (
    <div className="卡">
      <h2>只读禁升 · 钉号链</h2>
      <p className="副">
        唯一只读轴是只读声明册：钉含 格号 / 钉号 / 声明世代。升写入口与钉校验同成败；
        钉链只服务只读声明世代，与区路由串写、TTL 扫废、冲刷收口拆键。
      </p>

      <div className="行">
        <button className="珀" onClick={刷}>刷新</button>
        <button className="次" onClick={拉起} disabled={忙 === "拉起"}>
          {忙 === "拉起" ? "收口中…" : "半写拉起核验"}
        </button>
        <button className="次" onClick={重置} disabled={忙 === "重置"}>
          {忙 === "重置" ? "重置中…" : "只读袋重置"}
        </button>
      </div>

      {错 && <div className="错" role="alert">✕ {错}（错码：{错}）</div>}
      {讯 && <div className="讯">✓ {讯}</div>}

      {概况 && (
        <ul className="徽">
          <li><b>{概况.活跃钉}</b><span>活跃钉</span></li>
          <li><b>{概况.半写钉}</b><span>半写残钉</span></li>
          <li><b>{概况.拒行}</b><span>升写拒（红）</span></li>
          <li><b>{概况.准行}</b><span>升写准（绿）</span></li>
        </ul>
      )}

      <h3 className="小节">钉册 × 格态同屏（钉号先露）</h3>
      <table>
        <thead>
          <tr>
            <th>钉号</th><th>格号</th><th>声明世代</th><th>钉态</th>
            <th>前钉号</th><th>格态</th><th>只读钉</th><th>操作</th>
          </tr>
        </thead>
        <tbody>
          {格行.map((r) => (
            <tr key={r.格号} className={r.半写钉 ? "行半" : r.只读钉有无 ? "行钉" : ""}>
              <td><b className="钉号">{r.钉号 || "—"}</b>{r.半写钉 ? <div className="小注">残钉 {r.半写钉}</div> : null}</td>
              <td>{r.格号}</td>
              <td>{r.声明世代 ?? "—"}</td>
              <td>{r.只读钉有无 ? "钉" : r.半写钉 ? "半" : "无"}</td>
              <td>{(r.钉号链 || []).slice(0, -1).join(" → ") || "—"}</td>
              <td><span className={`态签 态-${r.格态}`}>{r.格态}</span></td>
              <td>{r.只读钉有无 ? "有" : "无"}</td>
              <td className="操作格">
                <button
                  className="小"
                  onClick={() => 升写(r.格号)}
                  disabled={!!忙}
                  title="升写入口：有活跃钉必拒（只读禁升）"
                >升写</button>
                {r.只读钉有无 && (
                  <button className="小 次" onClick={() => 解钉(r.格号)} disabled={!!忙}>解钉</button>
                )}
                {!r.只读钉有无 && !r.半写钉 && (
                  <button className="小 次" onClick={() => 声明(r.格号)} disabled={!!忙}>声明只读</button>
                )}
              </td>
            </tr>
          ))}
          {格行.length === 0 && (
            <tr><td colSpan={8} className="空行">暂无袋内格（可点「只读袋重置」回种）</td></tr>
          )}
        </tbody>
      </table>

      <h3 className="小节">只钉样张 · 升写拒行（按格号过滤）</h3>
      <div className="行">
        <input
          className="滤"
          placeholder="按格号过滤，如 格-ro-001"
          value={滤格号}
          onChange={(e) => set滤格号(e.target.value)}
        />
        <button className="次" onClick={() => set滤格号("")}>清空过滤</button>
        <span className="小注">命中 {过滤拒行.length} / {拒行.length} 条拒行</span>
      </div>
      <table>
        <thead>
          <tr><th>审号</th><th>格号</th><th>钉号</th><th>世代</th><th>错码</th><th>钉号链</th><th>程号</th></tr>
        </thead>
        <tbody>
          {过滤拒行.map((a) => (
            <tr key={a.审号}>
              <td className="小注">{a.审号}</td>
              <td>{a.格号}</td>
              <td><b className="钉号">{a.钉号 || "—"}</b></td>
              <td>{a.声明世代 ?? "—"}</td>
              <td><span className="错码签">{a.错码}</span></td>
              <td>{(a.链 || []).join(" ← ") || "—"}</td>
              <td className="小注">{a.程号 || "—"}</td>
            </tr>
          ))}
          {过滤拒行.length === 0 && (
            <tr><td colSpan={7} className="空行">没有匹配的升写拒行（对钉格点「升写」后留痕）</td></tr>
          )}
        </tbody>
      </table>

      <h3 className="小节">钉册全链（含已揭钉）</h3>
      <table>
        <thead>
          <tr><th>钉号</th><th>格号</th><th>世代</th><th>前钉号</th><th>钉态</th><th>声明由</th><th>揭因</th></tr>
        </thead>
        <tbody>
          {钉册.map((p) => (
            <tr key={p.钉号}>
              <td><b className="钉号">{p.钉号}</b></td>
              <td>{p.格号}</td>
              <td>{p.声明世代}</td>
              <td>{p.前钉号 || "—"}</td>
              <td>{钉态文案[p.钉态] || p.钉态}</td>
              <td>{p.声明由}</td>
              <td>{p.揭因 || "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

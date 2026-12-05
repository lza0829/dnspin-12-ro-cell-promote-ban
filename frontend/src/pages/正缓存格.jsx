import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

/**
 * 正缓存格页：钉号先露、与格号同屏。
 * 数据源 /api/只读格视图 是正缓存格 LEFT JOIN 活跃只读钉的影视图；
 * 每行「升写」按钮走同一升写入口，钉格必回 只读禁升（红），无钉格才转可写（绿）。
 */
export default function 正缓存格() {
  const [rows, setRows] = useState([]);
  const [错, set错] = useState("");
  const [讯, set讯] = useState("");
  const [忙格, set忙格] = useState("");

  const 刷 = () =>
    api("/api/只读格视图")
      .then(setRows)
      .catch((e) => set错(e.message));

  useEffect(() => { 刷(); }, []);

  const 升写 = async (格号) => {
    set错("");
    set讯("");
    set忙格(格号);
    try {
      const r = await api("/api/只读升写", {
        method: "POST",
        body: JSON.stringify({ 格号 }),
      });
      set讯(`格 ${格号} 升写${r.裁决 === "准" ? "成功（格态→可写）" : "被拒"}`);
      await 刷();
    } catch (e) {
      set错(`格 ${格号} 升写被拒：${e.message}`);
    } finally {
      set忙格("");
    }
  };

  const 时文 = (t) => {
    if (!t) return "—";
    const d = new Date(t * 1000);
    return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  };

  return (
    <div className="卡">
      <h2>正缓存格</h2>
      <div className="行">
        <button className="次" onClick={刷}>刷新</button>
        <Link className="链接钮" to="/只读禁升">只读钉号链工程袋 →</Link>
      </div>
      <p className="副">首列只露钉号：有钉即声明只读世代，升写按钮与钉校验同成败；无钉格才准升写。</p>
      {错 && <div className="错" role="alert">✕ {错}</div>}
      {讯 && <div className="讯">✓ {讯}</div>}
      <table>
        <thead>
          <tr>
            <th>钉号</th>
            <th>格号</th>
            <th>名键</th>
            <th>格态</th>
            <th>声明世代</th>
            <th>只读钉</th>
            <th>TTL秒</th>
            <th>入时</th>
            <th>升写入口</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.格号} className={r.只读钉有无 ? "行钉" : ""}>
              <td><b className="钉号">{r.钉号 || "—"}</b></td>
              <td>{r.格号}</td>
              <td>{r.名键}</td>
              <td><span className={`态签 态-${r.格态}`}>{r.格态}</span></td>
              <td>{r.声明世代 ?? "—"}</td>
              <td>{r.只读钉有无 ? "有" : "无"}</td>
              <td>{r.TTL秒}</td>
              <td className="小注">{时文(r.入时)}</td>
              <td>
                <button
                  className="小"
                  disabled={忙格 === r.格号}
                  onClick={() => 升写(r.格号)}
                  title={r.只读钉有无 ? `钉 ${r.钉号} 绑定声明世代 ${r.声明世代}，升写必拒` : "无活跃只读钉，可升写"}
                >
                  {忙格 === r.格号 ? "…" : "升写"}
                </button>
              </td>
            </tr>
          ))}
          {rows.length === 0 && (
            <tr><td colSpan={9} className="空行">暂无正缓存格</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

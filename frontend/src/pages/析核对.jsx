import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function 析核对() {
  const [k, setK] = useState(null);
  const [ro, setRo] = useState(null);
  const [错, set错] = useState("");
  const 刷 = () => {
    set错("");
    Promise.all([
      api("/api/析核对").then(setK),
      api("/api/只读核对").then(setRo),
    ]).catch((e) => set错(e.message));
  };
  useEffect(() => { 刷(); }, []);
  const 半截 = async () => {
    set错("");
    try {
      await api("/api/半截回填", { method: "POST", body: "{}" });
      刷();
    } catch (e) { set错(e.message); }
  };
  return (
    <div className="卡">
      <h2>析核对</h2>
      <div className="行">
        <button className="珀" onClick={刷}>再核一次</button>
        <button className="次" onClick={半截}>半截回填</button>
      </div>
      {错 && <div className="错">{错}</div>}
      {k && (
        <ul className="徽">
          <li><b>{k.核对位}</b><span>核对位</span></li>
          <li><b>{k.正格活}</b><span>正格活</span></li>
          <li><b>{k.负格活}</b><span>负格活</span></li>
          <li><b>{k.权威可答}</b><span>权威可答</span></li>
          <li><b>{k.命中行}</b><span>命中行</span></li>
          <li><b>{String(k.半截脏)}</b><span>半截脏</span></li>
        </ul>
      )}

      <h3 className="小节">只读钉核对（钉号先露 · 交格号/钉有无/格态/声明世代）</h3>
      {ro && (
        <>
          <ul className="徽">
            <li><b>{ro.只读钉}</b><span>活跃只读钉</span></li>
            <li><b>{ro.半写钉}</b><span>半写残钉</span></li>
            <li><b>{ro.拒行}</b><span>升写拒行</span></li>
            <li><b>{ro.准行}</b><span>升写准行</span></li>
          </ul>
          <table>
            <thead>
              <tr>
                <th>钉号</th><th>格号</th><th>只读钉有无</th><th>格态</th>
                <th>声明世代</th><th>半写钉</th><th>钉号链</th>
              </tr>
            </thead>
            <tbody>
              {(ro.格核对 || []).map((r) => (
                <tr key={r.格号} className={r.只读钉有无 ? "行钉" : r.半写钉 ? "行半" : ""}>
                  <td><b className="钉号">{r.钉号 || "—"}</b></td>
                  <td>{r.格号}</td>
                  <td>{r.只读钉有无 ? "有" : "无"}</td>
                  <td><span className={`态签 态-${r.格态}`}>{r.格态}</span></td>
                  <td>{r.声明世代 ?? "—"}</td>
                  <td>{r.半写钉 || "—"}</td>
                  <td>{(r.钉号链 || []).join(" ← ") || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  );
}

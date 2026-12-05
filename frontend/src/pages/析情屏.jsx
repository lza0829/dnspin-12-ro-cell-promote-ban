import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function 析情屏() {
  const [g, setG] = useState(null);
  const [ro, setRo] = useState(null);
  const [错, set错] = useState("");
  const 刷 = () => {
    set错("");
    Promise.all([
      api("/api/情概况").then(setG),
      api("/api/只读概况").then(setRo),
    ]).catch((e) => set错(e.message));
  };
  useEffect(() => { 刷(); }, []);
  const 跑 = async (path) => {
    set错("");
    try {
      await api(path, { method: "POST", body: "{}" });
      await 刷();
    } catch (e) { set错(e.message); }
  };
  return (
    <div className="卡">
      <p className="英雄">析钉</p>
      <p className="副">查询入池，正负缓存落格，寿期扫废，权威回填对拍。</p>
      <div className="行">
        <button className="珀" onClick={() => 跑("/api/清场归零")}>清场归零</button>
        <button onClick={() => 跑("/api/灌一撮问询")}>灌一撮问询</button>
        <button className="次" onClick={刷}>刷新</button>
      </div>
      {错 && <div className="错">{错}</div>}
      {g && (
        <ul className="徽">
          <li><b>{g.问询}</b><span>问询</span></li>
          <li><b>{g.正活}</b><span>正格活</span></li>
          <li><b>{g.负活}</b><span>负格活</span></li>
          <li><b>{g.命中}</b><span>命中账</span></li>
          <li><b>{g.权威开}</b><span>权威开</span></li>
          <li><b>{g.空桩}</b><span>空桩</span></li>
        </ul>
      )}

      <h3 className="小节">只读徽 · 跟钉号走（钉号 → 格号 → 声明世代）</h3>
      {ro && (
        <div className="钉徽行">
          {ro.活跃清单.length === 0 && (
            <span className="钉徽 空">无活跃钉：只读水位为空，格可升写</span>
          )}
          {ro.活跃清单.map((p) => (
            <span className="钉徽" key={p.钉号} title={`${p.格号} · 声明世代 ${p.声明世代}`}>
              <b>{p.钉号}</b>
              <em>{p.格号} · 世代{p.声明世代}</em>
            </span>
          ))}
          {ro.半写钉 > 0 && (
            <span className="钉徽 半">半写残钉 {ro.半写钉}（待拉起核验）</span>
          )}
        </div>
      )}
    </div>
  );
}

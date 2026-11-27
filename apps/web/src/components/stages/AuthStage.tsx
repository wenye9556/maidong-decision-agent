"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";

const LEVELS = [
  { level: 0, label: "L0 仅分析", desc: "全流程可看，无任何动作", enabled: true },
  { level: 1, label: "L1 提醒", desc: "降价/补货/售罄盯守（模拟）", enabled: true },
  { level: 2, label: "L2 清单", desc: "领券核验清单/加购清单预览（模拟）", enabled: true },
  { level: 3, label: "L3 锁单", desc: "未开放：未接真实交易接口", enabled: false },
];

export default function AuthStage() {
  const decisionId = useDecisionStore((s) => s.decisionId);
  const [granted, setGranted] = useState<number | null>(null);
  const [auditId, setAuditId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const authorize = async (level: number, action: string, detail: string) => {
    if (!decisionId || busy) return;
    setBusy(true);
    try {
      const res = await fetch(`/api/decisions/${decisionId}/authorize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ level, action, detail, confirmed: true }),
      });
      const data = await res.json();
      if (data.audit) {
        setGranted(level);
        setAuditId(data.audit.audit_id);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-xl font-semibold">第四步：允许系统做什么</h2>

      <div className="flex flex-col gap-2">
        {LEVELS.map((l) => (
          <div
            key={l.level}
            className={`glass flex items-center justify-between rounded-xl p-3.5 ${
              !l.enabled ? "opacity-50" : ""
            } ${granted === l.level ? "selected-glow" : ""}`}
          >
            <div>
              <div className="text-sm font-semibold text-[#f2f6fb]">{l.label}</div>
              <div className="mt-0.5 text-xs text-[#8d9bad]">{l.desc}</div>
            </div>
            {l.enabled && l.level > 0 && (
              <button
                onClick={() =>
                  authorize(
                    l.level,
                    l.level === 1 ? "alert_create" : "checklist_generate",
                    l.level === 1 ? "目标尺码售罄盯守" : "领券与试穿核验清单",
                  )
                }
                disabled={busy || granted !== null}
                className="focus-ring rounded-lg border border-[#72e4cd] px-3 py-1.5 text-xs text-[#72e4cd] transition-colors hover:bg-[#72e4cd] hover:text-[#07120f] disabled:opacity-40"
              >
                {granted === l.level ? "已模拟授权" : "确认授权"}
              </button>
            )}
            {l.level === 0 && (
              <span className="rounded-full bg-[#141f2e] px-2 py-1 text-[10px] text-[#8d9bad]">当前默认</span>
            )}
          </div>
        ))}
      </div>

      {granted !== null && auditId && (
        <div className="glass rounded-2xl border-l-2 border-[#65d6a4] p-4">
          <div className="text-xs text-[#8d9bad]">模拟策略已写入本地审计</div>
          <div className="mt-1 font-mono text-xs text-[#82b4ff]">{auditId}</div>
          <div className="mt-2 rounded-lg bg-[#141f2e] p-3 text-xs leading-5 text-[#b8c4d4]">
            <div className="text-[#f2f6fb]">领券与试穿核验清单（模拟生成，不真实执行）</div>
            <ul className="mt-1 list-inside list-disc">
              <li>下单前：确认店铺券与平台券均可领取（条件到手价 ¥699）</li>
              <li>周三到货当晚：带硬质护踝+比赛厚袜，室内地毯试穿 15 分钟</li>
              <li>若鞋舌压迫：周四上午申请退换，备选方案次日达仍赶得上周六</li>
              <li>敏感字段在审计中已脱敏为 [SENSITIVE:*]</li>
            </ul>
          </div>
          <div className="mt-2 text-[10px] text-[#8d9bad]">
            SIMULATED_POLICY_DEMO_NO_EXTERNAL_EXECUTION · 不下单 · 不真实执行 · 不会真发通知
          </div>
        </div>
      )}
    </div>
  );
}

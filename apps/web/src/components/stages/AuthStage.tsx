"use client";

import { useEffect, useState } from "react";
import { useDecisionStore } from "@/lib/store";
import type { SSEEventEnvelope } from "@/types/contracts";

const LEVELS = [
  { level: 0, label: "L0 仅分析", desc: "全流程可看，无任何动作", enabled: true },
  { level: 1, label: "L1 提醒", desc: "降价/补货/售罄盯守（模拟）", enabled: true },
  { level: 2, label: "L2 清单", desc: "领券核验清单/加购清单预览（模拟）", enabled: true },
  { level: 3, label: "L3 锁单", desc: "未开放：未接真实交易接口", enabled: false },
];

type Plan = { product_name: string; price_quote: { final_price: number } };

export default function AuthStage() {
  const decisionId = useDecisionStore((state) => state.decisionId);
  const released = useDecisionStore((state) => state.released);
  const appendEvents = useDecisionStore((state) => state.appendEvents);
  const [granted, setGranted] = useState<number | null>(null);
  const [auditId, setAuditId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const planEvent = released.find((event) => event.event_type === "plan_generated");
  const plans = planEvent ? ((planEvent.payload as { plans?: Plan[] }).plans ?? []) : [];
  const topPlan = plans[0];

  useEffect(() => { setGranted(null); setAuditId(null); setError(null); }, [decisionId]);

  const authorize = async (level: number) => {
    if (!decisionId || busy) return;
    setBusy(true);
    setError(null);
    try {
      const action = level === 1 ? "alert_create" : "checklist_generate";
      const detail = level === 1 ? "目标尺码售罄盯守" : "领券与试穿核验清单";
      const response = await fetch(`/api/decisions/${decisionId}/authorize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ level, action, detail, confirmed: true }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "授权失败");
      setGranted(level);
      setAuditId(data.audit.audit_id);
      appendEvents((data.events ?? []) as SSEEventEnvelope[]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "授权失败");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <div>
        <div className="text-xs font-medium text-[var(--color-accent-primary)]">04 / AUTHORIZATION</div>
        <h2 className="mt-1 text-xl font-semibold">允许系统做什么</h2>
        <p className="mt-1 text-xs leading-5 text-[var(--color-text-muted)]">默认 L0。每次只执行一个明确动作，授权只写本地模拟审计。</p>
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        {LEVELS.map((level) => (
          <div key={level.level} className={`glass flex items-center justify-between gap-3 rounded-xl p-3.5 ${!level.enabled ? "opacity-50" : ""} ${granted === level.level ? "selected-glow" : ""}`}>
            <div>
              <div className="text-sm font-semibold text-[var(--color-text-primary)]">{level.label}</div>
              <div className="mt-1 text-xs leading-5 text-[var(--color-text-muted)]">{level.desc}</div>
            </div>
            {level.enabled && level.level > 0 && (
              <button onClick={() => authorize(level.level)} disabled={busy || granted !== null} className="focus-ring shrink-0 rounded-lg border border-[var(--color-accent-primary)] px-3 py-1.5 text-xs text-[var(--color-accent-primary)] transition-colors hover:bg-[var(--color-accent-primary)] hover:text-[var(--color-text-onaccent)] disabled:opacity-40">
                {granted === level.level ? "已模拟授权" : level.level === 2 ? "确认生成清单" : "确认模拟提醒"}
              </button>
            )}
            {level.level === 0 && <span className="rounded-full bg-[var(--color-surface-raised)] px-2 py-1 text-[11px] text-[var(--color-text-muted)]">当前默认</span>}
          </div>
        ))}
      </div>
      {error && <div role="alert" className="rounded-lg border border-[var(--color-state-danger)]/40 bg-[var(--color-state-danger)]/10 p-3 text-xs text-[var(--color-state-danger)]">{error}</div>}
      {granted !== null && auditId && (
        <section className="glass rounded-2xl border-l-2 border-[var(--color-state-success)] p-4" aria-live="polite">
          <div className="text-xs text-[var(--color-text-muted)]">模拟策略已写入本地审计</div>
          <div className="mt-1 font-mono text-xs text-[var(--color-state-info)]">{auditId}</div>
          <div className="mt-3 rounded-lg bg-[var(--color-surface-raised)] p-3 text-xs leading-6 text-[var(--color-text-secondary)]">
            {granted === 2 ? (
              <>
                <div className="font-semibold text-[var(--color-text-primary)]">领券与试穿核验清单（模拟生成，不真实执行）</div>
                <ul className="mt-1 list-inside list-disc">
                  <li>下单前：逐张确认券门槛、适用配色、运费与退换条件{topPlan ? `（${topPlan.product_name}，条件到手价 ¥${topPlan.price_quote.final_price}）` : ""}</li>
                  <li>到货当晚：带硬质护踝+比赛厚袜，室内地毯试穿 15 分钟</li>
                  <li>若鞋舌压迫：按快照售后规则尽早申请退换，并核验备选到货时间</li>
                  <li>敏感字段在审计中已脱敏为 [SENSITIVE:*]</li>
                </ul>
              </>
            ) : (
              <>
                <div className="font-semibold text-[var(--color-text-primary)]">售罄盯守策略（模拟，不会真实通知）</div>
                <ul className="mt-1 list-inside list-disc"><li>目标：{topPlan?.product_name ?? "当前主推款"}的目标尺码</li><li>策略：仅在本地演示审计中记录触发条件，不创建平台提醒</li></ul>
              </>
            )}
          </div>
          <div className="mt-2 text-[11px] leading-5 text-[var(--color-text-muted)]">SIMULATED_POLICY_DEMO_NO_EXTERNAL_EXECUTION · 不下单 · 不真实执行 · 不会真发通知</div>
        </section>
      )}
    </div>
  );
}

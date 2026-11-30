"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useDecisionStore } from "@/lib/store";
import dynamic from "next/dynamic";
import CompareStage from "@/components/stages/CompareStage";
import AuthStage from "@/components/stages/AuthStage";
import GapStage from "@/components/stages/GapStage";

const Funnel3D = dynamic(() => import("@/components/three/Funnel3D"), {
  ssr: false,
  loading: () => <div className="flex h-56 items-center justify-center rounded-xl bg-[var(--color-bg-subtle)] text-xs text-[var(--color-text-muted)]">3D 加载中…</div>,
});

const STAGE_LABELS: Record<string, string> = { gap: "该不该买", which: "买哪双", when: "买还是等", auth: "授权", meta: "" };
const EVENT_COLORS: Record<string, string> = {
  wardrobe_matched: "var(--color-state-success)", candidate_filter: "var(--color-accent-primary)", candidate_rejected: "var(--color-state-danger)",
  score_computed: "var(--color-accent-primary)", plan_generated: "var(--color-accent-primary)", price_evaluated: "var(--color-state-warning)",
  authorization_granted: "var(--color-state-star)", audit_written: "var(--color-state-star)", error: "var(--color-state-danger)",
};

function safePayload(payload: unknown): string {
  const text = JSON.stringify(payload, (key, value) => {
    if (["source_input", "raw_input", "ankle_injury", "injury_history", "weight", "weight_kg", "height", "medical_note"].includes(key)) return `[SENSITIVE:${key}]`;
    return value;
  }, 1);
  return text.length > 2000 ? `${text.slice(0, 2000)}\n…（调试视图已截断）` : text;
}

type Tab = "stage" | "timeline" | "auth";

/** 审计抽屉：决策轨迹、3D 漏斗、证据链与授权面板——
 *  对话是用户体验的主角，审计是评委和演示者随时可翻开的底牌。 */
export default function AuditDrawer() {
  const open = useDecisionStore((s) => s.auditOpen);
  const setOpen = useDecisionStore((s) => s.setAuditOpen);
  const released = useDecisionStore((s) => s.released);
  const funnelCounts = useDecisionStore((s) => s.funnelCounts);
  const gateEvents = useDecisionStore((s) => s.gateEvents);
  const currentStage = useDecisionStore((s) => s.currentStage);
  const enabled3D = useDecisionStore((s) => s.enabled3D);
  const [tab, setTab] = useState<Tab>("stage");
  const [expanded, setExpanded] = useState<number | null>(null);

  const authorization = [...released].reverse().find((event) => event.event_type === "authorization_granted");
  const currentLevel = (authorization?.payload as { level?: number } | undefined)?.level ?? 0;
  const auditId = (authorization?.payload as { audit_id?: string } | undefined)?.audit_id;
  const starIds = released
    .filter((event) => event.event_type === "candidate_rejected")
    .map((event) => (event.payload as { rejection?: { preference_bonus_shown?: number | null; catalog_index?: number } }).rejection)
    .filter((rejection) => (rejection?.preference_bonus_shown ?? 0) > 0 && typeof rejection?.catalog_index === "number")
    .map((rejection) => rejection!.catalog_index!);
  const total = funnelCounts[0] ?? 28;
  const displayCounts = funnelCounts.length >= 5 ? funnelCounts : [total, total, total, total, total];

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setOpen(false)}
            className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          />
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 30, stiffness: 300 }}
            className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-[var(--color-surface-raised)] bg-[var(--color-canvas)] lg:max-w-lg"
          >
            <div className="flex items-center justify-between border-b border-[var(--color-surface-raised)] px-4 py-3">
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold">审计轨迹</span>
                <span className="text-[11px] text-[var(--color-text-muted)]">{released.length} 事件 · 可复验</span>
              </div>
              <button onClick={() => setOpen(false)} aria-label="关闭审计轨迹" className="focus-ring rounded-md border border-[var(--color-border-interactive)] px-2 py-1 text-xs text-[var(--color-text-secondary)] hover:border-[var(--color-accent-primary)]">
                收起 ✕
              </button>
            </div>

            <div className="flex gap-1 border-b border-[var(--color-surface-raised)] px-3 pt-2">
              {([
                ["stage", "阶段视图"],
                ["timeline", "事件流"],
                ["auth", "授权审计"],
              ] as [Tab, string][]).map(([key, label]) => (
                <button
                  key={key}
                  onClick={() => setTab(key)}
                  className={`focus-ring rounded-t-lg px-3 py-1.5 text-xs transition-colors ${tab === key ? "bg-[var(--color-surface-raised)] text-[var(--color-accent-primary)]" : "text-[var(--color-text-muted)] hover:text-[var(--color-text-secondary)]"}`}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="flex-1 overflow-y-auto p-4">
              {tab === "stage" && (
                <div className="flex flex-col gap-4">
                  {enabled3D && gateEvents.length > 0 && <Funnel3D counts={displayCounts} starIds={starIds} />}
                  {currentStage === "when" ? <CompareStage focus="price" /> : currentStage === "auth" ? <AuthStage /> : currentStage === "which" ? null : <GapStage />}
                  {currentStage === "which" && gateEvents.length > 0 && (
                    <div className="grid grid-cols-1 gap-2">
                      {gateEvents.map((ev) => {
                        const p = ev.payload as { gate: string; before: number; after: number; eliminated: { product_id: string; reasons: string[] }[] };
                        return (
                          <div key={p.gate} className="glass rounded-xl p-3">
                            <div className="flex items-center justify-between">
                              <span className="text-xs text-[var(--color-text-muted)]">{p.gate}</span>
                              <span className="text-sm font-semibold text-[var(--color-accent-primary)]">{p.before} → {p.after}</span>
                            </div>
                            <div className="mt-2 flex flex-col gap-1">
                              {p.eliminated.slice(0, 3).map((e) => (
                                <div key={e.product_id} className="text-[11px] text-[var(--color-text-secondary)]">
                                  <span className="text-[var(--color-state-danger)]">✕</span> {e.product_id}{e.reasons[0] ? `：${e.reasons[0]}` : ""}
                                </div>
                              ))}
                              {p.eliminated.length > 3 && <span className="text-[10px] text-[var(--color-text-muted)]">另 {p.eliminated.length - 3} 双淘汰…</span>}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}

              {tab === "timeline" && (
                <div className="flex flex-col">
                  {released.length === 0 ? (
                    <div className="rounded-lg bg-[var(--color-bg-subtle)] p-3 text-xs leading-5 text-[var(--color-text-muted)]">等待事件。每次过滤、评分和授权都会在这里留下可复验记录。</div>
                  ) : (
                    released.map((event) => {
                      const color = EVENT_COLORS[event.event_type] ?? "var(--color-state-info)";
                      const isOpen = expanded === event.seq_id;
                      return (
                        <button key={event.seq_id} onClick={() => setExpanded(isOpen ? null : event.seq_id)} aria-expanded={isOpen} className="focus-ring flex gap-2 border-l-2 py-2 pl-2 text-left transition-colors hover:bg-[var(--color-surface-raised)]/60" style={{ borderColor: color }}>
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="font-mono text-[11px] text-[var(--color-text-muted)]">#{event.seq_id}</span>
                              <span className="text-[11px]" style={{ color }}>{event.event_type}</span>
                              {STAGE_LABELS[event.stage_label] && <span className="rounded bg-[var(--color-surface-raised)] px-1.5 py-0.5 text-[11px] text-[var(--color-text-muted)]">{STAGE_LABELS[event.stage_label]}</span>}
                            </div>
                            <div className="mt-0.5 text-xs leading-5 text-[var(--color-text-secondary)]">{event.summary_text}</div>
                            {isOpen && <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded-lg bg-[var(--color-bg-subtle)] p-2 text-[11px] leading-4 text-[var(--color-text-muted)]">{safePayload(event.payload)}</pre>}
                          </div>
                        </button>
                      );
                    })
                  )}
                </div>
              )}

              {tab === "auth" && (
                <div className="flex flex-col gap-3">
                  <section className="glass rounded-2xl p-4">
                    <div className="mb-2 flex items-center justify-between"><span className="text-sm font-semibold">授权与审计</span><span className="text-xs text-[var(--color-accent-primary)]">当前 L{currentLevel}</span></div>
                    <div className="flex items-center gap-1.5">
                      {[0, 1, 2, 3].map((level) => (
                        <div key={level} className="flex-1">
                          <div className={`h-1.5 rounded-full ${level <= currentLevel && level < 3 ? "bg-[var(--color-accent-primary)]" : "bg-[var(--color-surface-raised)]"}`} />
                          <div className="mt-1 text-center text-[11px] text-[var(--color-text-muted)]">L{level}</div>
                        </div>
                      ))}
                    </div>
                    <div className="mt-2 text-[11px] leading-5 text-[var(--color-text-muted)]">
                      {currentLevel === 0 ? "默认仅分析。L3 锁单未开放：未接真实交易接口。" : `已显式确认 L${currentLevel} 模拟动作${auditId ? ` · ${auditId}` : ""}`} 所有动作均不真实执行。
                    </div>
                  </section>
                  <AuthStage />
                </div>
              )}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}

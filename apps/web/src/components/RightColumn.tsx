"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";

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
  return text.length > 2400 ? `${text.slice(0, 2400)}\n…（调试视图已截断）` : text;
}

export default function RightColumn() {
  const released = useDecisionStore((state) => state.released);
  const [expanded, setExpanded] = useState<number | null>(null);
  const shown = released.slice(-6);
  const authorization = [...released].reverse().find((event) => event.event_type === "authorization_granted");
  const currentLevel = (authorization?.payload as { level?: number } | undefined)?.level ?? 0;
  const auditId = (authorization?.payload as { audit_id?: string } | undefined)?.audit_id;

  return (
    <div className="flex flex-col gap-3">
      <section className="glass rounded-2xl p-4" aria-labelledby="timeline-title">
        <div className="mb-3 flex items-center justify-between">
          <span id="timeline-title" className="text-sm font-semibold">决策轨迹</span>
          <span className="text-[11px] text-[var(--color-text-muted)]">{released.length} 事件 · 脱敏调试</span>
        </div>
        {shown.length === 0 ? (
          <div className="rounded-lg bg-[var(--color-bg-subtle)] p-3 text-xs leading-5 text-[var(--color-text-muted)]">等待事件。每次过滤、评分和授权都会在这里留下可复验记录。</div>
        ) : (
          <div className="flex flex-col">
            {shown.map((event) => {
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
            })}
          </div>
        )}
      </section>

      <section className="glass rounded-2xl p-4" aria-labelledby="auth-summary-title">
        <div className="mb-2 flex items-center justify-between"><span id="auth-summary-title" className="text-sm font-semibold">授权与审计</span><span className="text-xs text-[var(--color-accent-primary)]">当前 L{currentLevel}</span></div>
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
    </div>
  );
}

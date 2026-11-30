"use client";

import { useDecisionStore, type StageKey } from "@/lib/store";

const STEPS: { key: StageKey; label: string }[] = [
  { key: "gap", label: "该不该买" },
  { key: "which", label: "买哪双" },
  { key: "when", label: "现在买还是等" },
  { key: "auth", label: "允许做什么" },
];

const STAGE_ORDER: StageKey[] = ["gap", "which", "when", "auth"];

/** 每步结论（由已释放事件推导；演示驾驶舱保证演讲节奏一致） */
function useStepConclusions() {
  const released = useDecisionStore((s) => s.released);
  const conclusions: Partial<Record<StageKey, string>> = {};
  for (const ev of released) {
    if (ev.event_type === "wardrobe_matched") {
      const gap = (ev.payload as { gap?: { status?: string } }).gap;
      conclusions.gap =
        gap?.status === "purchase_needed" ? "有缺口" : gap?.status === "no_purchase_needed" ? "不建议买" : "信息不足";
    }
    if (ev.event_type === "score_computed") {
      const top = (ev.payload as { top?: unknown[] }).top;
      if (top) conclusions.which = `${top.length} 双合格`;
    }
    if (ev.event_type === "price_evaluated") {
      const quote = (ev.payload as { price_quote?: { timing_advice?: string } }).price_quote;
      conclusions.when = { BUY_NOW: "建议现在买", BUY_IF_CONFIRMED: "确认后购买", WAIT: "建议等待", HOLD_REVIEW: "人工核验", NO_TIME: "时间不可行" }[quote?.timing_advice ?? ""] ?? "已评估";
    }
    if (ev.event_type === "authorization_granted") {
      const level = (ev.payload as { level?: number }).level ?? 0;
      conclusions.auth = `L${level} 已授权`;
    }
  }
  return conclusions;
}

export default function GoldenThreadNav() {
  const currentStage = useDecisionStore((s) => s.currentStage);
  const setStage = useDecisionStore((s) => s.setStage);
  const conclusions = useStepConclusions();
  const currentIdx = STAGE_ORDER.indexOf(currentStage);

  return (
    <nav className="flex h-11 items-stretch border-b border-[var(--color-surface-raised)] px-6" aria-label="决策金线">
      {STEPS.map((step, i) => {
        const isCurrent = i === currentIdx;
        const isDone = i < currentIdx || conclusions[step.key] !== undefined;
        const conclusion = conclusions[step.key];
        return (
          <button
            key={step.key}
            onClick={() => setStage(step.key)}
            aria-current={isCurrent ? "step" : undefined}
            className={`focus-ring flex min-w-0 flex-1 items-center justify-center gap-1 border-b-2 px-1 text-xs transition-colors sm:gap-2 sm:text-sm ${
              isCurrent
                ? "border-[var(--color-accent-primary)] text-[var(--color-accent-primary)]"
                : isDone
                  ? "border-transparent text-[var(--color-text-secondary)]"
                  : "border-transparent text-[var(--color-text-muted)]"
            }`}
          >
            <span className="text-xs opacity-60">{["①", "②", "③", "④"][i]}</span>
            <span>{step.label}</span>
            {conclusion && (
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] ${
                  isCurrent ? "bg-[var(--color-accent-primary)] text-[var(--color-text-onaccent)]" : "bg-[var(--color-surface-raised)] text-[var(--color-text-secondary)]"
                }`}
              >
                {conclusion}
              </span>
            )}
          </button>
        );
      })}
    </nav>
  );
}

"use client";

import { useDecisionStore, type StageKey } from "@/lib/store";

const STEPS: { key: StageKey; label: string }[] = [
  { key: "gap", label: "该不该买" },
  { key: "which", label: "买哪双" },
  { key: "when", label: "现在买还是等" },
  { key: "auth", label: "允许做什么" },
];

const STAGE_ORDER: StageKey[] = ["gap", "which", "when", "auth"];

function useStepConclusions() {
  const released = useDecisionStore((s) => s.released);
  const conclusions: Partial<Record<StageKey, string>> = {};
  for (const ev of released) {
    if (ev.event_type === "wardrobe_matched") {
      const gap = (ev.payload as { gap?: { status?: string } }).gap;
      conclusions.gap =
        gap?.status === "purchase_needed" ? "有缺口" : gap?.status === "no_purchase_needed" ? "不建议买" : gap?.status === "defer_purchase" ? "可缓缓" : "信息不足";
    }
    if (ev.event_type === "score_computed") {
      const passed = (ev.payload as { passed_count?: number }).passed_count;
      if (typeof passed === "number") conclusions.which = `${passed} 双合格`;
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

/** 决策金线紧凑进度链：嵌在对话顶部，随事件流点亮——agent 思考到哪一步一眼可见。
 *  借鉴一流 agent 的任务板模式：底部常驻一行「当前动作」，让用户随时知道 agent 在干什么。 */
export default function ProgressChain() {
  const status = useDecisionStore((s) => s.status);
  const currentStage = useDecisionStore((s) => s.currentStage);
  const released = useDecisionStore((s) => s.released);
  const conclusions = useStepConclusions();
  const currentIdx = STAGE_ORDER.indexOf(currentStage);

  if (status === "idle") return null;

  const busy = status === "connecting" || status === "streaming";
  const lastEvent = released.length ? released[released.length - 1] : null;
  const lastMeaningful = [...released].reverse().find((e) => e.event_type !== "session_started");
  const actionText = busy
    ? (lastEvent?.event_type === "thinking" ? lastEvent.summary_text : `正在推进：${STEPS[Math.max(0, currentIdx)].label}…`)
    : status === "done"
      ? "决策完成——接着聊，我随时重算"
      : null;

  return (
    <div className="flex flex-col gap-1 px-1 pb-2" aria-label="决策进度">
      <div className="flex items-center gap-1 overflow-x-auto">
        {STEPS.map((step, i) => {
          const isCurrent = i === currentIdx && status !== "done";
          const isDone = i < currentIdx || conclusions[step.key] !== undefined || status === "done";
          const conclusion = conclusions[step.key];
          return (
            <div key={step.key} className="flex shrink-0 items-center gap-1">
              {i > 0 && <span className="mx-0.5 h-px w-3 bg-[var(--color-border-interactive)]/60" />}
              <div
                className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] transition-colors duration-500 ${
                  isCurrent
                    ? "border-[var(--color-accent-primary)]/70 bg-[var(--color-accent-primary)]/10 text-[var(--color-accent-primary)]"
                    : isDone
                      ? "border-[var(--color-accent-primary)]/30 text-[var(--color-text-secondary)]"
                      : "border-[var(--color-border-interactive)]/40 text-[var(--color-border-interactive)]"
                }`}
              >
                {isDone && !isCurrent ? (
                  <span className="text-[var(--color-accent-primary)]">✓</span>
                ) : (
                  <span className={`inline-block h-1.5 w-1.5 rounded-full ${isCurrent ? "animate-pulse bg-[var(--color-accent-primary)]" : "bg-[var(--color-border-interactive)]"}`} />
                )}
                <span>{step.label}</span>
                {conclusion && <span className="font-medium text-[var(--color-text-primary)]">{conclusion}</span>}
              </div>
            </div>
          );
        })}
      </div>
      {actionText && (
        <div className="flex items-center gap-1.5 pl-1 text-[11px] text-[var(--color-text-muted)]">
          {busy && <span className="inline-block h-1.5 w-1.5 animate-ping rounded-full bg-[var(--color-accent-primary)]" />}
          <span className="truncate">{busy ? actionText : actionText}</span>
          {busy && lastMeaningful && lastMeaningful.event_type !== "thinking" && (
            <span className="shrink-0 text-[var(--color-border-interactive)]">· {lastMeaningful.summary_text.slice(0, 24)}</span>
          )}
        </div>
      )}
    </div>
  );
}

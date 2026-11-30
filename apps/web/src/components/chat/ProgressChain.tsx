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

/** 决策金线紧凑进度链：嵌在对话顶部，随事件流点亮——agent 思考到哪一步一眼可见 */
export default function ProgressChain() {
  const status = useDecisionStore((s) => s.status);
  const currentStage = useDecisionStore((s) => s.currentStage);
  const conclusions = useStepConclusions();
  const currentIdx = STAGE_ORDER.indexOf(currentStage);

  if (status === "idle") return null;

  return (
    <div className="flex items-center gap-1 overflow-x-auto px-1 pb-2" aria-label="决策进度">
      {STEPS.map((step, i) => {
        const isCurrent = i === currentIdx && status !== "done";
        const isDone = i < currentIdx || conclusions[step.key] !== undefined || status === "done";
        const conclusion = conclusions[step.key];
        return (
          <div key={step.key} className="flex shrink-0 items-center gap-1">
            {i > 0 && <span className="mx-0.5 h-px w-3 bg-[#52677c]/60" />}
            <div
              className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] transition-colors duration-500 ${
                isCurrent
                  ? "border-[#72e4cd]/70 bg-[#72e4cd]/10 text-[#72e4cd]"
                  : isDone
                    ? "border-[#72e4cd]/30 text-[#b8c4d4]"
                    : "border-[#52677c]/40 text-[#52677c]"
              }`}
            >
              {isDone && !isCurrent ? (
                <span className="text-[#72e4cd]">✓</span>
              ) : (
                <span className={`inline-block h-1.5 w-1.5 rounded-full ${isCurrent ? "animate-pulse bg-[#72e4cd]" : "bg-[#52677c]"}`} />
              )}
              <span>{step.label}</span>
              {conclusion && <span className="font-medium text-[#f2f6fb]">{conclusion}</span>}
            </div>
          </div>
        );
      })}
    </div>
  );
}

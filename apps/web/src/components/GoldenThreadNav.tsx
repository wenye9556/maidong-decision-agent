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
      conclusions.when = "建议现在买";
    }
    if (ev.event_type === "authorization_granted") {
      conclusions.auth = "L2 已授权";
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
    <nav className="flex h-11 items-stretch border-b border-[#141f2e] px-6" aria-label="决策金线">
      {STEPS.map((step, i) => {
        const isCurrent = i === currentIdx;
        const isDone = i < currentIdx || conclusions[step.key] !== undefined;
        const conclusion = conclusions[step.key];
        return (
          <button
            key={step.key}
            onClick={() => setStage(step.key)}
            className={`focus-ring flex flex-1 items-center justify-center gap-2 border-b-2 text-sm transition-colors ${
              isCurrent
                ? "border-[#72e4cd] text-[#72e4cd]"
                : isDone
                  ? "border-transparent text-[#b8c4d4]"
                  : "border-transparent text-[#8d9bad]"
            }`}
          >
            <span className="text-xs opacity-60">{["①", "②", "③", "④"][i]}</span>
            <span>{step.label}</span>
            {conclusion && (
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] ${
                  isCurrent ? "bg-[#72e4cd] text-[#07120f]" : "bg-[#141f2e] text-[#b8c4d4]"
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

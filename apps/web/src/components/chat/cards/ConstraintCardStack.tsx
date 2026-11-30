"use client";

import { useDecisionStore } from "@/lib/store";

/** 约束卡堆（对话内嵌版）：紧凑，点开看来源 */
export default function ConstraintCardStack() {
  const cards = useDecisionStore((s) => s.constraintCards);
  if (!cards.length) return null;
  return (
    <div className="ml-1 flex max-w-[92%] flex-wrap gap-1.5">
      {cards.map((card) => (
        <span
          key={card.id}
          title={card.evidence_quote ? `来源：${card.evidence_quote}` : "来源：示例档案"}
          className="glass inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] text-[var(--color-text-secondary)]"
        >
          {card.sensitive && <span className="inline-block h-1.5 w-1.5 rounded-full bg-[var(--color-state-unknown)]" title="敏感·仅本地" />}
          <span className="text-[var(--color-text-muted)]">{card.label}</span>
          <span className="font-medium text-[var(--color-text-primary)]">{String(card.value)}</span>
        </span>
      ))}
    </div>
  );
}

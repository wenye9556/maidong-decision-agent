"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";
import { IconShirt, IconBandage, IconSock, IconShoe } from "@/components/icons";

/** 衣橱卡（对话内嵌版）：装备清单+胎纹+反向分支开关 */
export default function WardrobeCard() {
  const gapSummary = useDecisionStore((s) => s.gapSummary);
  const decisionId = useDecisionStore((s) => s.decisionId);
  const connect = useDecisionStore((s) => s.connect);
  const reset = useDecisionStore((s) => s.reset);
  const [tread, setTread] = useState(15);
  const [busy, setBusy] = useState(false);
  const noBuy = gapSummary?.includes("不建议买");

  const flip = async () => {
    if (!decisionId || busy) return;
    const next = tread === 15 ? 80 : 15;
    setBusy(true);
    try {
      const response = await fetch(`/api/decisions/${decisionId}/constraints`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ patch: { wardrobe_tread_override: next } }),
      });
      const data = await response.json();
      if (data.decision_id) {
        setTread(next);
        reset();
        connect(data.decision_id);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="glass ml-1 max-w-[92%] rounded-2xl p-3">
      <div className="mb-2 flex items-center gap-3 text-[var(--color-state-info)]">
        <span className="flex items-center gap-1 text-[11px]"><IconShirt size={14} /> ×2</span>
        <span className="flex items-center gap-1 text-[11px]"><IconBandage size={14} /> ×1</span>
        <span className="flex items-center gap-1 text-[11px]"><IconSock size={14} /> ×3</span>
        <span className="flex items-center gap-1 text-[11px]"><IconShoe size={14} /> ×1</span>
      </div>
      <div className="flex items-center gap-2.5 text-[11px] text-[var(--color-text-muted)]">
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[var(--color-bg-subtle)]">
          <div
            className="h-full rounded-full transition-[width] duration-500"
            style={{ width: `${tread}%`, background: tread >= 60 ? "var(--color-state-success)" : "var(--color-state-danger)" }}
          />
        </div>
        <span>旧鞋胎纹 {tread}%</span>
        <button
          onClick={flip}
          disabled={busy}
          className="focus-ring ml-auto shrink-0 rounded-full border border-[var(--color-state-info)] px-2 py-0.5 text-[10px] text-[var(--color-state-info)] transition-colors hover:bg-[var(--color-state-info)] hover:text-[var(--color-text-onaccent)] disabled:opacity-40"
        >
          {busy ? "重算中…" : tread === 15 ? "试试：胎纹健康" : "恢复：磨损严重"}
        </button>
      </div>
      {noBuy && (
        <div className="mt-2 rounded-lg bg-[var(--color-state-success)]/10 px-2.5 py-1.5 text-[11px] text-[var(--color-state-success)]">
          没有佣金驱动的助手才敢说这句话
        </div>
      )}
    </div>
  );
}

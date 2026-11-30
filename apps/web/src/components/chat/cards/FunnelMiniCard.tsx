"use client";

import { motion } from "framer-motion";
import { useDecisionStore } from "@/lib/store";
import type { SSEEventEnvelope } from "@/types/contracts";

const GATE_ORDER = ["G1", "G2", "G3", "G4"];
const GATE_LABELS: Record<string, string> = {
  G1: "场地",
  G2: "尺码/物流",
  G3: "预算",
  G4: "保护性",
};

/** 对话内嵌漏斗卡：28→…逐层收缩，随闸门事件实时生长。
 *  用户不需要离开对话就能看见"多少双在什么关口倒下"——思考过程可视化的一部分。 */
export default function FunnelMiniCard({ event }: { event: SSEEventEnvelope }) {
  const gateEvents = useDecisionStore((s) => s.gateEvents);
  const payload = event.payload as {
    gate?: string;
    before?: number;
    after?: number;
    total?: number;
    eliminated?: { product_id: string; reasons: string[] }[];
  };

  const total = payload.total ?? payload.before ?? 28;
  // 截至当前闸门的层层计数
  const seenGates = GATE_ORDER.filter((g) => gateEvents.some((e) => (e.payload as { gate?: string }).gate === g));
  const rows: { gate: string; before: number; after: number; eliminated: { product_id: string; reasons: string[] }[] }[] = [];
  for (const g of seenGates) {
    const ev = gateEvents.find((e) => (e.payload as { gate?: string }).gate === g);
    if (!ev) continue;
    const p = ev.payload as { before?: number; after?: number; eliminated?: { product_id: string; reasons: string[] }[] };
    if (typeof p.before === "number" && typeof p.after === "number") {
      rows.push({ gate: g, before: p.before, after: p.after, eliminated: p.eliminated ?? [] });
    }
  }
  if (!rows.length && typeof payload.before === "number") {
    rows.push({ gate: payload.gate ?? "G1", before: payload.before, after: payload.after ?? payload.before, eliminated: payload.eliminated ?? [] });
  }

  return (
    <div className="ml-1 flex w-full max-w-[92%] flex-col gap-1.5 rounded-2xl rounded-tl-sm bg-[var(--color-surface-raised)] px-3.5 py-2.5">
      <div className="flex items-center justify-between text-[11px] text-[var(--color-text-muted)]">
        <span>候选收缩实况</span>
        <span>{total} 双入场</span>
      </div>
      {rows.map((row) => {
        const pct = Math.max(4, Math.round((row.after / total) * 100));
        const dying = row.before - row.after;
        return (
          <div key={row.gate} className="flex flex-col gap-0.5">
            <div className="flex items-center gap-2">
              <span className="w-16 shrink-0 text-[10px] text-[var(--color-text-muted)]">{GATE_LABELS[row.gate]}</span>
              <div className="flex h-4 flex-1 items-center overflow-hidden rounded bg-[var(--color-bg-subtle)]">
                <motion.div
                  initial={{ width: `${Math.max(4, Math.round((row.before / total) * 100))}%` }}
                  animate={{ width: `${pct}%` }}
                  transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
                  className="h-full rounded bg-gradient-to-r from-[var(--color-accent-primary)]/70 to-[var(--color-accent-primary)]/40"
                />
              </div>
              <span className="w-14 shrink-0 text-right text-[10px] font-medium text-[var(--color-text-primary)]">
                {row.before}→{row.after}
              </span>
            </div>
            {dying > 0 && row.eliminated.length > 0 && (
              <div className="ml-[4.5rem] text-[10px] leading-4 text-[var(--color-text-muted)]">
                {row.eliminated.slice(0, 1).map((e) => `✕ ${e.reasons[0] ?? e.product_id}`).join("")}
                {row.eliminated.length > 1 && ` 等 ${dying} 双`}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

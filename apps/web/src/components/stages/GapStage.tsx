"use client";

import { useDecisionStore } from "@/lib/store";

type Gap = {
  status: "purchase_needed" | "no_purchase_needed" | "needs_info" | "defer_purchase";
  summary: string;
  owned?: Record<string, number>;
  shoe_condition?: { tread_pct?: number | null; wearing_feel?: string | null } | null;
};

const EQUIPMENT = [
  { key: "jersey", label: "球衣", path: "M8 5 5 7 3 13l4 2 1-3v9h8v-9l1 3 4-2-2-6-3-2-3 2h-2L8 5Z" },
  { key: "ankle_brace", label: "护踝", path: "M9 3h6l-1 7 3 5-2 6H8l2-6-3-5 2-7Z" },
  { key: "socks", label: "球袜", path: "M8 3h8l-1 9 3 4-3 5H8l3-6-3-3V3Z" },
  { key: "basketball_shoes", label: "旧实战鞋", path: "M3 15c5 1 7-5 8-9l3 2-1 5 7 3 1 4H3v-5Z" },
];

function EquipmentIcon({ path }: { path: string }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" className="h-6 w-6 fill-none stroke-current stroke-[1.5]"><path d={path} strokeLinecap="round" strokeLinejoin="round" /></svg>;
}

export default function GapStage() {
  const released = useDecisionStore((state) => state.released);
  const event = released.find((item) => item.event_type === "wardrobe_matched");
  const gap = event ? (event.payload as { gap?: Gap }).gap : null;
  const tread = gap?.shoe_condition?.tread_pct;
  const noBuy = gap?.status === "no_purchase_needed" || gap?.status === "defer_purchase";
  const needsInfo = gap?.status === "needs_info";
  const accent = needsInfo ? "var(--color-state-unknown)" : noBuy ? "var(--color-state-success)" : "var(--color-state-warning)";
  const verdict = needsInfo ? "信息不足" : gap?.status === "defer_purchase" ? "本场先不买" : noBuy ? "不建议买" : "有缺口";

  return (
    <div className="flex flex-col gap-4">
      <div>
        <div className="text-xs font-medium text-[var(--color-accent-primary)]">01 / WARDROBE GAP</div>
        <h2 className="mt-1 text-xl font-semibold">先判断该不该买</h2>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {EQUIPMENT.map((item) => (
          <div key={item.key} className="glass rounded-xl p-3 text-center text-[var(--color-state-info)]">
            <div className="flex justify-center"><EquipmentIcon path={item.path} /></div>
            <div className="mt-1 text-xs text-[var(--color-text-muted)]">{item.label}</div>
            <div className="text-sm text-[var(--color-state-success)]">×{gap?.owned?.[item.key] ?? "—"}</div>
          </div>
        ))}
      </div>

      {gap ? (
        <section className="glass rounded-2xl border-l-2 p-5" style={{ borderColor: accent }} aria-live="polite">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <span className="rounded-full px-2.5 py-1 text-xs font-semibold text-[var(--color-text-onaccent)]" style={{ background: accent }}>{verdict}</span>
            <span className="text-xs text-[var(--color-text-muted)]">衣橱证据先于商品推荐</span>
          </div>
          <p className="text-[15px] leading-7 text-[var(--color-text-primary)]">{gap.summary}</p>
          {typeof tread === "number" && (
            <div className="mt-4">
              <div className="flex items-center gap-3 text-xs text-[var(--color-text-secondary)]">
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-[var(--color-surface-raised)]">
                  <div className="h-full rounded-full transition-[width] duration-500" style={{ width: `${tread}%`, background: tread >= 60 ? "var(--color-state-success)" : "var(--color-state-danger)" }} />
                </div>
                <span>胎纹剩余 {tread}%（健康 ≥60%）</span>
              </div>
            </div>
          )}
          <p className="mt-4 text-xs leading-5 text-[var(--color-text-muted)]">
            {needsInfo ? "缺少证据时停在追问，不把未知默认成购买理由。" : noBuy ? "决策在衣橱阶段终止，商品漏斗没有启动。" : "缺口确认后才允许系统进入商品候选评估。"}
          </p>
        </section>
      ) : (
        <div className="glass grid min-h-40 place-items-center rounded-2xl p-5 text-sm text-[var(--color-text-muted)]">
          <div className="text-center"><div className="mb-2 h-2 w-40 animate-pulse rounded bg-[var(--color-surface-raised)]" />等待衣橱比对结果…（按 → 推进）</div>
        </div>
      )}
    </div>
  );
}

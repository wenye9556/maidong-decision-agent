"use client";

import { useDecisionStore } from "@/lib/store";
import dynamic from "next/dynamic";
import ShoeImage, { useShoeManifest } from "@/components/ShoeImage";
import { EvidenceBadgeList } from "@/components/EvidenceBadge";

const Funnel3D = dynamic(() => import("@/components/three/Funnel3D"), {
  ssr: false,
  loading: () => (
    <div className="flex h-72 items-center justify-center rounded-xl bg-[var(--color-bg-subtle)] text-xs text-[var(--color-text-muted)]">
      3D 加载中…
    </div>
  ),
});

const GATE_LABELS: Record<string, string> = {
  G1: "能不能打水泥地",
  G2: "有没有你的码",
  G3: "超没超预算",
  G4: "护得住脚踝吗",
};

export default function FunnelStage() {
  const gateEvents = useDecisionStore((s) => s.gateEvents);
  const counts = useDecisionStore((s) => s.funnelCounts);
  const released = useDecisionStore((s) => s.released);
  const shoeManifest = useShoeManifest();
  const starIds = released
    .filter((event) => event.event_type === "candidate_rejected")
    .map((event) => (event.payload as { rejection?: { preference_bonus_shown?: number | null; catalog_index?: number } }).rejection)
    .filter((rejection) => (rejection?.preference_bonus_shown ?? 0) > 0 && typeof rejection?.catalog_index === "number")
    .map((rejection) => rejection!.catalog_index!);
  const total = counts[0] ?? 28;
  const displayCounts = counts.length >= 5 ? counts : [total, total, total, total, total];

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-xl font-semibold">第二步：{total} 双全矩阵过滤</h2>

      <Funnel3D counts={displayCounts} starIds={starIds} />

      <div className="grid grid-cols-2 gap-2">
        {gateEvents.map((ev) => {
          const p = ev.payload as {
            gate: string;
            before: number;
            after: number;
            eliminated: { product_id: string; reasons: string[] }[];
          };
          return (
            <div key={p.gate} className="glass rounded-xl p-3">
              <div className="flex items-center justify-between">
                <span className="text-xs text-[var(--color-text-muted)]">
                  {p.gate} · {GATE_LABELS[p.gate]}
                </span>
                <span className="text-sm font-semibold text-[var(--color-accent-primary)]">
                  {p.before} → {p.after}
                </span>
              </div>
              <div className="mt-2 flex flex-col gap-1">
                {p.eliminated.slice(0, 3).map((e) => (
                  <div key={e.product_id} className="flex items-start gap-1.5 text-[11px]">
                    <span className="mt-0.5 inline-block h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--color-state-danger)]" />
                    <span className="text-[var(--color-text-secondary)]">
                      <span className="text-[var(--color-text-primary)]">{e.product_id}</span>
                      {e.reasons[0] ? `：${e.reasons[0]}` : ""}
                    </span>
                  </div>
                ))}
                {p.eliminated.length > 3 && (
                  <span className="text-[10px] text-[var(--color-text-muted)]">另 {p.eliminated.length - 3} 双淘汰…</span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-2 gap-2">
        {released
          .filter((e) => e.event_type === "candidate_rejected")
          .map((ev) => {
            const r = (ev.payload as { rejection?: {
              product_name?: string;
              headline?: string;
              failed_gate?: string;
              preference_bonus_shown?: number | null;
               rejection_reasons?: { reason: string; evidence_ids: string[] }[];

              price_note?: number | null;
            } }).rejection;
            if (!r) return null;
            const isStar = (r.preference_bonus_shown ?? 0) > 0;
            const pid = productIdOfRejection(r);
            return (
              <div
                key={r.product_name}
                className={`glass overflow-hidden rounded-xl border-l-2 ${isStar ? "border-[var(--color-state-star)]" : "border-[var(--color-state-danger)]"}`}
              >
                {pid && (
                  <ShoeImage
                    manifest={shoeManifest}
                    productId={pid}
                    alt={`${r.product_name} 商品图（快照）`}
                    className="h-20 w-full"
                    rounded="rounded-none"
                  />
                )}
                <div className="p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-semibold text-[var(--color-text-primary)]">{r.product_name}</span>
                  <span className="shrink-0 rounded bg-[var(--color-state-danger)]/15 px-1.5 py-0.5 text-[10px] text-[var(--color-state-danger)]">
                    {GATE_LABELS[r.failed_gate ?? ""] ?? r.failed_gate} · 出局
                  </span>
                </div>
                {r.headline && (
                  <div className="mt-0.5 text-[10px] text-[var(--color-text-muted)]">{r.headline}</div>
                )}
                {isStar && (
                  <div className="mt-1 flex items-center gap-1 text-[11px] text-[var(--color-state-star)]">
                    <span>★ 偏好 +{r.preference_bonus_shown} 分</span>
                    <span className="text-[var(--color-text-muted)]">加成永远展示，硬闸一票否决</span>
                  </div>
                )}
                <div className="mt-1.5 flex flex-col gap-0.5">
                  {(r.rejection_reasons ?? []).slice(0, 2).map((rr, i) => (
                    <div key={i} className="text-[11px] leading-5 text-[var(--color-text-secondary)]">· {rr.reason}<span className="ml-1 inline-flex align-middle"><EvidenceBadgeList ids={rr.evidence_ids} /></span></div>
                  ))}
                </div>
                {r.price_note != null && (
                  <div className="mt-1 text-[10px] text-[var(--color-text-muted)]">最优到手 ¥{r.price_note}</div>
                )}
                </div>
              </div>
            );
          })}
      </div>
    </div>
  );
}

/** 拒绝卡 product_id 解析（payload 里有就用，没有则按名字关键词回退） */
function productIdOfRejection(r: { product_name?: string; product_id?: string }): string | null {
  if (r.product_id) return r.product_id;
  const name = (r.product_name ?? "").toLowerCase();
  if (name.includes("lebron 23")) return "p-lbj23";
  if (name.includes("gt cut")) return "p-gtcut4";
  if (name.includes("why not")) return "p-wnz6";
  if (name.includes("witness")) return "p-witness8";
  return null;
}


"use client";

import { useDecisionStore } from "@/lib/store";
import dynamic from "next/dynamic";

const Funnel3D = dynamic(() => import("@/components/three/Funnel3D"), {
  ssr: false,
  loading: () => <FunnelFallback />,
});

const GATE_LABELS: Record<string, string> = {
  G1: "场地/场景",
  G2: "尺码/库存/物流",
  G3: "预算硬闸",
  G4: "稳定/护踝/耐磨",
};

function FunnelFallback() {
  const counts = useDecisionStore((s) => s.funnelCounts);
  return (
    <div className="flex h-64 items-center justify-center gap-6 rounded-xl bg-[#0b111b]">
      {(counts.length ? counts : [28]).map((n, i) => (
        <div key={i} className="flex flex-col items-center">
          <div
            className="flex items-center justify-center rounded-full border border-[#72e4cd]/40"
            style={{ width: 90 - i * 12, height: 90 - i * 12 }}
          >
            <span className="text-2xl font-bold text-[#72e4cd]">{n}</span>
          </div>
          <span className="mt-1 text-[10px] text-[#8d9bad]">{["全部", "G1", "G2", "G3", "G4"][i] ?? ""}</span>
        </div>
      ))}
    </div>
  );
}

export default function FunnelStage() {
  const gateEvents = useDecisionStore((s) => s.gateEvents);
  const counts = useDecisionStore((s) => s.funnelCounts);

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-xl font-semibold">第二步：28 双全矩阵过滤</h2>

      <Funnel3D />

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
                <span className="text-xs text-[#8d9bad]">
                  {p.gate} · {GATE_LABELS[p.gate]}
                </span>
                <span className="text-sm font-semibold text-[#72e4cd]">
                  {p.before} → {p.after}
                </span>
              </div>
              <div className="mt-2 flex flex-col gap-1">
                {p.eliminated.slice(0, 3).map((e) => (
                  <div key={e.product_id} className="flex items-start gap-1.5 text-[11px]">
                    <span className="mt-0.5 inline-block h-1.5 w-1.5 shrink-0 rounded-full bg-[#ff8e98]" />
                    <span className="text-[#b8c4d4]">
                      <span className="text-[#f2f6fb]">{e.product_id}</span>
                      {e.reasons[0] ? `：${e.reasons[0]}` : ""}
                    </span>
                  </div>
                ))}
                {p.eliminated.length > 3 && (
                  <span className="text-[10px] text-[#8d9bad]">另 {p.eliminated.length - 3} 双淘汰…</span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {counts.length >= 5 && (
        <div className="glass rounded-xl border-l-2 border-[#c5a8ff] p-3 text-xs leading-5 text-[#b8c4d4]">
          <span className="text-[#c5a8ff]">球星时刻：</span>
          ¥999 内线球星正代获得 +10 分偏好加成——加成永远展示，但硬闸一票否决。
          喜欢可以加 10 分，加分别想越过预算和适配红线。
        </div>
      )}
    </div>
  );
}

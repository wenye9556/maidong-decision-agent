"use client";

import { useDecisionStore } from "@/lib/store";

export default function GapStage() {
  const released = useDecisionStore((s) => s.released);
  const wardrobeEvent = released.find((e) => e.event_type === "wardrobe_matched");
  const gap = wardrobeEvent ? (wardrobeEvent.payload as { gap?: Record<string, unknown> }).gap : null;

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-xl font-semibold">第一步：先判断该不该买</h2>

      <div className="grid grid-cols-4 gap-3">
        {[
          { label: "球衣", count: 2, icon: "🎽" },
          { label: "护踝", count: 1, icon: "🦵" },
          { label: "球袜", count: 3, icon: "🧦" },
          { label: "旧实战鞋", count: 1, icon: "👟" },
        ].map((item) => (
          <div key={item.label} className="glass rounded-xl p-3 text-center">
            <div className="text-xl">{item.icon}</div>
            <div className="mt-1 text-xs text-[#8d9bad]">{item.label}</div>
            <div className="text-sm text-[#65d6a4]">×{item.count}</div>
          </div>
        ))}
      </div>

      {gap ? (
        gap.status === "no_purchase_needed" ? (
          <div className="glass rounded-2xl border-l-2 border-[#65d6a4] p-5">
            <div className="mb-2 flex items-center gap-2">
              <span className="rounded-full bg-[#65d6a4] px-2.5 py-0.5 text-xs font-semibold text-[#07120f]">
                不建议买
              </span>
              <span className="text-xs text-[#8d9bad]">保留预算 · 激励一致的直接证据</span>
            </div>
            <p className="text-sm leading-6 text-[#f2f6fb]">{String(gap.summary ?? "")}</p>
            <div className="mt-3 flex items-center gap-3 text-xs text-[#8d9bad]">
              <div className="h-2 flex-1 overflow-hidden rounded-full bg-[#141f2e]">
                <div className="h-full w-[80%] rounded-full bg-[#65d6a4]" />
              </div>
              <span>胎纹剩余 80%（健康 ≥60%）</span>
            </div>
            <p className="mt-3 text-xs leading-5 text-[#8d9bad]">
              没有佣金驱动的助手才敢说「不买」——决策在衣橱比对阶段终止，不进入商品漏斗。
            </p>
          </div>
        ) : (
          <div className="glass rounded-2xl border-l-2 border-[#f5c66d] p-5">
            <div className="mb-2 flex items-center gap-2">
              <span className="rounded-full bg-[#f5c66d] px-2.5 py-0.5 text-xs font-semibold text-[#07120f]">
                有缺口
              </span>
              <span className="text-xs text-[#8d9bad]">证据：旧鞋外底胎纹 15%</span>
            </div>
            <p className="text-sm leading-6 text-[#f2f6fb]">{String(gap.summary ?? "")}</p>
            <div className="mt-3 flex items-center gap-3 text-xs text-[#8d9bad]">
              <div className="h-2 flex-1 overflow-hidden rounded-full bg-[#141f2e]">
                <div className="h-full w-[15%] rounded-full bg-[#ff8e98]" />
              </div>
              <span>胎纹剩余 15%（健康 ≥60%）</span>
            </div>
            <p className="mt-3 text-xs leading-5 text-[#8d9bad]">
              外底磨平在灰尘水泥地上的抓地衰减是真实风险——缺口确认后才允许系统推荐商品。
            </p>
          </div>
        )
      ) : (
        <div className="glass rounded-2xl p-5 text-sm text-[#8d9bad]">
          等待衣橱比对结果…（演讲者按 → 推进）
        </div>
      )}
    </div>
  );
}

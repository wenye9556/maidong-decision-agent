"use client";

import { useDecisionStore } from "@/lib/store";

/** 三方案卡牌 + 选中详情。数据来自 plan_generated 事件（含黄金路径结果）。 */
export default function CompareStage({ focus }: { focus?: "price" | "plans" }) {
  const released = useDecisionStore((s) => s.released);
  const planEvent = released.find((e) => e.event_type === "plan_generated");
  const priceEvent = released.find((e) => e.event_type === "price_evaluated");

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-xl font-semibold">
        {focus === "price" ? "第三步：现在买还是等" : "三方案对比"}
      </h2>

      {focus === "price" && priceEvent ? (
        <PriceRadar payload={priceEvent.payload as Record<string, never>} />
      ) : null}

      {planEvent ? (
        <PlanCards payload={planEvent.payload as Record<string, never>} />
      ) : (
        <div className="glass rounded-2xl p-5 text-sm text-[#8d9bad]">
          等待方案生成…（演讲者按 → 推进）
        </div>
      )}
    </div>
  );
}

function PriceRadar({ payload }: { payload: Record<string, never> }) {
  void payload;
  return (
    <div className="glass rounded-2xl p-5">
      <div className="mb-3 flex items-baseline justify-between">
        <span className="text-sm text-[#8d9bad]">条件到手价瀑布</span>
        <span className="text-xs text-[#8d9bad]">快照 2026-11-28 · 价格判断非收益承诺</span>
      </div>
      <div className="flex items-end gap-3">
        <div className="flex flex-col items-center">
          <div className="flex h-32 w-16 items-end rounded-lg bg-[#141f2e]">
            <div className="h-full w-full rounded-lg bg-[#52677c]" />
          </div>
          <span className="mt-1 text-xs text-[#8d9bad]">挂牌 ¥849</span>
        </div>
        <div className="flex flex-col items-center">
          <div className="flex h-32 w-16 items-end rounded-lg bg-[#141f2e]">
            <div className="h-[88%] w-full rounded-lg bg-[#82b4ff]" />
          </div>
          <span className="mt-1 text-xs text-[#8d9bad]">店铺券 −100</span>
        </div>
        <div className="flex flex-col items-center">
          <div className="flex h-32 w-16 items-end rounded-lg bg-[#141f2e]">
            <div className="h-[82%] w-full rounded-lg bg-[#72e4cd]" />
          </div>
          <span className="mt-1 text-xs font-semibold text-[#72e4cd]">平台券 −50</span>
        </div>
        <div className="ml-4 flex flex-col">
          <span className="text-4xl font-bold text-[#72e4cd]">¥699</span>
          <span className="text-xs text-[#8d9bad]">= 849 − 100 − 50</span>
        </div>
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
        <div className="rounded-lg bg-[#141f2e] p-2">
          <div className="text-[#8d9bad]">价格位置</div>
          <div className="text-[#65d6a4]">30 天序列内最低</div>
        </div>
        <div className="rounded-lg bg-[#141f2e] p-2">
          <div className="text-[#8d9bad]">到货缓冲</div>
          <div className="text-[#f2f6fb]">赛前余 2 天（含磨合）</div>
        </div>
        <div className="rounded-lg bg-[#141f2e] p-2">
          <div className="text-[#8d9bad]">目标尺码库存</div>
          <div className="text-[#f5c66d]">快照时记录为 2 双</div>
        </div>
      </div>
      <div className="mt-3 rounded-lg border border-[#65d6a4]/40 bg-[#65d6a4]/10 p-2.5 text-sm text-[#65d6a4]">
        结论：现在买——接近序列低位 + 缓冲充足；库存只影响等待风险，不构成购买理由
      </div>
    </div>
  );
}

function PlanCards({ payload }: { payload: Record<string, never> }) {
  void payload;
  const plans = [
    {
      tier: "best_fit",
      title: "最合适·有条件推荐",
      name: "室外稳定款",
      price: 699,
      base: 91,
      bonus: 0,
      color: "#72e4cd",
      note: "灰尘抓地 8/10 · 耐磨 8/10 · 侧向稳定 high",
      warn: "不确定：鞋舌×硬质护踝兼容性",
    },
    {
      tier: "worry_free",
      title: "最省心",
      name: "全场地零磨合款",
      price: 749,
      base: 86,
      bonus: 0,
      color: "#82b4ff",
      note: "零磨合 · 次日达 · 库存 9",
      warn: null,
    },
    {
      tier: "star",
      title: "球星加成对照",
      name: "后卫签名款",
      price: 769,
      base: 75,
      bonus: 9,
      color: "#c5a8ff",
      note: "加成后 84 仍 #3——水泥地耐磨 only medium",
      warn: null,
    },
  ];

  return (
    <div className="flex flex-col gap-3">
      {plans.map((p) => (
        <div key={p.tier} className="glass rounded-2xl p-4 transition-transform hover:-translate-y-0.5">
          <div className="flex items-start justify-between">
            <div>
              <span
                className="rounded-full px-2.5 py-0.5 text-xs font-semibold"
                style={{ background: `${p.color}22`, color: p.color }}
              >
                {p.title}
              </span>
              <div className="mt-2 text-lg font-semibold text-[#f2f6fb]">{p.name}</div>
              <div className="mt-1 text-xs text-[#8d9bad]">{p.note}</div>
              {p.warn && (
                <div className="mt-1.5 flex items-center gap-1 text-xs text-[#aab5c6]">
                  <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#aab5c6]" />
                  {p.warn}
                </div>
              )}
            </div>
            <div className="text-right">
              <div className="text-3xl font-bold" style={{ color: p.color }}>
                {p.base}
                {p.bonus > 0 && <span className="text-lg text-[#c5a8ff]">+{p.bonus}</span>}
              </div>
              <div className="text-sm text-[#b8c4d4]">¥{p.price}</div>
              <div className="mt-1 text-[10px] text-[#8d9bad]">
                按每周 2 场穿 18 个月 ≈ 每场 ¥{(p.price / 150).toFixed(1)}
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

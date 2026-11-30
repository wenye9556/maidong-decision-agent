"use client";

import { useDecisionStore } from "@/lib/store";

/** 价格卡（对话内嵌版）：到手价+三个判断输入，紧凑一句话 */
export default function PriceCard() {
  const released = useDecisionStore((s) => s.released);
  const priceEvent = released.find((e) => e.event_type === "price_evaluated");
  if (!priceEvent) return null;
  const pq = (priceEvent.payload as { price_quote?: {
    final_price: number;
    list_price: number;
    coupon_breakdown: { label: string; amount: number }[];
    timing_inputs: { price_position: string; arrival_buffer_days: number; stock_at_snapshot: number };
    timing_advice: string;
  } }).price_quote;
  if (!pq) return null;

  return (
    <div className="glass ml-1 max-w-[92%] rounded-2xl p-3">
      <div className="flex items-baseline gap-2">
        <span className="text-2xl font-bold text-[#72e4cd]">¥{pq.final_price}</span>
        <span className="text-[11px] text-[#8d9bad] line-through">¥{pq.list_price}</span>
        {pq.coupon_breakdown.length > 0 && (
          <span className="rounded bg-[#82b4ff]/15 px-1.5 py-0.5 text-[9px] text-[#82b4ff]">
            {pq.coupon_breakdown.map((c) => c.label.replace(/^(天猫|京东|李宁|安踏)*/, "")).join("+")}
          </span>
        )}
      </div>
      <div className="mt-2 grid grid-cols-3 gap-1.5 text-[10px]">
        <div className="rounded bg-[#0b111b] px-1.5 py-1">
          <div className="text-[#52677c]">价格位置</div>
          <div className="text-[#65d6a4]">{pq.timing_inputs.price_position.replace("在该演示序列内", "序列内")}</div>
        </div>
        <div className="rounded bg-[#0b111b] px-1.5 py-1">
          <div className="text-[#52677c]">到货缓冲</div>
          <div className="text-[#f2f6fb]">{pq.timing_inputs.arrival_buffer_days} 天</div>
        </div>
        <div className="rounded bg-[#0b111b] px-1.5 py-1" title="库存只影响等待风险，不构成购买理由">
          <div className="text-[#52677c]">库存</div>
          <div className="text-[#f5c66d]">{pq.timing_inputs.stock_at_snapshot} 双</div>
        </div>
      </div>
    </div>
  );
}

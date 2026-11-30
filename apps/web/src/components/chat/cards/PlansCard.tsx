"use client";

import { useDecisionStore } from "@/lib/store";
import { useShoeManifest } from "@/components/ShoeImage";
import ShoeImage from "@/components/ShoeImage";

/** 三方案卡（对话内嵌版）：横向滑动迷你卡，点击引导到主舞台看详情 */
export default function PlansCard() {
  const released = useDecisionStore((s) => s.released);
  const setStage = useDecisionStore((s) => s.setStage);
  const shoeManifest = useShoeManifest();
  const planEvent = released.find((e) => e.event_type === "plan_generated");
  const plans = (planEvent?.payload as { plans?: { product_id: string; product_name: string; title: string; fit_report: { base_score: number; preference_bonus: number }; price_quote: { final_price: number } }[] })?.plans ?? [];
  if (!plans.length) return null;

  return (
    <div className="ml-1 flex max-w-[92%] gap-2 overflow-x-auto pb-1">
      {plans.map((plan) => (
        <button
          key={plan.product_id}
          onClick={() => setStage("when")}
          className="focus-ring glass w-36 shrink-0 overflow-hidden rounded-xl text-left transition-transform hover:-translate-y-0.5"
        >
          <ShoeImage
            manifest={shoeManifest}
            productId={plan.product_id}
            alt={`${plan.product_name}（快照）`}
            className="h-16 w-full"
            rounded="rounded-none"
            showBadge={false}
          />
          <div className="p-2">
            <div className="truncate text-[11px] font-medium text-[var(--color-text-primary)]">{plan.product_name}</div>
            <div className="mt-0.5 flex items-baseline justify-between">
              <span className="text-sm font-bold text-[var(--color-accent-primary)]">
                {Math.round(plan.fit_report.base_score)}
                {plan.fit_report.preference_bonus > 0 && (
                  <span className="text-[10px] text-[var(--color-state-star)]">+{plan.fit_report.preference_bonus}</span>
                )}
              </span>
              <span className="text-[11px] text-[var(--color-text-secondary)]">¥{plan.price_quote.final_price}</span>
            </div>
            <div className="mt-0.5 text-[9px] text-[var(--color-border-interactive)]">{plan.title} · 点开看详情</div>
          </div>
        </button>
      ))}
    </div>
  );
}

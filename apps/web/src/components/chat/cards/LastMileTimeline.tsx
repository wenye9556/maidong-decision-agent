"use client";

/**
 * 最后一公里时间线：把购买决策展开成到比赛日的陪伴赛程。
 * 这是「陪你完成下单」的视觉形态——不是替你下单，是把每一步该做什么排给你。
 */

const STEPS = [
  { day: "今天·周一", action: "下单", detail: "确认店铺券+平台券都能领再付款", tone: "now" },
  { day: "周三", action: "到货", detail: "当晚带护踝+厚袜，室内地毯试穿 15 分钟", tone: "key" },
  { day: "周四上午", action: "兜底窗口", detail: "不合适就退换——备选方案次日达还来得及", tone: "backup" },
  { day: "周四五", action: "磨合", detail: "训练 1—2 次，重点感受鞋舌压不压护踝", tone: "normal" },
  { day: "周六", action: "比赛日", detail: "上场。打得好记得回来告诉我", tone: "goal" },
];

const TONE_COLORS: Record<string, string> = {
  now: "var(--color-accent-primary)",
  key: "var(--color-state-warning)",
  backup: "var(--color-state-unknown)",
  normal: "var(--color-state-info)",
  goal: "var(--color-state-success)",
};

export default function LastMileTimeline() {
  return (
    <div className="glass ml-1 max-w-[92%] rounded-2xl p-3">
      <div className="mb-2 text-xs font-semibold text-[var(--color-text-primary)]">到周六的陪跑计划</div>
      <div className="flex flex-col">
        {STEPS.map((step, i) => (
          <div key={i} className="flex gap-2.5">
            <div className="flex w-3 flex-col items-center">
              <span
                className="mt-1 inline-block h-2 w-2 shrink-0 rounded-full"
                style={{ background: TONE_COLORS[step.tone], boxShadow: step.tone === "key" ? `0 0 8px ${TONE_COLORS[step.tone]}` : "none" }}
              />
              {i < STEPS.length - 1 && <span className="w-px flex-1 bg-[var(--color-border-interactive)]/40" />}
            </div>
            <div className="pb-2.5">
              <div className="text-[11px] font-medium" style={{ color: TONE_COLORS[step.tone] }}>
                {step.day} · {step.action}
              </div>
              <div className="mt-0.5 text-[10px] leading-4 text-[var(--color-text-muted)]">{step.detail}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

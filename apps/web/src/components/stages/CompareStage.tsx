"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { useDecisionStore } from "@/lib/store";
import { EvidenceBadgeList } from "@/components/EvidenceBadge";
import { CardEnter, RollingNumber } from "@/components/motion";
import ShoeImage, { useShoeManifest } from "@/components/ShoeImage";
import ReviewVideoLink from "@/components/ReviewVideoLink";
import type { SSEEventEnvelope } from "@/types/contracts";

const ShoeStage = dynamic(() => import("@/components/three/ShoeStage"), {
  ssr: false,
  loading: () => <div className="flex h-60 items-center justify-center rounded-xl bg-[var(--color-bg-subtle)] text-xs text-[var(--color-text-muted)]">3D 鞋台加载中…</div>,
});
void ShoeStage; // 保留组件文件供后续结构图解复用；实物图为主视觉（用户决策）

interface Claim {
  statement: string;
  evidence_ids: string[];
  polarity: string;
  claim_type?: string;
}

interface Plan {
  tier_tag: string;
  title: string;
  product_id: string;
  product_name: string;
  colorway?: string;
  colorway_hex?: string[] | null;
  platform?: string;
  fit_report: {
    base_score: number;
    preference_bonus: number;
    ranking_score: number;
    verdict: string;
    verdict_reasons: string[];
    dimensions: Record<string, { status: string; reason?: string }>;
    category_scores?: Record<string, number>;
    coverage?: Record<string, number>;
    review_summary?: {
      blogger_count?: number;
      user_count?: number;
      conflict_pairs?: string[];
      top_positive_themes?: string[];
      top_negative_themes?: string[];
      method_note?: string;
    } | null;
  };
  price_quote: {
    final_price: number;
    list_price: number;
    coupon_breakdown: { label: string; amount: number }[];
    timing_inputs: { price_position: string; arrival_buffer_days: number; stock_at_snapshot: number };
    timing_advice: string;
    timing_reason?: string;
  };
  claims: Claim[];
  cost_per_game_note?: string;
  uncertainty_actions?: string[];
}

const TIER_COLORS: Record<string, string> = {
  best_fit: "var(--color-accent-primary)",
  worry_free: "var(--color-state-info)",
  star_alternative: "var(--color-state-star)",
  value: "var(--color-state-warning)",
};

const TIMING_LABELS: Record<string, string> = {
  BUY_NOW: "建议现在买",
  BUY_IF_CONFIRMED: "确认到货后再买",
  WAIT: "建议等待",
  HOLD_REVIEW: "继续人工核验",
  NO_TIME: "时间不可行",
};

const STATUS_ICON: Record<string, string> = {
  green: "✓",
  yellow: "!",
  red: "×",
  unknown: "?",
};
const STATUS_COLOR: Record<string, string> = {
  green: "var(--color-state-success)",
  yellow: "var(--color-state-warning)",
  red: "var(--color-state-danger)",
  unknown: "var(--color-state-unknown)",
};

export default function CompareStage({ focus }: { focus?: "price" | "plans" }) {
  const released = useDecisionStore((s) => s.released);
  const planEvent = released.find((e) => e.event_type === "plan_generated");
  const priceEvent = released.find((e) => e.event_type === "price_evaluated");
  const reviewEvent = released.find((e) => e.event_type === "reviews_summarized");
  const status = useDecisionStore((s) => s.status);
  const plans = planEvent
    ? ((planEvent.payload as { plans?: Plan[] }).plans ?? [])
    : [];
  const [selected, setSelected] = useState(0);

  const topPlan = priceEvent
    ? plans.find((p) => p.product_id === (priceEvent.payload as { product_id?: string }).product_id) ?? plans[0]
    : plans[0];

  return (
    <div className="flex flex-col gap-4">
      <h2 className="text-xl font-semibold">
        {focus === "price" ? "第三步：现在买还是等" : "三方案对比"}
      </h2>

      {focus === "price" && topPlan ? <PriceRadar plan={topPlan} /> : null}
      {focus === "price" && reviewEvent ? <ReviewConflict event={reviewEvent} /> : null}

      {plans.length > 0 ? (
        <>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {plans.map((p, i) => (
              <PlanCard key={p.product_id} plan={p} selected={i === selected} onClick={() => setSelected(i)} index={i} />
            ))}
          </div>
          {plans[selected] && <PlanDetail plan={plans[selected]} />}
          <FeedbackChips />
        </>
      ) : (
        <div className="glass rounded-2xl p-5 text-sm leading-6 text-[var(--color-text-secondary)]">
          {status === "done" ? "当前约束下没有通过全部硬闸的方案。请调整预算、场地或时效；系统不会为了凑出推荐而放宽硬约束。" : "等待方案生成…（演讲者按 → 推进）"}
        </div>
      )}
    </div>
  );
}

/** 反馈闭环（B21 兑现）：不满意 → chips → 确定性约束重跑 → 新一轮卡牌（审计留痕） */
function FeedbackChips() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const decisionId = useDecisionStore((s) => s.decisionId);
  const connect = useDecisionStore((s) => s.connect);
  const reset = useDecisionStore((s) => s.reset);

  const chips: { key: string; label: string; patch: Record<string, unknown>; note: string }[] = [
    { key: "cheaper", label: "太贵了", patch: { budget: 450 }, note: "预算上限降至 ¥450 重跑" },
    { key: "no_breakin", label: "不想磨合", patch: { max_breakin_sessions: 0 }, note: "只保留零磨合即战力" },
    { key: "no_brace", label: "其实不戴护踝", patch: { brace_required: false }, note: "移除护踝约束重跑（更多鞋型进入候选）" },
    { key: "tighter", label: "明天就要", patch: { shipping_days_max: 1 }, note: "只保留次日达渠道" },
  ];

  const rerun = async (chip: (typeof chips)[number]) => {
    if (!decisionId || busy) return;
    setBusy(chip.key);
    try {
      const res = await fetch(`/api/decisions/${decisionId}/constraints`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ patch: chip.patch }),
      });
      const data = await res.json();
      if (data.decision_id) {
        reset();
        connect(data.decision_id);
      }
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="mt-1">
      {!open ? (
        <button
          onClick={() => setOpen(true)}
          className="focus-ring text-xs text-[var(--color-text-muted)] underline underline-offset-2 transition-colors hover:text-[var(--color-text-secondary)]"
        >
          不满意？
        </button>
      ) : (
        <div className="glass rounded-xl p-3">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs text-[var(--color-text-muted)]">反馈驱动约束重跑（全程审计留痕）</span>
            <button onClick={() => setOpen(false)} className="text-[10px] text-[var(--color-border-interactive)]">
              收起
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {chips.map((chip) => (
              <button
                key={chip.key}
                onClick={() => rerun(chip)}
                disabled={busy !== null}
                title={chip.note}
                className="focus-ring rounded-full border border-[var(--color-border-interactive)] px-3 py-1 text-xs text-[var(--color-text-secondary)] transition-colors hover:border-[var(--color-accent-primary)] hover:text-[var(--color-accent-primary)] disabled:opacity-40"
              >
                {busy === chip.key ? "重算中…" : chip.label}
              </button>
            ))}
          </div>
          <div className="mt-1.5 text-[10px] text-[var(--color-text-muted)]">
            每个反馈都是确定性约束修改——引擎现场重算，不是话术
          </div>
        </div>
      )}
    </div>
  );
}

function ReviewConflict({ event }: { event: SSEEventEnvelope }) {
  const summary = (event.payload as { review_summary?: Plan["fit_report"]["review_summary"] }).review_summary;
  if (!summary) return null;
  return (
    <section className="glass rounded-2xl p-4" aria-labelledby="review-conflict-title">
      <div className="flex items-center justify-between gap-3">
        <h3 id="review-conflict-title" className="text-sm font-semibold">三源证据分层</h3>
        <span className="text-xs text-[var(--color-state-warning)]">模拟测评 {summary.blogger_count ?? 0} · 模拟网友 {summary.user_count ?? 0}</span>
      </div>
      {summary.conflict_pairs && summary.conflict_pairs.length > 0 ? (
        <div className="mt-3 grid gap-2">
          {summary.conflict_pairs.map((pair) => <div key={pair} className="rounded-lg border border-[var(--color-state-warning)]/25 bg-[var(--color-state-warning)]/5 p-2.5 text-xs leading-5 text-[var(--color-text-secondary)]">{pair}</div>)}
        </div>
      ) : <div className="mt-2 text-xs text-[var(--color-text-muted)]">本方案没有检测到预设冲突对，仍保留来源分层。</div>}
      <div className="mt-2 text-[11px] leading-5 text-[var(--color-text-muted)]">{summary.method_note}</div>
    </section>
  );
}

function PriceRadar({ plan }: { plan: Plan }) {
  const pq = plan.price_quote;
  const manifest = useDecisionStore((state) => state.manifest);
  const listPrice = Math.max(1, pq.list_price);
  const listRatio = 1;
  const finalRatio = Math.min(1, Math.max(0, pq.final_price / listPrice));
  const hasCoupons = pq.coupon_breakdown.length > 0;
  const midRatio = hasCoupons
    ? Math.min(1, Math.max(0, (pq.list_price - pq.coupon_breakdown[0].amount) / listPrice))
    : finalRatio;

  return (
    <div className="glass rounded-2xl p-5">
      <div className="mb-3 flex items-baseline justify-between">
        <span className="text-sm text-[var(--color-text-muted)]">条件到手价瀑布 · {plan.product_name}</span>
        <span className="text-xs text-[var(--color-text-muted)]">快照 {manifest?.captured_at ?? "未校验"} · 价格判断非收益承诺</span>
      </div>
      <div className="flex items-end gap-3">
        <div className="flex flex-col items-center">
          <div className="flex h-32 w-16 items-end rounded-lg bg-[var(--color-surface-raised)]">
            <div className="w-full rounded-lg bg-[var(--color-border-interactive)]" style={{ height: `${listRatio * 100}%` }} />
          </div>
          <span className="mt-1 text-xs text-[var(--color-text-muted)]">挂牌 ¥{pq.list_price}</span>
        </div>
        {hasCoupons && (
          <div className="flex flex-col items-center">
            <div className="flex h-32 w-16 items-end rounded-lg bg-[var(--color-surface-raised)]">
              <div className="w-full rounded-lg bg-[var(--color-state-info)]" style={{ height: `${midRatio * 100}%` }} />
            </div>
            <span className="mt-1 text-xs text-[var(--color-text-muted)]">
              {pq.coupon_breakdown[0].label} −{pq.coupon_breakdown[0].amount}
            </span>
          </div>
        )}
        <div className="flex flex-col items-center">
          <div className="flex h-32 w-16 items-end rounded-lg bg-[var(--color-surface-raised)]">
            <div className="w-full rounded-lg bg-[var(--color-accent-primary)]" style={{ height: `${finalRatio * 100}%` }} />
          </div>
          <span className="mt-1 text-xs font-semibold text-[var(--color-accent-primary)]">
            {pq.coupon_breakdown.length > 1 ? `${pq.coupon_breakdown[1].label} −${pq.coupon_breakdown[1].amount}` : "到手价"}
          </span>
        </div>
        <div className="ml-4 flex flex-col">
          <span className="text-4xl font-bold text-[var(--color-accent-primary)]">¥{pq.final_price}</span>
          <span className="text-xs text-[var(--color-text-muted)]">
            {pq.coupon_breakdown.length > 0
              ? `= ${pq.list_price} − ${pq.coupon_breakdown.map((c) => c.amount).join(" − ")}`
              : "无可用券"}
          </span>
        </div>
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
        <div className="rounded-lg bg-[var(--color-surface-raised)] p-2">
          <div className="text-[var(--color-text-muted)]">价格位置</div>
          <div className="text-[var(--color-state-success)]">{pq.timing_inputs.price_position}</div>
        </div>
        <div className="rounded-lg bg-[var(--color-surface-raised)] p-2">
          <div className="text-[var(--color-text-muted)]">到货缓冲</div>
          <div className="text-[var(--color-text-primary)]">赛前余 {pq.timing_inputs.arrival_buffer_days} 天（含磨合）</div>
        </div>
        <div className="rounded-lg bg-[var(--color-surface-raised)] p-2">
          <div className="text-[var(--color-text-muted)]">目标尺码库存</div>
          <div className="text-[var(--color-state-warning)]" title={`快照时记录为 ${pq.timing_inputs.stock_at_snapshot} 双（以平台实时为准）。库存只影响等待风险，不构成购买理由`}>
            库存 {pq.timing_inputs.stock_at_snapshot} 双
          </div>
        </div>
      </div>
      <div className="mt-3 rounded-lg border border-[var(--color-state-success)]/40 bg-[var(--color-state-success)]/10 p-2.5 text-sm leading-6 text-[var(--color-state-success)]">
        <span className="font-semibold">{TIMING_LABELS[pq.timing_advice] ?? pq.timing_advice}</span>：{pq.timing_reason ?? "依据价格位置、到货缓冲与快照库存综合判断"}
      </div>
    </div>
  );
}

function PlanCard({ plan, selected, onClick, index = 0 }: { plan: Plan; selected: boolean; onClick: () => void; index?: number }) {
  const color = TIER_COLORS[plan.tier_tag] ?? "var(--color-accent-primary)";
  const sizing = plan.fit_report.dimensions.sizing;
  const sizingReason = sizing?.reason ?? "适配信息待补充";
  const shoeManifest = useShoeManifest();
  return (
    <CardEnter index={index}>
    <button
      onClick={onClick}
      aria-pressed={selected}
      className={`glass h-full min-h-48 w-full overflow-hidden rounded-2xl text-left transition-transform hover:-translate-y-0.5 ${selected ? "selected-glow" : ""}`}
    >
      <ShoeImage
        manifest={shoeManifest}
        productId={plan.product_id}
        alt={`${plan.product_name} 商品图（快照）`}
        className="h-28 w-full"
        rounded="rounded-t-2xl rounded-none"
      />
      <div className="flex h-full flex-col justify-between gap-3 p-4">
        <div className="min-w-0">
          <span className="rounded-full px-2.5 py-0.5 text-xs font-semibold" style={{ background: `${color}22`, color }}>
            {plan.title}
          </span>
          <div className="mt-2 min-h-12 text-base font-semibold leading-6 text-[var(--color-text-primary)]">{plan.product_name}</div>
          <div className="mt-0.5 text-xs text-[var(--color-text-muted)]">
            {plan.colorway} · {plan.platform}
          </div>
          {plan.fit_report.dimensions.sizing?.status === "unknown" && (
            <div className="mt-1.5 flex items-center gap-1 text-xs text-[var(--color-state-unknown)]">
              <span className="inline-block h-1.5 w-1.5 rounded-full bg-[var(--color-state-unknown)]" />
              不确定：{sizingReason.slice(0, 24)}…
            </div>
          )}
        </div>
        <div className="flex w-full items-end justify-between gap-2 text-right">
          <div className="text-3xl font-bold" style={{ color }}>
            <RollingNumber value={Math.round(plan.fit_report.base_score)} />
            {plan.fit_report.preference_bonus > 0 && (
              <span className="text-lg text-[var(--color-state-star)]">+{plan.fit_report.preference_bonus}</span>
            )}
          </div>
          <div className="text-sm text-[var(--color-text-secondary)]">¥{plan.price_quote.final_price}</div>
          {plan.cost_per_game_note && (
            <div className="mt-1 text-[10px] text-[var(--color-text-muted)]">{plan.cost_per_game_note}</div>
          )}
        </div>
      </div>
    </button>
    </CardEnter>
  );
}

function PlanDetail({ plan }: { plan: Plan }) {
  const dims = plan.fit_report.dimensions;
  const shoeManifest = useShoeManifest();
  const dimLabels: Record<string, string> = {
    traction: "灰尘抓地",
    durability: "外底耐磨",
    stability: "侧向稳定",
    sizing: "尺码护踝",
    stock_logistics: "库存物流",
    breakin: "磨合成本",
  };
  return (
    <div className="glass rounded-2xl p-4">
      <div className="mb-3 flex items-center justify-between">
        <span className="text-sm font-semibold">适配矩阵 · {plan.product_name}</span>
        <span className="text-[10px] text-[var(--color-text-muted)]">绿黄红灰 = 适合/注意/不适合/不确定</span>
      </div>
      <div className="flex flex-col gap-3 lg:flex-row">
        <div className="w-full shrink-0 lg:w-[46%]">
          {/* 实物图替代风格化鞋雕（用户反馈：解剖模型视觉不达标）。
              测评封面已含真实鞋图+使用场景；视频链接见下方卡片。 */}
          <ShoeImage
            manifest={shoeManifest}
            productId={plan.product_id}
            alt={`${plan.product_name} 实物图（快照）`}
            className="aspect-[4/3] w-full"
            rounded="rounded-xl"
            showBadge
          />
          <div className="mt-1 text-[10px] leading-4 text-[var(--color-border-interactive)]">
            图片为快照素材；原图文字不代表本项目实测结论，性能信息以字段级来源标注为准。
          </div>
          <ReviewVideoLink manifest={shoeManifest} productId={plan.product_id} />
        </div>
        <div className="grid flex-1 grid-cols-1 gap-1.5">
          {Object.entries(dims).map(([key, dim]) => (
            <div
              key={key}
              className="flex items-center gap-2 rounded-lg bg-[var(--color-surface-raised)] px-2.5 py-2 text-left"
            >
              <span
                className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-bold"
                style={{ background: `${STATUS_COLOR[dim.status]}22`, color: STATUS_COLOR[dim.status] }}
              >
                {STATUS_ICON[dim.status]}
              </span>
              <div className="min-w-0">
                <div className="text-[10px] text-[var(--color-text-muted)]">{dimLabels[key] ?? key}</div>
                <div className="truncate text-xs text-[var(--color-text-secondary)]">{dim.reason ?? "—"}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <details className="mt-3 rounded-lg bg-[var(--color-bg-subtle)] p-3 text-xs">
        <summary className="cursor-pointer text-[var(--color-state-info)]">查看两级评分与数据覆盖率</summary>
        <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">
          {Object.entries(plan.fit_report.category_scores ?? {}).map(([key, score]) => (
            <div key={key} className="rounded-lg bg-[var(--color-surface-raised)] p-2">
              <div className="text-[var(--color-text-muted)]">{{ price: "价格", performance: "性能", aesthetics: "颜值", reputation: "口碑", fit: "适配" }[key] ?? key}</div>
              <div className="mt-1 text-lg font-semibold text-[var(--color-text-primary)]">{typeof score === "number" ? score.toFixed(1) : "—"}<span className="text-xs text-[var(--color-text-muted)]">/10</span></div>
              <div className="text-[11px] text-[var(--color-state-unknown)]">覆盖 {Math.round((plan.fit_report.coverage?.[key] ?? 0) * 100)}%</div>
            </div>
          ))}
        </div>
        <div className="mt-2 leading-5 text-[var(--color-text-muted)]">基础分 {plan.fit_report.base_score} + 独立偏好 {plan.fit_report.preference_bonus} → 排序分 {plan.fit_report.ranking_score}；偏好不进入颜值，也不能越过硬闸。</div>
      </details>

      <div className="mt-3 flex flex-col gap-1.5">
        {plan.claims.map((c, i) => (
          <div key={i} className="flex items-start gap-2 text-xs leading-5 text-[var(--color-text-secondary)]">
            <span
              className={`mt-1 inline-block h-1.5 w-1.5 shrink-0 rounded-full ${
                c.polarity === "positive" ? "bg-[var(--color-state-success)]" : c.polarity === "uncertain" ? "bg-[var(--color-state-unknown)]" : "bg-[var(--color-state-info)]"
              }`}
            />
            <span className="flex-1">
              {c.statement}
              <span className="ml-1.5 inline-flex align-middle">
                <EvidenceBadgeList ids={c.evidence_ids} />
              </span>
            </span>
          </div>
        ))}
      </div>

      {plan.uncertainty_actions && plan.uncertainty_actions.length > 0 && (
        <div className="mt-3 rounded-lg border border-[var(--color-state-unknown)]/30 bg-[var(--color-state-unknown)]/5 p-3">
          <div className="mb-1 text-xs font-semibold text-[var(--color-state-unknown)]">不确定性的解决路径（排进比赛倒计时）</div>
          {plan.uncertainty_actions.map((a, i) => (
            <div key={i} className="mt-1 text-xs leading-5 text-[var(--color-text-secondary)]">· {a}</div>
          ))}
        </div>
      )}

      {/* 衣橱搭配 swatch（v1.2 P1 兑现）：球衣主色 × 球鞋配色 */}
      <div className="mt-3 flex items-center gap-3 rounded-lg bg-[var(--color-surface-raised)] p-2.5">
        <span className="text-[10px] text-[var(--color-text-muted)]">衣橱搭配</span>
        <div className="flex items-center gap-1">
          <span className="h-4 w-4 rounded-full border border-white/20" style={{ background: "#1a3a6e" }} title="主队服·海军蓝" />
          <span className="h-4 w-4 rounded-full border border-white/20" style={{ background: "#e8e4d8" }} title="客队服·米白" />
        </div>
        <span className="text-[var(--color-border-interactive)]">×</span>
        <div className="flex items-center gap-1">
          {plan.colorway_hex && plan.colorway_hex.length > 0 ? (
            plan.colorway_hex.map((hex, i) => (
              <span key={i} className="h-4 w-4 rounded-full border border-white/20" style={{ background: hex }} />
            ))
          ) : (
            <span className="h-4 w-4 rounded-full border border-white/20 bg-[var(--color-border-interactive)]" />
          )}
        </div>
        <span className="text-[11px] text-[var(--color-state-success)]">用于核验与已有球衣的同色系/对比度搭配</span>
      </div>
    </div>
  );
}

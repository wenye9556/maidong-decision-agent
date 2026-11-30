"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { motion, AnimatePresence } from "framer-motion";
import { useDecisionStore } from "@/lib/store";

/**
 * 档案编辑器抽屉（顶栏胶囊点开）。
 * 评委亲手验证个性化的入口：改完直接驱动约束重跑，推荐跟着变。
 * 字段全部映射到引擎约束域（白名单内）；敏感字段带锁标。
 */

const POSITIONS = [
  { value: "guard", label: "后卫" },
  { value: "wing", label: "锋线" },
  { value: "big", label: "内线" },
  { value: "unknown", label: "不固定" },
];
const WIDTHS = [
  { value: "narrow", label: "窄脚" },
  { value: "normal", label: "正常" },
  { value: "wide", label: "宽脚" },
];

export default function ProfileEditor() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [applied, setApplied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const decisionId = useDecisionStore((s) => s.decisionId);
  const connect = useDecisionStore((s) => s.connect);
  const reset = useDecisionStore((s) => s.reset);

  const [form, setForm] = useState({
    weight_kg: 78,
    base_size: 42.5,
    position: "guard",
    foot_width: "narrow",
    brace_required: true,
  });

  const apply = async () => {
    if (!decisionId) {
      setOpen(false);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`/api/decisions/${decisionId}/constraints`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          patch: {
            weight_kg: form.weight_kg,
            base_size: form.base_size,
            position: form.position,
            foot_width: form.foot_width,
            brace_required: form.brace_required,
          },
        }),
      });
      if (!res.ok) throw new Error("constraint_patch_failed");
      const data = await res.json();
      if (data.decision_id) {
        reset();
        connect(data.decision_id);
        setApplied(true);
        setTimeout(() => setApplied(false), 2400);
      } else {
        setError(data.error ?? "约束重跑未返回新决策，请检查本机 API。");
      }
    } catch {
      setError("约束重跑失败，请检查本机 API 或稍后重试。");
    } finally {
      setBusy(false);
    }
  };

  const numInput =
    "focus-ring w-full rounded-lg border border-[var(--color-border-interactive)] bg-[var(--color-surface-base)] px-2.5 py-1.5 text-sm text-[var(--color-text-primary)]";
  const selCls = numInput;

  // 顶栏 glass-strong 的 backdrop-filter 会创建层叠上下文，
  // 直接把抽屉渲染在里面会被页面上任何根级 z-index 内容遮挡（历史 bug）——
  // 用 portal 挂到 body，彻底脱离父级层叠上下文。
  const [portalTarget, setPortalTarget] = useState<HTMLElement | null>(null);
  useEffect(() => setPortalTarget(document.body), []);

  const drawer = (
    <AnimatePresence>
      {open && (
          <>
            <motion.div
              className="fixed inset-0 z-[90] bg-black/50"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setOpen(false)}
            />
            <motion.aside
              className="glass-strong fixed right-0 top-0 z-[95] flex h-full w-80 flex-col overflow-y-auto p-5"
              initial={{ x: 340 }}
              animate={{ x: 0 }}
              exit={{ x: 340 }}
              transition={{ type: "spring", stiffness: 380, damping: 34 }}
              role="dialog"
              aria-label="个人档案编辑"
            >
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <div className="text-base font-semibold text-[var(--color-text-primary)]">你的档案</div>
                  <div className="mt-0.5 text-[11px] text-[var(--color-text-muted)]">改动直接驱动决策重跑——个性化不是口号</div>
                </div>
                <button onClick={() => setOpen(false)} className="focus-ring rounded-lg border border-[var(--color-border-interactive)] px-2 py-1 text-xs text-[var(--color-text-muted)]">
                  ✕
                </button>
              </div>

              <div className="flex flex-col gap-3.5">
                <label className="block">
                  <span className="mb-1 flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
                    体重（kg）
                    <span className="rounded bg-[var(--color-surface-raised)] px-1 text-[9px] text-[var(--color-state-unknown)]">示例·本机 API</span>
                  </span>
                  <input
                    type="number"
                    min={40}
                    max={150}
                    value={form.weight_kg}
                    onChange={(e) => setForm({ ...form, weight_kg: Number(e.target.value) })}
                    className={numInput}
                  />
                  <span className="mt-0.5 block text-[10px] text-[var(--color-border-interactive)]">影响缓震匹配：大体重需要更高缓震极限</span>
                </label>

                <label className="block">
                  <span className="mb-1 block text-xs text-[var(--color-text-muted)]">球鞋尺码（EU）</span>
                  <input
                    type="number"
                    min={34}
                    max={52}
                    step={0.5}
                    value={form.base_size}
                    onChange={(e) => setForm({ ...form, base_size: Number(e.target.value) })}
                    className={numInput}
                  />
                  <span className="mt-0.5 block text-[10px] text-[var(--color-border-interactive)]">偏窄楦自动按 +0.5 推导</span>
                </label>

                <label className="block">
                  <span className="mb-1 block text-xs text-[var(--color-text-muted)]">位置打法</span>
                  <select value={form.position} onChange={(e) => setForm({ ...form, position: e.target.value })} className={selCls}>
                    {POSITIONS.map((p) => (
                      <option key={p.value} value={p.value}>{p.label}</option>
                    ))}
                  </select>
                </label>

                <label className="block">
                  <span className="mb-1 block text-xs text-[var(--color-text-muted)]">脚型宽度</span>
                  <select value={form.foot_width} onChange={(e) => setForm({ ...form, foot_width: e.target.value })} className={selCls}>
                    {WIDTHS.map((w) => (
                      <option key={w.value} value={w.value}>{w.label}</option>
                    ))}
                  </select>
                </label>

                <label className="flex items-center justify-between rounded-lg bg-[var(--color-surface-raised)] px-3 py-2.5">
                  <span className="text-xs text-[var(--color-text-secondary)]">
                    比赛必戴硬质护踝
                    <span className="ml-1.5 rounded bg-[var(--color-surface-base)] px-1 text-[9px] text-[var(--color-state-unknown)]">关联旧伤</span>
                  </span>
                  <button
                    role="switch"
                    aria-checked={form.brace_required}
                    onClick={() => setForm({ ...form, brace_required: !form.brace_required })}
                    className={`h-5 w-9 rounded-full transition-colors ${form.brace_required ? "bg-[var(--color-accent-primary)]" : "bg-[var(--color-border-interactive)]"}`}
                  >
                    <span className={`block h-4 w-4 translate-x-0.5 rounded-full bg-white transition-transform ${form.brace_required ? "translate-x-[18px]" : ""}`} />
                  </button>
                </label>
              </div>

              <div className="mt-5 flex flex-col gap-2">
                <button
                  onClick={apply}
                  disabled={busy || !decisionId}
                  className="focus-ring rounded-lg bg-[var(--color-accent-primary)] py-2 text-sm font-semibold text-[var(--color-text-onaccent)] transition-transform hover:-translate-y-0.5 disabled:opacity-40"
                >
                  {busy ? "重算中…" : decisionId ? "应用并重跑决策" : "保存（开始决策后生效）"}
                </button>
                {applied && (
                  <div className="rounded-lg border border-[var(--color-state-success)]/40 bg-[var(--color-state-success)]/10 p-2 text-center text-xs text-[var(--color-state-success)]">
                    已按新档案重算——观察漏斗与推荐变化
                  </div>
                )}
                {error && (
                  <div role="alert" className="rounded-lg border border-[var(--color-state-danger)]/40 bg-[var(--color-state-danger)]/10 p-2 text-center text-xs text-[var(--color-state-danger)]">
                    {error}
                  </div>
                )}
                {!decisionId && (
                  <div className="text-center text-[10px] text-[var(--color-text-muted)]">先开始一次决策，编辑才会驱动重跑</div>
                )}
                <div className="mt-1 rounded-lg bg-[var(--color-surface-raised)] p-2.5 text-[10px] leading-4 text-[var(--color-text-muted)]">
                  演示档案（示例数据）。字段会提交到本机 API 参与确定性重算，不发送到第三方；调试与审计输出自动脱敏为 [SENSITIVE:*]。
                </div>
              </div>
            </motion.aside>
          </>
        )}
    </AnimatePresence>
  );

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="focus-ring rounded-full border border-[var(--color-border-interactive)] px-3 py-1 text-[var(--color-text-secondary)] transition-colors hover:border-[var(--color-accent-primary)]"
        aria-label="编辑个人档案"
      >
        示例档案 · {form.base_size}码 · {form.weight_kg}kg · {POSITIONS.find((p) => p.value === form.position)?.label}
      </button>
      {portalTarget ? createPortal(drawer, portalTarget) : null}
    </>
  );
}

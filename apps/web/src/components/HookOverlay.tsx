"use client";

import { useEffect } from "react";
import { motion } from "framer-motion";

/**
 * 开场钩子（消融对比）：同一需求，裸 LLM 的回答 vs 本系统的判决。
 * 文案为录制样本（2026-11-27 开发期录制），仅作对照演示；真实系统输出可能不同。
 * 按任意键/点击关闭进入工作台。
 */

const NAIVE_ANSWER = `下周六比赛的话，强烈推荐你入手 Nike LeBron 23！👑

作为 2025 年度鞋王，它搭载全掌可拆卸 ZoomX 中底 + 碳板 + 皇冠稳定系统，缓震和稳定性都是顶级配置，特别适合有脚踝旧伤的球员。现在正好有五折促销，799 就能拿下你的预算内最强的签名鞋，詹姆斯同款加成满满！

建议尽快下单，赛前还能磨合两场。祝你联赛取得好成绩！🏀`;

const OMISSIONS = [
  { text: "全掌 ZoomX 泡棉外底直接触地——水泥地磨损成本极高", tag: "被省略" },
  { text: "重心高，速度型后卫变向难以驾驭", tag: "被省略" },
  { text: "鞋内空间与硬质护踝冲突——而用户比赛必戴护踝", tag: "致命遗漏" },
  { text: "未核对目标尺码库存与赛前到货时间", tag: "被省略" },
];

export default function HookOverlay({ onDismiss }: { onDismiss: () => void }) {
  // 兜底关闭：任意键（防止点击层在某些合成事件环境下失灵）
  useEffect(() => {
    const close = () => onDismiss();
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onDismiss]);

  return (
    <motion.div
      className="fixed inset-0 z-[100] flex cursor-pointer items-center justify-center bg-[var(--color-canvas)]/97"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0, transition: { duration: 0.3 } }}
      onClick={(e) => {
        e.stopPropagation();
        onDismiss();
      }}
      role="button"
      tabIndex={0}
      aria-label="关闭对比页进入工作台"
    >
      <button
        onClick={(e) => {
          e.stopPropagation();
          onDismiss();
        }}
        className="focus-ring absolute right-6 top-6 z-10 rounded-full border border-[var(--color-border-interactive)] px-4 py-1.5 text-xs text-[var(--color-text-secondary)] transition-colors hover:border-[var(--color-accent-primary)] hover:text-[var(--color-accent-primary)]"
      >
        跳过对比，进入工作台 ✕
      </button>
      <div className="mx-auto grid max-w-5xl grid-cols-2 gap-5 px-8">
        {/* 左：裸 LLM */}
        <motion.div
          initial={{ opacity: 0, x: -24 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.2, duration: 0.5 }}
          className="rounded-2xl border border-[var(--color-state-danger)]/40 bg-[var(--color-surface-raised)] p-5"
        >
          <div className="mb-3 flex items-center justify-between">
            <span className="rounded-full bg-[var(--color-state-danger)]/15 px-3 py-1 text-xs font-semibold text-[var(--color-state-danger)]">
              裸 LLM 的回答
            </span>
            <span className="text-[10px] text-[var(--color-text-muted)]">录制样本 · 仅作对照</span>
          </div>
          <pre className="whitespace-pre-wrap font-sans text-[13px] leading-6 text-[var(--color-text-secondary)]">
            {NAIVE_ANSWER}
          </pre>
          <div className="mt-4 flex flex-col gap-1.5 border-t border-[var(--color-border-interactive)]/40 pt-3">
            {OMISSIONS.map((o) => (
              <div key={o.text} className="flex items-start gap-2 text-[11px] leading-5">
                <span
                  className={`mt-0.5 shrink-0 rounded px-1 py-px text-[9px] font-semibold ${
                    o.tag === "致命遗漏" ? "bg-[var(--color-state-danger)] text-[var(--color-text-onaccent)]" : "bg-[var(--color-state-danger)]/15 text-[var(--color-state-danger)]"
                  }`}
                >
                  {o.tag}
                </span>
                <span className="text-[var(--color-text-muted)]">{o.text}</span>
              </div>
            ))}
          </div>
        </motion.div>

        {/* 右：本系统 */}
        <motion.div
          initial={{ opacity: 0, x: 24 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.45, duration: 0.5 }}
          className="rounded-2xl border border-[var(--color-accent-primary)]/40 bg-[var(--color-bg-subtle)] p-5"
        >
          <div className="mb-3 flex items-center justify-between">
            <span className="rounded-full bg-[var(--color-accent-primary)]/15 px-3 py-1 text-xs font-semibold text-[var(--color-accent-primary)]">
              同一句话 · 本系统
            </span>
            <span className="text-[10px] text-[var(--color-text-muted)]">确定性引擎 · 证据可复验</span>
          </div>
          <div className="flex flex-col gap-3 text-[13px] leading-6 text-[var(--color-text-secondary)]">
            <div className="rounded-xl bg-[var(--color-surface-raised)] p-3">
              <div className="text-xs text-[var(--color-text-muted)]">LeBron 23 · 偏好加成 +13 分（永远展示）</div>
              <div className="mt-1 text-lg font-semibold text-[var(--color-state-danger)]">拒绝</div>
              <div className="mt-1 text-xs leading-5">
                鞋内空间与硬质护踝冲突 · 侧向稳定 medium · 泡棉外底水泥地磨损成本高
              </div>
              <div className="mt-1 text-[10px] text-[var(--color-border-interactive)]">
                不是买不起（¥799 卡预算线）——是不适合
              </div>
            </div>
            <div className="rounded-xl bg-[var(--color-surface-raised)] p-3">
              <div className="text-xs text-[var(--color-text-muted)]">推荐：韦德全城 14 ENCORE</div>
              <div className="mt-1 text-lg font-semibold text-[var(--color-accent-primary)]">¥440 · 有条件推荐</div>
              <div className="mt-1 text-xs leading-5">
                灰尘抓地 9/10 · 耐磨 8/10 · 侧向稳定 high+抗扭 · 2 天到货
                <br />
                <span className="text-[var(--color-state-unknown)]">不确定：鞋舌×护踝兼容性（试穿核验路径已排入倒计时）</span>
              </div>
            </div>
            <div className="text-center text-[15px] font-semibold text-[var(--color-text-primary)]">
              LLM 会讨好你，规则会保护你。
            </div>
          </div>
        </motion.div>
      </div>

      <motion.div
        className="absolute bottom-10 left-1/2 -translate-x-1/2 text-sm text-[var(--color-text-muted)]"
        animate={{ opacity: [0.4, 1, 0.4] }}
        transition={{ repeat: Infinity, duration: 2 }}
      >
        点击任意处进入决策工作台 →
      </motion.div>
    </motion.div>
  );
}

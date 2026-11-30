"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";
import LastMileTimeline from "@/components/chat/cards/LastMileTimeline";

/** 授权卡（对话内嵌版）：陪跑最后一公里清单 + L1/L2 确认 */
export default function AuthCard() {
  const decisionId = useDecisionStore((s) => s.decisionId);
  const [granted, setGranted] = useState(false);
  const [busy, setBusy] = useState(false);

  const authorize = async () => {
    if (!decisionId || busy) return;
    setBusy(true);
    try {
      const res = await fetch(`/api/decisions/${decisionId}/authorize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ level: 2, action: "checklist_generate", detail: "领券与试穿核验清单", confirmed: true }),
      });
      if (res.ok) setGranted(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="glass ml-1 max-w-[92%] rounded-2xl p-3">
      <div className="mb-2 text-xs font-semibold text-[var(--color-text-primary)]">陪你走完最后一公里</div>
      <LastMileTimeline />
      <ul className="mt-2 flex flex-col gap-1.5 border-t border-[var(--color-border-interactive)]/30 pt-2 text-[11px] leading-5 text-[var(--color-text-secondary)]">
        <li className="flex items-start gap-1.5">
          <span className="mt-1 inline-block h-1 w-1 shrink-0 rounded-full bg-[var(--color-state-star)]" />
          顺路：Witness 8 补货了喊你（模拟盯守）
        </li>
      </ul>
      <div className="mt-2.5 flex items-center gap-2">
        <button
          onClick={authorize}
          disabled={busy || granted}
          className="focus-ring rounded-lg border border-[var(--color-accent-primary)] px-3 py-1.5 text-xs text-[var(--color-accent-primary)] transition-colors hover:bg-[var(--color-accent-primary)] hover:text-[var(--color-text-onaccent)] disabled:opacity-40"
        >
          {granted ? "已写入本地审计（模拟）" : busy ? "确认中…" : "确认生成清单"}
        </button>
        <span className="text-[9px] text-[var(--color-border-interactive)]">不下单 · 不真实执行 · L3 锁单未开放</span>
      </div>
    </div>
  );
}

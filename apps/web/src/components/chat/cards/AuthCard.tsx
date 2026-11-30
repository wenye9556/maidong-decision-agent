"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";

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
      <div className="mb-2 text-xs font-semibold text-[#f2f6fb]">陪你走完最后一公里</div>
      <ul className="flex flex-col gap-1.5 text-[11px] leading-5 text-[#b8c4d4]">
        <li className="flex items-start gap-1.5">
          <span className="mt-1 inline-block h-1 w-1 shrink-0 rounded-full bg-[#72e4cd]" />
          下单前：确认店铺券+平台券都能领（条件到手价成立的前提）
        </li>
        <li className="flex items-start gap-1.5">
          <span className="mt-1 inline-block h-1 w-1 shrink-0 rounded-full bg-[#72e4cd]" />
          周三到货当晚：带护踝+厚袜，室内地毯试穿 15 分钟，侧向滑步试空间
        </li>
        <li className="flex items-start gap-1.5">
          <span className="mt-1 inline-block h-1 w-1 shrink-0 rounded-full bg-[#72e4cd]" />
          不合适：周四上午退换，备选方案次日达，周六前还来得及
        </li>
        <li className="flex items-start gap-1.5">
          <span className="mt-1 inline-block h-1 w-1 shrink-0 rounded-full bg-[#c5a8ff]" />
          顺路：Witness 8 补货了喊你（模拟盯守）
        </li>
      </ul>
      <div className="mt-2.5 flex items-center gap-2">
        <button
          onClick={authorize}
          disabled={busy || granted}
          className="focus-ring rounded-lg border border-[#72e4cd] px-3 py-1.5 text-xs text-[#72e4cd] transition-colors hover:bg-[#72e4cd] hover:text-[#07120f] disabled:opacity-40"
        >
          {granted ? "已写入本地审计（模拟）" : busy ? "确认中…" : "确认生成清单"}
        </button>
        <span className="text-[9px] text-[#52677c]">不下单 · 不真实执行 · L3 锁单未开放</span>
      </div>
    </div>
  );
}

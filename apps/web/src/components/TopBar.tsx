"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";

const MODE_LABELS = {
  replay: { label: "离线·轨迹回放", color: "#82b4ff" },
  local_recompute: { label: "离线·本地重算", color: "#65d6a4" },
  live_llm: { label: "联网·LLM+引擎", color: "#f5c66d" },
} as const;

export default function TopBar() {
  const mode = useDecisionStore((s) => s.mode);
  const status = useDecisionStore((s) => s.status);
  const enabled3D = useDecisionStore((s) => s.enabled3D);
  const toggle3D = useDecisionStore((s) => s.toggle3D);
  const [modeOverride, setModeOverride] = useState<keyof typeof MODE_LABELS>("replay");
  const effectiveMode = status === "idle" ? modeOverride : mode;
  const m = MODE_LABELS[effectiveMode];

  return (
    <header className="glass-strong flex h-14 items-center justify-between px-6">
      <div className="flex items-center gap-3">
        <span className="text-lg font-semibold tracking-wide text-[#72e4cd]">买得明白</span>
        <span className="text-xs text-[#8d9bad]">篮球装备决策 Agent</span>
      </div>

      <div className="flex items-center gap-2 text-xs">
        <a
          href="/manage"
          className="focus-ring rounded-full border border-[#52677c] px-3 py-1 text-[#b8c4d4] transition-colors hover:border-[#72e4cd]"
        >
          示例档案 · 42.5码 · 78kg · 后卫
        </a>
        <span className="rounded-full bg-[#141f2e] px-2.5 py-1 text-[#8d9bad]">业余联赛 · 室外水泥</span>
      </div>

      <div className="flex items-center gap-3 text-xs">
        <span className="text-[#8d9bad]">快照 2026-11-28</span>
        <span
          className="flex items-center gap-1.5 rounded-full px-2.5 py-1"
          style={{ background: `${m.color}1a`, color: m.color }}
        >
          <span className="inline-block h-1.5 w-1.5 rounded-full" style={{ background: m.color }} />
          {m.label}
        </span>
        {status === "idle" && (
          <select
            value={modeOverride}
            onChange={(e) => setModeOverride(e.target.value as keyof typeof MODE_LABELS)}
            className="focus-ring rounded-md border border-[#52677c] bg-[#0f1724] px-2 py-1 text-[#b8c4d4]"
            aria-label="演示模式"
          >
            <option value="replay">离线·回放</option>
            <option value="local_recompute">离线·重算</option>
            <option value="live_llm">联网·LLM</option>
          </select>
        )}
        <button
          onClick={toggle3D}
          className="focus-ring rounded-md border border-[#52677c] px-2 py-1 text-[#8d9bad] transition-colors hover:border-[#72e4cd]"
        >
          {enabled3D ? "3D ON" : "2D Pure DOM"}
        </button>
      </div>
    </header>
  );
}

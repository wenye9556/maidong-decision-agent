"use client";

import { useEffect } from "react";
import { useDecisionStore, type DemoManifest, type DemoMode } from "@/lib/store";

const MODE_LABELS = {
  replay: { label: "离线·轨迹回放", color: "#82b4ff" },
  local_recompute: { label: "离线·本地重算", color: "#65d6a4" },
  live_llm: { label: "联网·LLM+引擎", color: "#f5c66d" },
} as const;

export default function TopBar() {
  const mode = useDecisionStore((state) => state.mode);
  const status = useDecisionStore((state) => state.status);
  const enabled3D = useDecisionStore((state) => state.enabled3D);
  const manifest = useDecisionStore((state) => state.manifest);
  const toggle3D = useDecisionStore((state) => state.toggle3D);
  const setMode = useDecisionStore((state) => state.setMode);
  const setManifest = useDecisionStore((state) => state.setManifest);
  const currentMode = MODE_LABELS[mode];

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/demo/manifest", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error("manifest unavailable");
        return response.json() as Promise<DemoManifest>;
      })
      .then(setManifest)
      .catch(() => {
        if (!controller.signal.aborted) {
          // 顶栏保留快照回退值；开始决策时会显示完整连接错误。
        }
      });
    return () => controller.abort();
  }, [setManifest]);

  return (
    <header className="glass-strong flex min-h-14 flex-wrap items-center justify-between gap-2 px-4 py-2 lg:px-6">
      <div className="flex items-center gap-3">
        <span className="text-lg font-semibold tracking-wide text-[#72e4cd]">买得明白</span>
        <span className="hidden text-xs text-[#8d9bad] sm:inline">篮球鞋决策 Agent</span>
      </div>

      <div className="hidden items-center gap-2 text-xs xl:flex">
        <a href="/manage" className="focus-ring rounded-full border border-[#52677c] px-3 py-1 text-[#b8c4d4] transition-colors hover:border-[#72e4cd]">
          示例档案 · 42.5码 · 78kg · 后卫
        </a>
        <span className="rounded-full bg-[#141f2e] px-2.5 py-1 text-[#8d9bad]">业余联赛 · 室外水泥</span>
      </div>

      <div className="flex items-center gap-2 text-xs">
        <span className="hidden text-[#8d9bad] md:inline" title={manifest?.replay_status ?? "正在读取本地快照"}>
          快照 {manifest?.captured_at ?? "2026-11-28"}
        </span>
        <span className="flex items-center gap-1.5 rounded-full px-2.5 py-1" style={{ background: `${currentMode.color}1a`, color: currentMode.color }}>
          <span className="inline-block h-1.5 w-1.5 rounded-full" style={{ background: currentMode.color }} />
          {currentMode.label}
        </span>
        <select
          value={mode}
          onChange={(event) => setMode(event.target.value as DemoMode)}
          disabled={status === "connecting" || status === "streaming"}
          className="focus-ring rounded-md border border-[#52677c] bg-[#0f1724] px-2 py-1 text-[#b8c4d4] disabled:opacity-50"
          aria-label="演示模式"
        >
          <option value="replay">离线·回放</option>
          <option value="local_recompute">离线·重算</option>
          <option value="live_llm">联网·LLM</option>
        </select>
        <button
          onClick={toggle3D}
          aria-pressed={enabled3D}
          className="focus-ring rounded-md border border-[#52677c] px-2 py-1 text-[#b8c4d4] transition-colors hover:border-[#72e4cd]"
        >
          {enabled3D ? "3D ON" : "2D DOM"}
        </button>
      </div>
    </header>
  );
}

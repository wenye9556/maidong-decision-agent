"use client";

import { useEffect, useState } from "react";
import { useDecisionStore, type DemoManifest, type DemoMode } from "@/lib/store";
import ProfileEditor from "@/components/ProfileEditor";

const MODE_LABELS: Record<DemoMode, { label: string; color: string }> = {
  replay: { label: "离线·轨迹回放", color: "var(--color-state-info)" },
  local_recompute: { label: "离线·本地重算", color: "var(--color-state-success)" },
  live_llm: { label: "联网·LLM+引擎", color: "var(--color-state-warning)" },
};

export default function TopBar() {
  const mode = useDecisionStore((state) => state.mode);
  const status = useDecisionStore((state) => state.status);
  const enabled3D = useDecisionStore((state) => state.enabled3D);
  const manifest = useDecisionStore((state) => state.manifest);
  const toggle3D = useDecisionStore((state) => state.toggle3D);
  const auditOpen = useDecisionStore((state) => state.auditOpen);
  const toggleAudit = useDecisionStore((state) => state.toggleAudit);
  const setMode = useDecisionStore((state) => state.setMode);
  const setManifest = useDecisionStore((state) => state.setManifest);
  const [manifestError, setManifestError] = useState(false);
  const currentMode = MODE_LABELS[mode] ?? { label: `未知模式 ${mode}`, color: "var(--color-state-unknown)" };

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/demo/manifest", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error("manifest unavailable");
        return response.json() as Promise<DemoManifest>;
      })
      .then((data) => {
        setManifestError(false);
        setManifest(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) setManifestError(true);
      });
    return () => controller.abort();
  }, [setManifest]);

  const snapshotTitle = manifestError
    ? "无法读取本地演示清单；页面不会把回退日期伪装成已核验事实"
    : manifest?.replay_status ?? "正在读取本地快照";

  return (
    <header className="glass-strong flex min-h-14 flex-wrap items-center justify-between gap-2 px-4 py-2 lg:px-6">
      <div className="flex items-center gap-3">
        <span className="text-lg font-semibold tracking-wide text-[var(--color-accent-primary)]">买得明白</span>
        <span className="hidden text-xs text-[var(--color-text-muted)] sm:inline">篮球鞋决策 Agent</span>
      </div>

      <div className="hidden items-center gap-2 text-xs xl:flex">
        <ProfileEditor />
        <span className="rounded-full bg-[var(--color-surface-raised)] px-2.5 py-1 text-[var(--color-text-muted)]">业余联赛 · 室外水泥</span>
      </div>

      <div className="flex items-center gap-2 text-xs">
        <span
          className={`hidden rounded-full px-2 py-1 md:inline ${manifestError ? "bg-[var(--color-state-danger)]/15 text-[var(--color-state-danger)]" : "text-[var(--color-text-muted)]"}`}
          title={snapshotTitle}
        >
          {manifestError
            ? "快照未校验"
            : `快照 ${manifest?.captured_at ?? "读取中"} · ${manifest?.replay_valid ? "回放已校验" : "回放待核验"}`}
        </span>
        {manifest?.catalog && !manifestError && (
          <span className="hidden text-[var(--color-border-interactive)] 2xl:inline" title={`${manifest.catalog.products} 双鞋型 / ${manifest.catalog.skus} 个 SKU`}>
            {manifest.catalog.products} 款 / {manifest.catalog.skus} SKU
          </span>
        )}
        <span className="flex items-center gap-1.5 rounded-full px-2.5 py-1" style={{ background: `${currentMode.color}1a`, color: currentMode.color }}>
          <span className="inline-block h-1.5 w-1.5 rounded-full" style={{ background: currentMode.color }} />
          {currentMode.label}
        </span>
        <select
          value={mode}
          onChange={(event) => setMode(event.target.value as DemoMode)}
          disabled={status === "connecting" || status === "streaming"}
          className="focus-ring rounded-md border border-[var(--color-border-interactive)] bg-[var(--color-surface-base)] px-2 py-1 text-[var(--color-text-secondary)] disabled:opacity-50"
          aria-label="演示模式"
        >
          <option value="replay">离线·回放</option>
          <option value="local_recompute">离线·重算</option>
          <option value="live_llm">联网·LLM</option>
        </select>
        <button
          onClick={toggle3D}
          aria-pressed={enabled3D}
          className="focus-ring hidden rounded-md border border-[var(--color-border-interactive)] px-2 py-1 text-[var(--color-text-secondary)] transition-colors hover:border-[var(--color-accent-primary)] sm:inline"
        >
          {enabled3D ? "3D ON" : "2D DOM"}
        </button>
        <button
          onClick={toggleAudit}
          aria-pressed={auditOpen}
          className="focus-ring rounded-md border border-[var(--color-accent-primary)]/50 bg-[var(--color-accent-primary)]/5 px-2.5 py-1 text-[var(--color-accent-primary)] transition-colors hover:bg-[var(--color-accent-primary)]/15"
        >
          审计轨迹{auditOpen ? " · 开" : ""}
        </button>
      </div>
    </header>
  );
}

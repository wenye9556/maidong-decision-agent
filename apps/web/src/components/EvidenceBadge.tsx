"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

const PROVENANCE_META: Record<string, { label: string; color: string }> = {
  official_snapshot: { label: "官方快照", color: "#82b4ff" },
  manual_snapshot: { label: "人工快照", color: "#65d6a4" },
  synthetic_review: { label: "模拟评价", color: "#f5c66d" },
  expert_assessment: { label: "人工研判", color: "#c5a8ff" },
  derived_rule: { label: "规则计算", color: "#72e4cd" },
  user_input: { label: "用户输入", color: "#aab5c6" },
};

type EvidenceRecord = {
  evidence_id: string;
  provenance: string;
  summary: string;
  raw_value?: unknown;
  raw_excerpt?: string | null;
  source_url?: string | null;
  captured_or_computed_at: string;
  computation?: string | null;
  sensitive?: boolean;
};

export function provenanceOf(evidenceId: string): string {
  if (evidenceId.startsWith("sku:")) return "manual_snapshot";
  if (evidenceId.startsWith("prod:")) return "expert_assessment";
  if (evidenceId.startsWith("rev:")) return "synthetic_review";
  if (evidenceId.startsWith("ward:") || evidenceId.startsWith("user:")) return "user_input";
  return "derived_rule";
}

function EvidenceDrawer({ evidenceId, onClose }: { evidenceId: string; onClose: () => void }) {
  const [record, setRecord] = useState<EvidenceRecord | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`/api/evidence/${encodeURIComponent(evidenceId)}`, { signal: controller.signal })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "证据读取失败");
        setRecord(data);
      })
      .catch((reason) => {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "证据读取失败");
      });
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => { controller.abort(); window.removeEventListener("keydown", onKey); };
  }, [evidenceId, onClose]);

  const meta = PROVENANCE_META[record?.provenance ?? provenanceOf(evidenceId)];
  return createPortal(
    <div className="fixed inset-0 z-[80] flex items-center justify-end bg-[#03060b]/75 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section role="dialog" aria-modal="true" aria-labelledby="evidence-title" className="glass h-full w-full max-w-md overflow-y-auto rounded-2xl p-5 shadow-l2">
        <div className="flex items-start justify-between gap-4">
          <div>
            <span className="rounded-full px-2 py-1 text-xs" style={{ background: `${meta.color}18`, color: meta.color }}>{meta.label}</span>
            <h3 id="evidence-title" className="mt-3 text-lg font-semibold text-[#f2f6fb]">证据核验</h3>
          </div>
          <button autoFocus onClick={onClose} aria-label="关闭证据抽屉" className="focus-ring rounded-lg border border-[#52677c] px-3 py-1.5 text-sm text-[#b8c4d4]">关闭</button>
        </div>
        {!record && !error && <div className="mt-6 space-y-3" aria-label="证据加载中"><div className="h-5 animate-pulse rounded bg-[#141f2e]" /><div className="h-24 animate-pulse rounded bg-[#141f2e]" /></div>}
        {error && <div role="alert" className="mt-6 rounded-lg bg-[#ff8e98]/10 p-3 text-sm text-[#ff8e98]">{error}</div>}
        {record && (
          <div className="mt-5 space-y-4 text-sm leading-6">
            <div><div className="text-xs text-[#8d9bad]">结论</div><div className="mt-1 text-[#f2f6fb]">{record.summary}</div></div>
            <div className="rounded-xl bg-[#0b111b] p-3"><div className="text-xs text-[#8d9bad]">原始值 / 摘录</div><pre className="mt-2 whitespace-pre-wrap break-words font-sans text-[#b8c4d4]">{record.raw_excerpt || (record.raw_value !== undefined ? JSON.stringify(record.raw_value, null, 2) : "无原始摘录")}</pre>{record.raw_excerpt && record.raw_value !== undefined && <pre className="mt-2 whitespace-pre-wrap text-xs text-[#8d9bad]">{JSON.stringify(record.raw_value, null, 2)}</pre>}</div>
            <div className="grid grid-cols-2 gap-3"><div><div className="text-xs text-[#8d9bad]">快照/计算时间</div><div className="mt-1 text-[#f2f6fb]">{record.captured_or_computed_at}</div></div><div><div className="text-xs text-[#8d9bad]">敏感信息</div><div className="mt-1 text-[#f2f6fb]">{record.sensitive ? "已脱敏" : "无"}</div></div></div>
            {record.computation && <div><div className="text-xs text-[#8d9bad]">计算与判定过程</div><div className="mt-1 text-[#b8c4d4]">{record.computation}</div></div>}
            <div><div className="text-xs text-[#8d9bad]">Evidence ID</div><code className="mt-1 block break-all rounded bg-[#141f2e] p-2 text-xs text-[#82b4ff]">{record.evidence_id}</code></div>
            {record.source_url && <div><div className="text-xs text-[#8d9bad]">快照来源（演示现场不打开外链）</div><code className="mt-1 block break-all text-xs text-[#8d9bad]">{record.source_url}</code></div>}
          </div>
        )}
      </section>
    </div>,
    document.body,
  );
}

export function EvidenceBadgeList({ ids }: { ids: string[] }) {
  const [selected, setSelected] = useState<string | null>(null);
  return (
    <span className="inline-flex flex-wrap gap-1">
      {[...new Set(ids)].slice(0, 3).map((id) => {
        const meta = PROVENANCE_META[provenanceOf(id)];
        return <button key={id} onClick={(event) => { event.stopPropagation(); setSelected(id); }} className="focus-ring inline-flex items-center rounded px-1.5 py-0.5 text-[11px] hover:underline" style={{ background: `${meta.color}18`, color: meta.color }} title={`核验 ${id}`}>{meta.label}</button>;
      })}
      {selected && <EvidenceDrawer evidenceId={selected} onClose={() => setSelected(null)} />}
    </span>
  );
}

export default function EvidenceBadge({ evidenceId }: { evidenceId: string }) {
  return <EvidenceBadgeList ids={[evidenceId]} />;
}

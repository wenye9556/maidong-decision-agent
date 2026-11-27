"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";

const STAGE_LABELS: Record<string, string> = {
  gap: "该不该买",
  which: "买哪双",
  when: "买还是等",
  auth: "授权",
  meta: "",
};

const EVENT_COLORS: Record<string, string> = {
  wardrobe_matched: "#65d6a4",
  candidate_filter: "#72e4cd",
  candidate_rejected: "#ff8e98",
  score_computed: "#72e4cd",
  plan_generated: "#72e4cd",
  price_evaluated: "#f5c66d",
  authorization_granted: "#c5a8ff",
  audit_written: "#c5a8ff",
  error: "#ff8e98",
};

export default function RightColumn() {
  const released = useDecisionStore((s) => s.released);
  const [expanded, setExpanded] = useState<number | null>(null);
  const shown = released.slice(-8);

  return (
    <div className="flex flex-col gap-3">
      <div className="glass rounded-2xl p-4">
        <div className="mb-3 flex items-center justify-between">
          <span className="text-sm font-semibold">决策轨迹</span>
          <span className="text-[10px] text-[#8d9bad]">审计型事件流</span>
        </div>
        {shown.length === 0 ? (
          <div className="text-xs text-[#8d9bad]">等待事件…</div>
        ) : (
          <div className="flex flex-col">
            {shown.map((ev) => {
              const color = EVENT_COLORS[ev.event_type] ?? "#82b4ff";
              const isOpen = expanded === ev.seq_id;
              return (
                <button
                  key={ev.seq_id}
                  onClick={() => setExpanded(isOpen ? null : ev.seq_id)}
                  className="focus-ring flex gap-2 border-l-2 py-2 pl-2 text-left transition-colors"
                  style={{ borderColor: color }}
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono text-[10px] text-[#8d9bad]">#{ev.seq_id}</span>
                      <span className="text-[10px]" style={{ color }}>
                        {ev.event_type}
                      </span>
                      {STAGE_LABELS[ev.stage_label] && (
                        <span className="rounded bg-[#141f2e] px-1 text-[9px] text-[#8d9bad]">
                          {STAGE_LABELS[ev.stage_label]}
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 truncate text-xs text-[#b8c4d4]">{ev.summary_text}</div>
                    {isOpen && (
                      <pre className="mt-2 max-h-48 overflow-auto rounded-lg bg-[#0b111b] p-2 text-[10px] leading-4 text-[#8d9bad]">
                        {JSON.stringify(ev.payload, null, 1).slice(0, 2000)}
                      </pre>
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      <div className="glass rounded-2xl p-4">
        <div className="mb-2 text-sm font-semibold">授权与审计</div>
        <div className="flex items-center gap-1.5">
          {[0, 1, 2, 3].map((l) => (
            <div key={l} className="flex-1">
              <div
                className={`h-1.5 rounded-full ${l === 0 ? "bg-[#72e4cd]" : "bg-[#141f2e]"}`}
              />
              <div className="mt-1 text-center text-[10px] text-[#8d9bad]">L{l}</div>
            </div>
          ))}
        </div>
        <div className="mt-2 text-[11px] leading-5 text-[#8d9bad]">
          当前 L0 仅分析。L3 锁单未开放：未接真实交易接口。所有动作均为模拟策略演示。
        </div>
      </div>
    </div>
  );
}

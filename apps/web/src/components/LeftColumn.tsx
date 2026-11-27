"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";

const DEMO_INPUT = "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋";

const CONSTRAINT_CARDS = [
  { id: "c-01", label: "场地", value: "室外水泥地", conf: 0.98, quote: "室外水泥地", sensitive: false, type: "hard_gate" },
  { id: "c-02", label: "场景", value: "业余联赛", conf: 0.97, quote: "下周六业余联赛", sensitive: false, type: "hard_gate" },
  { id: "c-03", label: "预算硬上限", value: "¥800", conf: 0.99, quote: "预算 800", sensitive: false, type: "hard_gate" },
  { id: "c-04", label: "时效", value: "6 天倒计时", conf: 0.95, quote: "下周六", sensitive: false, type: "context" },
  { id: "c-05", label: "右踝旧伤", value: "既往扭伤史", conf: 0.95, quote: "右脚踝旧伤", sensitive: true, type: "weight_shift" },
  { id: "c-06", label: "护踝", value: "已有·比赛必戴", conf: 0.9, quote: "已有球衣护踝", sensitive: false, type: "hard_gate" },
  { id: "c-07", label: "球星偏好", value: "偏好 +10 分", conf: 0.8, quote: "示例档案", sensitive: false, type: "preference_bonus" },
];

export default function LeftColumn() {
  const [input, setInput] = useState(DEMO_INPUT);
  const [started, setStarted] = useState(false);
  const [forking, setForking] = useState(false);
  const connect = useDecisionStore((s) => s.connect);
  const reset = useDecisionStore((s) => s.reset);
  const status = useDecisionStore((s) => s.status);
  const gapSummary = useDecisionStore((s) => s.gapSummary);
  const mode = useDecisionStore((s) => s.mode);
  const decisionId = useDecisionStore((s) => s.decisionId);

  const start = async () => {
    setStarted(true);
    const res = await fetch("/api/decisions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ input, mode }),
    });
    const data = await res.json();
    if (data.decision_id) {
      connect(data.decision_id);
    }
  };

  /** 衣橱反向分支胶囊（D24-A）：胎纹健康 → 本地确定性引擎重算 → 应得「不建议买」 */
  const flipWardrobe = async () => {
    if (!decisionId || forking) return;
    setForking(true);
    try {
      const res = await fetch(`/api/decisions/${decisionId}/constraints`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ patch: { wardrobe_tread_override: 80 } }),
      });
      const data = await res.json();
      if (data.decision_id) {
        reset();
        setStarted(true);
        connect(data.decision_id);
      }
    } finally {
      setForking(false);
    }
  };

  /** 预算编辑重跑（Q&A 弹药 #3）：预算 800 → 650，本地引擎现场重算 */
  const editBudget = async () => {
    if (!decisionId || forking) return;
    setForking(true);
    try {
      const res = await fetch(`/api/decisions/${decisionId}/constraints`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ patch: { budget: 650 } }),
      });
      const data = await res.json();
      if (data.decision_id) {
        reset();
        setStarted(true);
        connect(data.decision_id);
      }
    } finally {
      setForking(false);
    }
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="glass rounded-2xl p-4">
        <label htmlFor="demand" className="mb-2 block text-xs text-[#8d9bad]">
          需求描述（自由文本）
        </label>
        <textarea
          id="demand"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          rows={3}
          className="focus-ring w-full resize-none rounded-lg border border-[#52677c] bg-[#0f1724] p-2.5 text-sm text-[#f2f6fb]"
        />
        <button
          onClick={start}
          disabled={status === "streaming" || status === "connecting"}
          className="focus-ring mt-2 w-full rounded-lg bg-[#72e4cd] py-2 text-sm font-semibold text-[#07120f] transition-transform hover:-translate-y-0.5 disabled:opacity-40"
        >
          {status === "idle" ? "开始决策" : status === "done" ? "重新决策" : "决策中…"}
        </button>
        {started && (
          <div className="mt-2 flex gap-1.5">
            <span className="rounded-full bg-[#141f2e] px-2 py-0.5 text-[11px] text-[#8d9bad]">必戴护踝？</span>
            <span className="rounded-full bg-[#141f2e] px-2 py-0.5 text-[11px] text-[#8d9bad]">加球星偏好？</span>
          </div>
        )}
      </div>

      {started && (
        <div className="flex flex-col gap-2">
          {CONSTRAINT_CARDS.map((card) => (
            <div
              key={card.id}
              className="glass flex h-16 items-center justify-between rounded-xl px-3"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 text-xs text-[#8d9bad]">
                  {card.label}
                  {card.sensitive && (
                    <span className="rounded bg-[#141f2e] px-1 text-[10px] text-[#aab5c6]">敏感·仅本地</span>
                  )}
                </div>
                <div className="truncate text-sm text-[#f2f6fb]">{card.value}</div>
                {card.id === "c-03" && decisionId && (
                  <button
                    onClick={editBudget}
                    disabled={forking}
                    className="focus-ring mt-0.5 text-[10px] text-[#82b4ff] underline underline-offset-2 disabled:opacity-40"
                  >
                    改成 ¥650 重算（演示编辑重跑）
                  </button>
                )}
              </div>
              <div className="flex shrink-0 items-center gap-1">
                <div className="h-1 w-12 overflow-hidden rounded-full bg-[#141f2e]">
                  <div
                    className="h-full rounded-full bg-[#72e4cd]"
                    style={{ width: `${card.conf * 100}%` }}
                  />
                </div>
                <span className="text-[10px] text-[#8d9bad]">{card.conf.toFixed(2)}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {gapSummary && (
        <div className="glass rounded-xl border-l-2 border-[#65d6a4] p-3">
          <div className="mb-1 text-xs text-[#8d9bad]">衣橱缺口判断</div>
          <div className="text-sm leading-6 text-[#f2f6fb]">{gapSummary}</div>
          <div className="mt-2 flex items-center gap-2 text-[11px] text-[#8d9bad]">
            <span>
              旧鞋胎纹{" "}
              <span className="text-[#f5c66d]">
                {gapSummary.includes("80%") ? "80%（已切换）" : "15%"}
              </span>
            </span>
            <button
              onClick={flipWardrobe}
              disabled={forking}
              className="focus-ring rounded-full border border-[#82b4ff] px-2 py-0.5 text-[#82b4ff] transition-colors hover:bg-[#82b4ff] hover:text-[#07120f] disabled:opacity-40"
            >
              {forking ? "重算中…" : gapSummary.includes("80%") ? "已切换·重算见时间线" : "切换：胎纹健康(不买)"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

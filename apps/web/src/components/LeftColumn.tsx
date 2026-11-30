"use client";

import { useState } from "react";
import { useDecisionStore } from "@/lib/store";

const DEMO_INPUT = "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋";

export default function LeftColumn() {
  const [input, setInput] = useState(DEMO_INPUT);
  const [started, setStarted] = useState(false);
  const [forking, setForking] = useState(false);
  const [tread, setTread] = useState(15);
  const connect = useDecisionStore((state) => state.connect);
  const reset = useDecisionStore((state) => state.reset);
  const setMode = useDecisionStore((state) => state.setMode);
  const setError = useDecisionStore((state) => state.setError);
  const status = useDecisionStore((state) => state.status);
  const errorMessage = useDecisionStore((state) => state.errorMessage);
  const gapSummary = useDecisionStore((state) => state.gapSummary);
  const cards = useDecisionStore((state) => state.constraintCards);
  const mode = useDecisionStore((state) => state.mode);
  const decisionId = useDecisionStore((state) => state.decisionId);
  const busy = forking || status === "streaming" || status === "connecting";

  const start = async () => {
    try {
      const response = await fetch("/api/decisions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ input, mode }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "无法创建决策");
      setStarted(true);
      setMode(data.mode);
      connect(data.decision_id);
    } catch (error) {
      setStarted(false);
      setError(error instanceof Error ? error.message : "本地服务连接失败");
    }
  };

  const applyPatch = async (patch: Record<string, unknown>) => {
    if (!decisionId || busy) return;
    setForking(true);
    try {
      const response = await fetch(`/api/decisions/${decisionId}/constraints`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ patch }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "约束重算失败");
      reset();
      setStarted(true);
      setMode(data.mode);
      connect(data.decision_id);
    } catch (error) {
      setError(error instanceof Error ? error.message : "约束重算失败");
    } finally {
      setForking(false);
    }
  };

  const flipWardrobe = async () => {
    const next = tread === 15 ? 80 : 15;
    setTread(next);
    await applyPatch({ wardrobe_tread_override: next });
  };

  return (
    <div className="flex flex-col gap-3">
      <section className="glass rounded-2xl p-4" aria-labelledby="demand-label">
        <label id="demand-label" htmlFor="demand" className="mb-2 block text-xs text-[var(--color-text-muted)]">
          需求描述（自由文本）
        </label>
        <textarea
          id="demand"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          readOnly={mode === "replay"}
          rows={4}
          className="focus-ring w-full resize-none rounded-lg border border-[var(--color-border-interactive)] bg-[var(--color-surface-base)] p-2.5 text-sm leading-6 text-[var(--color-text-primary)] read-only:opacity-80"
        />
        <div className="mt-1 min-h-5 text-[11px] leading-5 text-[var(--color-text-muted)]">
          {mode === "replay" ? "黄金输入已锁定；编辑需求请先切换到重算或联网模式。" : mode === "local_recompute" ? "离线模式使用本地规则解析，不会调用 LLM。" : "联网模式仅把需求文本发往已配置的 LLM 服务。"}
        </div>
        <button
          onClick={start}
          disabled={busy}
          className="focus-ring mt-2 w-full rounded-lg bg-[var(--color-accent-primary)] py-2 text-sm font-semibold text-[var(--color-text-onaccent)] transition-transform hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-40"
        >
          {status === "idle" || status === "error" ? "开始决策" : status === "done" ? "重新决策" : "决策中…"}
        </button>
        {errorMessage && <div role="alert" className="mt-2 rounded-lg border border-[var(--color-state-danger)]/40 bg-[var(--color-state-danger)]/10 p-2 text-xs leading-5 text-[var(--color-state-danger)]">{errorMessage}</div>}
        {started && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            <button onClick={() => applyPatch({ brace_required: false })} disabled={busy} className="focus-ring rounded-full bg-[var(--color-surface-raised)] px-2 py-1 text-[11px] text-[var(--color-text-secondary)] hover:text-[var(--color-accent-primary)] disabled:opacity-40">
              不强制护踝？重算
            </button>
            <span className="rounded-full bg-[var(--color-surface-raised)] px-2 py-1 text-[11px] text-[var(--color-text-muted)]">球星偏好来自示例档案</span>
          </div>
        )}
      </section>

      {started && cards.length > 0 && (
        <div className="flex flex-col gap-2" aria-label="本次决策约束">
          {cards.map((card) => (
            <div key={card.id} className="glass flex min-h-16 items-center justify-between gap-2 rounded-xl px-3 py-2" title={card.evidence_quote ? `来源：${card.evidence_quote}` : "来源：示例档案"}>
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 text-xs text-[var(--color-text-muted)]">
                  {card.label}
                  {card.sensitive && <span className="rounded bg-[var(--color-surface-raised)] px-1.5 py-0.5 text-[11px] text-[var(--color-state-unknown)]">敏感·仅本地</span>}
                </div>
                <div className="truncate text-sm text-[var(--color-text-primary)]">{String(card.value)}</div>
                {card.field === "budget" && decisionId && (
                  <button onClick={() => applyPatch({ budget: 650 })} disabled={busy} className="focus-ring mt-0.5 text-[11px] text-[var(--color-state-info)] underline underline-offset-2 disabled:opacity-40">
                    改成 ¥650 重算（演示编辑重跑）
                  </button>
                )}
              </div>
              <div className="flex shrink-0 items-center gap-1" aria-label={`置信度 ${card.confidence}`}>
                <div className="h-1 w-10 overflow-hidden rounded-full bg-[var(--color-surface-raised)]">
                  <div className="h-full rounded-full bg-[var(--color-accent-primary)]" style={{ width: `${card.confidence * 100}%` }} />
                </div>
                <span className="text-[11px] text-[var(--color-text-muted)]">{card.confidence.toFixed(2)}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {gapSummary && (
        <section className="glass rounded-xl border-l-2 border-[var(--color-state-success)] p-3" aria-live="polite">
          <div className="mb-1 text-xs text-[var(--color-text-muted)]">衣橱缺口判断</div>
          <div className="text-sm leading-6 text-[var(--color-text-primary)]">{gapSummary}</div>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-[var(--color-text-muted)]">
            <span>旧鞋胎纹 <span className="text-[var(--color-state-warning)]">{tread}%</span></span>
            <button onClick={flipWardrobe} disabled={busy} className="focus-ring rounded-full border border-[var(--color-state-info)] px-2 py-1 text-[var(--color-state-info)] transition-colors hover:bg-[var(--color-state-info)] hover:text-[var(--color-text-onaccent)] disabled:opacity-40">
              {forking ? "重算中…" : tread === 15 ? "切换：胎纹健康(不买)" : "恢复：磨损严重(买)"}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}

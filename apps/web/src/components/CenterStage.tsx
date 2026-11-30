"use client";

import { useDecisionStore } from "@/lib/store";
import GapStage from "@/components/stages/GapStage";
import FunnelStage from "@/components/stages/FunnelStage";
import CompareStage from "@/components/stages/CompareStage";
import AuthStage from "@/components/stages/AuthStage";
import { StageFade } from "@/components/motion";

export default function CenterStage() {
  const currentStage = useDecisionStore((state) => state.currentStage);
  const status = useDecisionStore((state) => state.status);
  const errorMessage = useDecisionStore((state) => state.errorMessage);
  const reset = useDecisionStore((state) => state.reset);
  const released = useDecisionStore((state) => state.released);
  const mode = useDecisionStore((state) => state.mode);

  if (status === "idle") {
    return (
      <div className="flex min-h-[540px] flex-col items-start justify-center gap-5 px-[7%]">
        <div className="text-xs font-semibold uppercase tracking-[.18em] text-[var(--color-accent-primary)]">DECISION BEFORE RECOMMENDATION</div>
        <h1 className="max-w-xl text-3xl font-semibold leading-tight tracking-tight text-[var(--color-text-primary)] md:text-4xl">
          理解层概率化，<br />决策层确定性。
        </h1>
        <p className="max-w-lg text-[15px] leading-7 text-[var(--color-text-secondary)]">
          LLM 负责听懂需求；过滤、评分、价格判断全部由可复现的引擎执行。每个结论都有证据，每个动作都需要授权。
        </p>
        <div className="flex flex-wrap gap-2 text-xs text-[var(--color-text-secondary)]">
          {['先判断该不该买', '敢于说不', '不代下单'].map((label) => (
            <span key={label} className="rounded-full border border-[var(--color-border-interactive)]/60 bg-[var(--color-surface-raised)] px-3 py-1.5">{label}</span>
          ))}
        </div>
        <div className="mt-3 flex items-center gap-3 text-xs text-[var(--color-text-muted)]">
          <span className="h-px w-10 bg-[var(--color-accent-primary)]" />
          从左侧黄金输入开始，按 → 逐事件复验
        </div>
      </div>
    );
  }

  if (status === "error") {
    return (
      <div role="alert" className="glass flex min-h-[420px] flex-col items-start justify-center rounded-2xl border-l-2 border-[var(--color-state-danger)] p-8">
        <div className="text-sm font-semibold text-[var(--color-state-danger)]">决策已显式终止</div>
        <p className="mt-3 max-w-xl text-[15px] leading-7 text-[var(--color-text-primary)]">{errorMessage || "本地引擎或事件流发生错误"}</p>
        <p className="mt-2 text-xs leading-5 text-[var(--color-text-muted)]">系统不会用未完成的轨迹拼凑推荐。医疗分诊命中时也不会触发商品搜索。</p>
        <button onClick={reset} className="focus-ring mt-5 rounded-lg border border-[var(--color-border-interactive)] px-4 py-2 text-sm text-[var(--color-text-secondary)] hover:border-[var(--color-accent-primary)]">返回重新决策</button>
      </div>
    );
  }

  // LLM 理解等待期（live 模式抽取约 5—10s）：骨架屏+阶段提示，不让用户面对空白
  if ((status === "connecting" || status === "streaming") && released.length === 0) {
    return (
      <div className="flex min-h-[420px] flex-col items-start justify-center gap-4 px-[7%]">
        <div className="flex items-center gap-2.5 text-sm text-[var(--color-accent-primary)]">
          <span className="inline-block h-2 w-2 animate-ping rounded-full bg-[var(--color-accent-primary)]" />
          正在理解你的需求…
        </div>
        <div className="flex w-full max-w-md flex-col gap-2.5">
          {[90, 70, 82].map((w, i) => (
            <div key={i} className="h-4 animate-pulse rounded bg-[var(--color-surface-raised)]" style={{ width: `${w}%`, animationDelay: `${i * 180}ms` }} />
          ))}
        </div>
        <div className="text-xs leading-5 text-[var(--color-text-muted)]">
          {mode === "live_llm" ? "LLM 正在抽取结构化需求画像（约 5—10 秒）；过滤与评分仍由确定性引擎执行" : "本地引擎解析中"}
        </div>
      </div>
    );
  }

  const stage = (() => {
    switch (currentStage) {
      case "which": return <FunnelStage />;
      case "when": return <CompareStage focus="price" />;
      case "auth": return <AuthStage />;
      default: return <GapStage />;
    }
  })();
  return <StageFade stageKey={currentStage}>{stage}</StageFade>;
}

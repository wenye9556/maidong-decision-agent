"use client";

import { useDecisionStore } from "@/lib/store";
import GapStage from "@/components/stages/GapStage";
import FunnelStage from "@/components/stages/FunnelStage";
import CompareStage from "@/components/stages/CompareStage";
import AuthStage from "@/components/stages/AuthStage";

export default function CenterStage() {
  const currentStage = useDecisionStore((s) => s.currentStage);
  const status = useDecisionStore((s) => s.status);

  if (status === "idle") {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-4 text-center">
        <div className="text-2xl font-semibold text-[#f2f6fb]">
          理解层概率化，决策层确定性
        </div>
        <p className="max-w-md text-sm leading-6 text-[#b8c4d4]">
          LLM 负责听懂你的需求；过滤、评分、价格判断全部由可复现的确定性引擎执行。
          每个结论都有证据，每个动作都需要你的授权。
        </p>
        <div className="mt-2 flex gap-2 text-xs text-[#8d9bad]">
          <span className="rounded-full bg-[#141f2e] px-3 py-1">先判断该不该买</span>
          <span className="rounded-full bg-[#141f2e] px-3 py-1">敢于说不</span>
          <span className="rounded-full bg-[#141f2e] px-3 py-1">不代下单</span>
        </div>
      </div>
    );
  }

  switch (currentStage) {
    case "gap":
      return <GapStage />;
    case "which":
      return <FunnelStage />;
    case "when":
      return <CompareStage focus="price" />;
    case "auth":
      return <AuthStage />;
    default:
      return <GapStage />;
  }
}

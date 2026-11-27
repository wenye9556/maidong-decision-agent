"use client";

import { useEffect } from "react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import TopBar from "@/components/TopBar";
import GoldenThreadNav from "@/components/GoldenThreadNav";
import LeftColumn from "@/components/LeftColumn";
import CenterStage from "@/components/CenterStage";
import RightColumn from "@/components/RightColumn";
import CockpitHotkeys from "@/components/CockpitHotkeys";

function WorkbenchInner() {
  const params = useSearchParams();
  const projector = params.get("projector") === "1";

  useEffect(() => {
    if (projector) {
      document.documentElement.classList.add("projector");
    }
    return () => document.documentElement.classList.remove("projector");
  }, [projector]);

  return (
    <div className="flex h-screen flex-col bg-[#070b12] text-[#f2f6fb]">
      <TopBar />
      <GoldenThreadNav />
      <div className="flex flex-1 gap-4 overflow-hidden px-6 pb-4">
        <aside className="w-72 shrink-0 overflow-y-auto">
          <LeftColumn />
        </aside>
        <main className="w-[720px] flex-1 overflow-y-auto rounded-2xl bg-[#0b111b] p-6">
          <CenterStage />
        </main>
        <aside className="w-[352px] shrink-0 overflow-y-auto">
          <RightColumn />
        </aside>
      </div>
      <CockpitHotkeys />
      <div className="pointer-events-none fixed bottom-2 left-3 z-50 text-[11px] text-[#8d9bad]">
        演示数据：真实商品快照 + 标注模拟内容 · 不做医疗建议 · 不代下单
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<div className="flex h-screen items-center justify-center text-[#8d9bad]">加载中…</div>}>
      <WorkbenchInner />
    </Suspense>
  );
}

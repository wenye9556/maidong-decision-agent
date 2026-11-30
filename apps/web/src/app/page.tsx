"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AnimatePresence } from "framer-motion";
import TopBar from "@/components/TopBar";
import GoldenThreadNav from "@/components/GoldenThreadNav";
import LeftColumn from "@/components/LeftColumn";
import ChatColumn from "@/components/chat/ChatColumn";
import CenterStage from "@/components/CenterStage";
import RightColumn from "@/components/RightColumn";
import CockpitHotkeys from "@/components/CockpitHotkeys";
import HookOverlay from "@/components/HookOverlay";

function WorkbenchInner() {
  const params = useSearchParams();
  const projector = params.get("projector") === "1";
  // ?hook=0 跳过开场对比页（排练/录屏用）；默认演示路径展示
  const skipHook = params.get("hook") === "0";
  const [hookVisible, setHookVisible] = useState(!skipHook);
  // 水合安全：overlay 仅在客户端挂载后渲染（SSR HTML 与客户端初始 HTML 必须一致，
  // 否则 hydration 失配会让整棵树的事件绑定坏死——所有点击/change 静默失效）
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (projector) {
      document.documentElement.classList.add("projector");
    }
    return () => document.documentElement.classList.remove("projector");
  }, [projector]);

  return (
    <div className="flex min-h-[100dvh] flex-col bg-[#070b12] text-[#f2f6fb] lg:h-[100dvh]">
      <AnimatePresence>
        {mounted && hookVisible && <HookOverlay onDismiss={() => setHookVisible(false)} />}
      </AnimatePresence>
      <TopBar />
      <GoldenThreadNav />
      <div className="flex flex-1 flex-col gap-4 overflow-visible px-4 pb-6 pt-4 lg:overflow-hidden lg:flex-row lg:px-6 lg:pb-4 lg:pt-0">
        <aside className="w-full shrink-0 overflow-visible lg:w-80 lg:overflow-hidden">
          <ChatColumn />
        </aside>
        <main className="min-w-0 flex-1 overflow-visible rounded-2xl bg-[#0b111b] p-3 sm:p-4 lg:overflow-y-auto lg:p-6">
          <CenterStage />
        </main>
        <aside className="w-full shrink-0 overflow-visible lg:w-[352px] lg:overflow-y-auto">
          <RightColumn />
        </aside>
      </div>
      <CockpitHotkeys />
      <div className="pointer-events-none relative bottom-auto left-auto z-50 px-4 pb-4 text-[11px] text-[#8d9bad] lg:fixed lg:bottom-2 lg:left-3 lg:px-0 lg:pb-0">
        演示数据：真实商品快照 + 标注模拟内容 · 不做医疗建议 · 不代下单
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<div className="flex min-h-[100dvh] items-center justify-center text-[#8d9bad]">加载中…</div>}>
      <WorkbenchInner />
    </Suspense>
  );
}

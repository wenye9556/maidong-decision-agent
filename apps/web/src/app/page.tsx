"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { AnimatePresence } from "framer-motion";
import TopBar from "@/components/TopBar";
import ChatColumn from "@/components/chat/ChatColumn";
import AuditDrawer from "@/components/AuditDrawer";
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
    <div className="flex min-h-[100dvh] flex-col bg-[var(--color-canvas)] text-[var(--color-text-primary)] lg:h-[100dvh]">
      <AnimatePresence>
        {mounted && hookVisible && <HookOverlay onDismiss={() => setHookVisible(false)} />}
      </AnimatePresence>
      <TopBar />
      {/* 对话是唯一主角：居中限宽，审计轨迹收进右侧抽屉。
          这不再是"带聊天窗的仪表盘"——是有完整审计底牌的对话式 agent。 */}
      <main className="flex flex-1 justify-center overflow-hidden px-3 pb-3 pt-2 sm:px-4">
        <div className="flex w-full max-w-3xl flex-col overflow-hidden">
          <ChatColumn />
        </div>
      </main>
      <AuditDrawer />
      <CockpitHotkeys />
      <div className="pointer-events-none relative bottom-auto left-auto z-30 px-4 pb-2 text-center text-[10px] text-[var(--color-border-interactive)] lg:fixed lg:bottom-1.5 lg:left-3 lg:px-0 lg:pb-0 lg:text-left">
        演示数据：真实商品快照 + 标注模拟内容 · 不做医疗建议 · 不代下单
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<div className="flex min-h-[100dvh] items-center justify-center bg-[var(--color-canvas)] text-[var(--color-text-muted)]">加载中…</div>}>
      <WorkbenchInner />
    </Suspense>
  );
}

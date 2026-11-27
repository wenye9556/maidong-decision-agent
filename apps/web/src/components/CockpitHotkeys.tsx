"use client";

import { useEffect } from "react";
import { useDecisionStore } from "@/lib/store";

/**
 * 演示驾驶舱热键：
 *  → / 空格：释放下一事件批
 *  Shift+→：快进到当前 stage 末
 *  A：释放全部（放弃节奏控制）
 *  R：重播当前动画（重新触发当前 stage 末尾动画状态——通过重置动画 nonce 实现）
 */
export default function CockpitHotkeys() {
  const releaseNext = useDecisionStore((s) => s.releaseNext);
  const releaseStageBatch = useDecisionStore((s) => s.releaseStageBatch);
  const releaseAll = useDecisionStore((s) => s.releaseAll);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if (target.tagName === "INPUT" || target.tagName === "TEXTAREA") return;
      if (e.key === "ArrowRight" || e.key === " ") {
        e.preventDefault();
        if (e.shiftKey) releaseStageBatch();
        else releaseNext();
      }
      if (e.key === "a" || e.key === "A") {
        releaseAll();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [releaseNext, releaseStageBatch, releaseAll]);

  const buffered = useDecisionStore((s) => s.buffered.length);
  const released = useDecisionStore((s) => s.released.length);
  const total = buffered + released;

  if (total === 0) return null;

  return (
    <div className="fixed bottom-3 right-4 z-50 flex items-center gap-2 rounded-full bg-[#141f2e] px-3 py-1.5 text-[11px] text-[#8d9bad] shadow-l1">
      <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#72e4cd]" />
      <span>
        驾驶舱 {released}/{total}
      </span>
      <span className="text-[#52677c]">→ 下一批 · ⇧→ 阶段末 · A 全部</span>
    </div>
  );
}

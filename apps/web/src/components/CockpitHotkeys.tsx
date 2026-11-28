"use client";

import { useEffect } from "react";
import { useDecisionStore } from "@/lib/store";

export default function CockpitHotkeys() {
  const releaseNext = useDecisionStore((state) => state.releaseNext);
  const releaseStageBatch = useDecisionStore((state) => state.releaseStageBatch);
  const releaseAll = useDecisionStore((state) => state.releaseAll);
  const togglePresenterControl = useDecisionStore((state) => state.togglePresenterControl);
  const presenterControl = useDecisionStore((state) => state.presenterControl);

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement;
      if (["INPUT", "TEXTAREA", "SELECT", "BUTTON"].includes(target.tagName)) return;
      if (event.key === "ArrowRight" || event.key === " ") {
        event.preventDefault();
        if (event.shiftKey) releaseStageBatch();
        else releaseNext();
      }
      if (event.key.toLowerCase() === "a") releaseAll();
      if (event.key.toLowerCase() === "m") togglePresenterControl();
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [releaseNext, releaseStageBatch, releaseAll, togglePresenterControl]);

  const buffered = useDecisionStore((state) => state.buffered.length);
  const released = useDecisionStore((state) => state.released.length);
  const total = buffered + released;
  if (total === 0) return null;

  return (
    <div className="fixed bottom-3 right-4 z-50 flex items-center gap-2 rounded-full border border-[#52677c]/60 bg-[#141f2e] px-3 py-1.5 text-[11px] text-[#b8c4d4] shadow-l1">
      <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#72e4cd]" />
      <span>驾驶舱 {released}/{total}</span>
      <span className="hidden text-[#8d9bad] md:inline">→ 下一事件 · ⇧→ 阶段 · A 全部</span>
      <button onClick={togglePresenterControl} className="focus-ring rounded-full border border-[#52677c] px-2 py-0.5 text-[#72e4cd]">
        {presenterControl ? "手动" : "自动"}
      </button>
    </div>
  );
}

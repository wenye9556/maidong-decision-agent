"use client";

import { useDecisionStore } from "@/lib/store";

/**
 * 漏斗可视化占位（CSS 版本）。
 * 真正的 three.js 双锚点实现将由专门任务替换本文件；
 * 信息等价原则：2D 版本必须保留全部数字、理由与证据。
 */
export default function Funnel3D() {
  const counts = useDecisionStore((s) => s.funnelCounts);
  const display = counts.length >= 5 ? counts : [28, 12, 9, 6, 3];
  const gates = ["全部", "G1 场地", "G2 尺码库存", "G3 预算", "G4 稳定"];

  return (
    <div className="flex items-center justify-around rounded-xl bg-[#0b111b] px-4 py-6">
      {display.map((n, i) => (
        <div key={i} className="flex flex-col items-center gap-2">
          <div
            className="flex items-center justify-center rounded-full border transition-all"
            style={{
              width: 96 - i * 13,
              height: 96 - i * 13,
              borderColor: i === display.length - 1 ? "#72e4cd" : "rgba(114,228,205,0.35)",
              boxShadow: i === display.length - 1 ? "0 0 24px rgba(114,228,205,0.25)" : "none",
            }}
          >
            <span
              className="font-bold text-[#72e4cd]"
              style={{ fontSize: 28 - i * 2 }}
            >
              {n}
            </span>
          </div>
          <span className="text-[10px] text-[#8d9bad]">{gates[i]}</span>
        </div>
      ))}
    </div>
  );
}

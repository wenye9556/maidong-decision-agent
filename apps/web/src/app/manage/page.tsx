"use client";

import { useState } from "react";
import Link from "next/link";

const PROFILE_ROWS = [
  { label: "身高", value: "178 cm", sensitive: false },
  { label: "体重", value: "78 kg", sensitive: true },
  { label: "位置打法", value: "后卫 · 突投结合 · 每周 2—3 场", sensitive: false },
  { label: "脚型", value: "窄脚 · 正常足弓", sensitive: false },
  { label: "参考鞋码", value: "李宁全城 42.5 正好 / Nike 43 前掌略空", sensitive: false },
  { label: "右踝旧伤", value: "既往扭伤史 · 比赛必戴硬质护踝", sensitive: true },
  { label: "球星偏好", value: "勒布朗·詹姆斯（强）/ 德怀恩·韦德（中）", sensitive: false },
  { label: "预算硬上限", value: "¥800 · 冷静期 24h", sensitive: false },
  { label: "授权级别", value: "L0 仅分析", sensitive: false },
];

const WARDROBE_ROWS = [
  { name: "业余联赛队服（主）", meta: "海军蓝 · 状态良好", type: "球衣" },
  { name: "业余联赛队服（客）", meta: "米白 · 状态良好", type: "球衣" },
  { name: "硬质绑带护踝（右脚）", meta: "厚型 · 比赛必戴", type: "护踝" },
  { name: "厚款实战球袜 ×3", meta: "状态良好", type: "球袜" },
  { name: "旧实战鞋（2023 年购入）", meta: "外底胎纹 15% · 前掌纹路基本磨平", type: "实战鞋" },
];

export default function ManagePage() {
  const [tab, setTab] = useState<"profile" | "wardrobe">("profile");
  const [tread, setTread] = useState(15);

  return (
    <div className="min-h-[100dvh] bg-[var(--color-canvas)] text-[var(--color-text-primary)]">
      <header className="glass-strong flex h-14 items-center justify-between px-6">
        <div className="flex items-center gap-3">
          <Link href="/" className="text-lg font-semibold tracking-wide text-[var(--color-accent-primary)]">
            买得明白
          </Link>
          <span className="text-xs text-[var(--color-text-muted)]">管理中心</span>
        </div>
        <Link href="/" className="focus-ring rounded-lg border border-[var(--color-border-interactive)] px-3 py-1 text-xs text-[var(--color-text-secondary)]">
          ← 返回决策工作台
        </Link>
      </header>

      <div className="mx-auto max-w-3xl px-6 py-6">
        <div className="mb-5 flex gap-2">
          {(["profile", "wardrobe"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`focus-ring rounded-full px-4 py-1.5 text-sm transition-colors ${
                tab === t ? "bg-[var(--color-accent-primary)] text-[var(--color-text-onaccent)]" : "bg-[var(--color-surface-raised)] text-[var(--color-text-secondary)]"
              }`}
            >
              {t === "profile" ? "个人档案" : "衣橱"}
            </button>
          ))}
        </div>

        {tab === "profile" ? (
          <div className="flex flex-col gap-2">
            <div className="mb-2 rounded-lg bg-[var(--color-surface-raised)] p-3 text-xs leading-5 text-[var(--color-text-muted)]">
              示例档案（演示数据，当前页面只读）。可重跑的预算与护踝编辑在工作台约束卡中；胎纹分支在工作台衣橱卡中。脚踝伤情只用于结构适配，不构成医疗建议。
            </div>
            {PROFILE_ROWS.map((row) => (
              <div key={row.label} className="glass flex items-center justify-between rounded-xl px-4 py-3">
                <div className="flex items-center gap-2">
                  <span className="text-sm text-[var(--color-text-muted)]">{row.label}</span>
                  {row.sensitive && (
                    <span className="rounded bg-[var(--color-surface-raised)] px-1.5 py-0.5 text-[10px] text-[var(--color-state-unknown)]">
                      敏感·仅本地会话
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm text-[var(--color-text-primary)]">{row.value}</span>
                  <span className="rounded-full bg-[var(--color-surface-raised)] px-2 py-1 text-[11px] text-[var(--color-text-muted)]">演示只读</span>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="flex flex-col gap-2">
            <div className="mb-2 rounded-lg bg-[var(--color-surface-raised)] p-3 text-xs leading-5 text-[var(--color-text-muted)]">
              衣橱状态驱动「该不该买」。下方是本地预览；要生成真实的新决策事件，请回工作台使用衣橱胶囊。
            </div>
            {WARDROBE_ROWS.map((row) => (
              <div key={row.name} className="glass flex items-center justify-between rounded-xl px-4 py-3">
                <div>
                  <div className="text-sm text-[var(--color-text-primary)]">{row.name}</div>
                  <div className="mt-0.5 text-xs text-[var(--color-text-muted)]">{row.meta}</div>
                </div>
                <span className="rounded-full bg-[var(--color-surface-raised)] px-2 py-1 text-[10px] text-[var(--color-text-muted)]">{row.type}</span>
              </div>
            ))}
            <div className="glass mt-2 rounded-xl border-l-2 border-[var(--color-state-warning)] p-4">
              <div className="mb-2 text-xs text-[var(--color-text-muted)]">旧鞋磨损胶囊（D24-A 反向分支）</div>
              <div className="flex items-center gap-3">
                <button
                  onClick={() => setTread(tread === 15 ? 80 : 15)}
                  className="focus-ring rounded-full border border-[var(--color-state-warning)] px-3 py-1 text-xs text-[var(--color-state-warning)] transition-colors hover:bg-[var(--color-state-warning)] hover:text-[var(--color-text-onaccent)]"
                >
                  {tread === 15 ? "磨损严重(买) ⇄ 切换到胎纹健康" : "胎纹健康(不买) ⇄ 切换到磨损严重"}
                </button>
                <span className="text-xs text-[var(--color-text-muted)]">
                  当前：胎纹 {tread}% → {tread === 15 ? "有缺口·建议买" : "不建议买·保留预算"}
                </span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

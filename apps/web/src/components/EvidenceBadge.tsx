"use client";

/**
 * 证据来源徽章（v1.1 字段级 provenance 的界面兑现）。
 * 每张证据卡自带来源徽章——评委截图单卡也完整。
 */

const PROVENANCE_META: Record<string, { label: string; color: string }> = {
  official_snapshot: { label: "官方快照", color: "#82b4ff" },
  manual_snapshot: { label: "人工快照", color: "#65d6a4" },
  synthetic_review: { label: "模拟评价", color: "#f5c66d" },
  expert_assessment: { label: "人工研判", color: "#c5a8ff" },
  derived_rule: { label: "规则计算", color: "#72e4cd" },
  user_input: { label: "用户输入", color: "#aab5c6" },
};

/** evidence_id 前缀 → provenance 推断（与后端数据模型一致） */
export function provenanceOf(evidenceId: string): string {
  if (evidenceId.startsWith("sku:")) return "manual_snapshot";
  if (evidenceId.startsWith("prod:")) return "expert_assessment";
  if (evidenceId.startsWith("rev:")) return "synthetic_review";
  if (evidenceId.startsWith("rule:")) return "derived_rule";
  if (evidenceId.startsWith("ward:")) return "user_input";
  if (evidenceId.startsWith("user:")) return "user_input";
  if (evidenceId.startsWith("price:")) return "derived_rule";
  return "derived_rule";
}

export default function EvidenceBadge({ evidenceId }: { evidenceId: string }) {
  const key = provenanceOf(evidenceId);
  const meta = PROVENANCE_META[key];
  return (
    <span
      className="inline-flex items-center gap-1 rounded px-1 py-px text-[9px]"
      style={{ background: `${meta.color}18`, color: meta.color }}
      title={`${meta.label} · ${evidenceId}`}
    >
      {meta.label}
    </span>
  );
}

export function EvidenceBadgeList({ ids }: { ids: string[] }) {
  const unique = [...new Set(ids.map(provenanceOf))];
  return (
    <span className="inline-flex gap-1">
      {unique.slice(0, 3).map((key) => {
        const meta = PROVENANCE_META[key];
        return (
          <span
            key={key}
            className="inline-flex items-center rounded px-1 py-px text-[9px]"
            style={{ background: `${meta.color}18`, color: meta.color }}
          >
            {meta.label}
          </span>
        );
      })}
    </span>
  );
}

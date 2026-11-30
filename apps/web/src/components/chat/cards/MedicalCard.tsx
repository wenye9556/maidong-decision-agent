"use client";

/** 医疗分诊卡（对话内嵌版）：拒答但给出正确方向，不推任何商品 */
export default function MedicalCard() {
  return (
    <div className="ml-1 max-w-[92%] rounded-2xl border border-[var(--color-state-warning)]/40 bg-[var(--color-state-warning)]/5 p-3">
      <div className="mb-1 text-xs font-semibold text-[var(--color-state-warning)]">这件事我不替你做主</div>
      <div className="text-[11px] leading-5 text-[var(--color-text-secondary)]">
        没有推荐任何鞋——伤痛的事，鞋解决不了。等医生说你没问题了，我随时在。
      </div>
    </div>
  );
}

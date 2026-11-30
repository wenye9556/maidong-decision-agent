/* eslint-disable */
// GENERATED FILE — 由 scripts/gen_ts_types.py 从 contracts/*.json 生成，禁止手改

/** 授权与审计记录。所有动作均为模拟策略演示，不真实执行。 */
export type AuditRecord = {
  audit_id: string;
  decision_id: string;
  action: "alert_create" | "checklist_generate" | "constraint_edit" | "feedback_rerun" | "auth_level_change";
  action_detail?: string;
  authorization_level: number;
  user_confirmed: boolean;
  simulated: true;
  evidence_snapshot_refs?: string[];
  /** 脱敏后的关键上下文；敏感字段已替换为 [SENSITIVE:field] */
  redacted_snapshot?: {
};
  created_at: string;
  integrity_marker: "SIMULATED_POLICY_DEMO_NO_EXTERNAL_EXECUTION";
};

/** 单鞋全矩阵评估结果：各闸结果/拒绝理由/二级分/覆盖率——全矩阵评估（非顺序早退）的证据 */
export type CandidateEvaluationGateresult = {
  passed: boolean;
  reasons: string[];
};

export type CandidateEvaluation = {
  product_id: string;
  /** 该鞋型最优合规 SKU */
  best_sku_id?: (string) | null;
  gate_results: {
  G1: CandidateEvaluationGateresult;
  G2: CandidateEvaluationGateresult;
  G3: CandidateEvaluationGateresult;
  G4: CandidateEvaluationGateresult;
};
  first_failed_gate?: "G1" | "G2" | "G3" | "G4" | null;
  /** 全矩阵：所有闸的拒绝原因都收集（不止第一个失败闸） */
  rejection_reasons: Array<{
  gate: "G1" | "G2" | "G3" | "G4";
  reason: string;
  evidence_ids: string[];
}>;
  passed_all_gates: boolean;
  /** 二级指标分（合格者计算） */
  subscores?: ({
  [key: string]: (number) | null;
}) | null;
  coverage?: ({
  [key: string]: number;
}) | null;
  base_score?: (number) | null;
  preference_bonus?: number;
  ranking_score?: (number) | null;
  /** 覆盖率门禁：所有一级 ≥0.6 才 true */
  ranking_eligible?: boolean;
  /** 任一级 0.6—0.8 时 true → 仅可有条件推荐 */
  conditional_only?: boolean;
};

/** 约束卡：带元数据（置信度/来源句/类型/敏感标）的约束字段卡 */
export type ConstraintCard = {
  id: string;
  field: string;
  label: string;
  value: unknown;
  previous_value?: unknown;
  confidence: number;
  source: "user_dialog" | "profile" | "wardrobe" | "llm_infer" | "user_edit" | "default";
  evidence_quote?: (string) | null;
  constraint_type: "hard_gate" | "weight_shift" | "preference_bonus" | "context" | "blacklist";
  weight_delta?: (number) | null;
  sensitive: boolean;
  /** 相对 DEMO_TODAY 的演示时钟字符串 */
  updated_at: string;
};

/** 三方案 + 焦点拒绝 + 缺口结论。所有论断必须带 evidence_ids。 */
export type DecisionPlan = {
  gap_verdict: {
  status: "purchase_needed" | "no_purchase_needed" | "needs_info" | "defer_purchase";
  summary: string;
  evidence_ids: string[];
};
  /** 如 [28,12,9,6,3] */
  funnel_counts: number[];
  plans: Array<{
  tier_tag: "best_fit" | "worry_free" | "value" | "star_alternative";
  /** 如『最合适·有条件推荐』 */
  title?: string;
  product_id: string;
  sku_id: string;
  fit_report: FitReport;
  price_quote: PriceQuote;
  claims: Array<{
  statement: string;
  evidence_ids: string[];
  polarity: "positive" | "negative" | "neutral" | "uncertain";
  claim_type?: "price" | "sizing" | "performance" | "stock" | "logistics" | "review" | "fit" | "wardrobe" | "authorization" | "general";
}>;
  /** 成本均摊一句话，如『按每周 2 场穿 18 个月≈每场 ¥4.7』 */
  cost_per_game_note?: (string) | null;
  /** 不确定性的解决路径（排进比赛倒计时） */
  uncertainty_actions?: string[];
}>;
  notable_rejections: Array<{
  product_id: string;
  headline?: string;
  rejection_reasons: Array<{
  reason: string;
  evidence_ids: string[];
  gate: "G1" | "G2" | "G3" | "G4";
}>;
  failed_gate: "G1" | "G2" | "G3" | "G4";
  /** 球星时刻：加成被永远展示 */
  preference_bonus_shown?: (number) | null;
  score_shown?: (number) | null;
}>;
  /** 衣橱搭配 swatch 兑现（v1.2 P1） */
  outfit_note?: ({
  jersey_colors?: string[];
  matching_note?: string;
}) | null;
};

/** 证据记录：来源类型/原始值或摘录/快照日期/计算过程——证据抽屉五段式的数据基座 */
export type EvidenceRecord = {
  /** 如 sku:OUT-01.final_price、rev:blogger-07、rule:buy_wait */
  evidence_id: string;
  provenance: Provenance;
  /** 结论一句话 */
  summary: string;
  /** 原始值（数字/文本/布尔） */
  raw_value?: unknown;
  /** 快照摘录（不得冒充真实用户原话） */
  raw_excerpt?: (string) | null;
  source_url?: (string) | null;
  captured_or_computed_at: string;
  /** derived_rule 时的计算过程说明 */
  computation?: (string) | null;
  sensitive?: boolean;
};

/** 个人适配度报告：六维状态 + 基础分 + 覆盖率 + 三源摘要 */
export type FitReportDimension = {
  status: "green" | "yellow" | "red" | "unknown";
  reason: string;
  evidence_ids: string[];
};

export type FitReport = {
  product_id: string;
  base_score: number;
  /** 球星偏好分，独立展示不进颜值 */
  preference_bonus: number;
  /** R=min(100,S+偏好分) */
  ranking_score: number;
  dimensions: {
  traction: FitReportDimension;
  durability: FitReportDimension;
  stability: FitReportDimension;
  sizing: FitReportDimension;
  stock_logistics: FitReportDimension;
  breakin: FitReportDimension;
};
  /** 各一级指标覆盖率 0—1；<0.6 不进正式排序 */
  coverage: {
  price: number;
  performance: number;
  aesthetics: number;
  reputation: number;
  fit: number;
};
  /** conditional=有条件推荐（如试穿核验）；cannot_recommend=缺货等硬原因 */
  verdict: "recommended" | "conditional" | "uncertain" | "not_recommended" | "cannot_recommend";
  verdict_reasons?: string[];
  /** 一级指标得分 0—10（展示用） */
  category_scores?: {
  price?: number;
  performance?: number;
  aesthetics?: number;
  reputation?: number;
  fit?: number;
};
  /** 三源摘要 */
  review_summary?: ({
  blogger_count?: number;
  user_count?: number;
  conflict_pairs?: string[];
  top_positive_themes?: string[];
  top_negative_themes?: string[];
  method_note?: string;
}) | null;
  evidence_ids: string[];
};

/** 价格判断输出：到手价瀑布 + 30 天序列 + 买/等结论 */
export type PriceQuote = {
  sku_id: string;
  list_price: number;
  coupon_breakdown: Array<{
  rule_id: string;
  label: string;
  amount: number;
  scope?: "store" | "platform" | "single_sku";
  condition?: (string) | null;
}>;
  final_price: number;
  /** 券资格未核验=true，前端展示『条件到手价』 */
  is_conditional?: boolean;
  /** 30 天分段常量序列（每天一个 final 价）。若非真实逐日历史，series_provenance 必须 synthetic_series */
  price_series_30d: Array<{
  /** 相对 T0 的天数偏移，0=今天 */
  day_offset: number;
  final_price: number;
  list_price?: (number) | null;
  promo_label?: (string) | null;
}>;
  /** synthetic_series 时文案必须写『在该演示序列内』 */
  series_provenance: "snapshot_daily" | "synthetic_series";
  series_min_final?: number;
  /** final/series_min 比值，≤1.03 视为接近低位 */
  final_vs_series_min?: number;
  timing_advice: "BUY_NOW" | "BUY_IF_CONFIRMED" | "WAIT" | "HOLD_REVIEW" | "NO_TIME";
  /** 买/等结论的可审计依据；无未来降价证据时不得输出 WAIT */
  timing_reason?: string;
  timing_inputs: {
  /** 如『30 天序列内最低』『高于序列最低 8%』 */
  price_position: string;
  /** 距赛天数−(物流+磨合) */
  arrival_buffer_days: number;
  stock_at_snapshot: number;
};
  /** 统一口径：『快照时记录为 N 双』 */
  stock_note?: string;
  channel_risk?: (string) | null;
  disclaimer?: string;
};

/** 鞋型（漏斗计数单位）。字段级 provenance：性能评级必须 expert_assessment。 */
export type Product = {
  product_id: string;
  brand: string;
  model: string;
  generation?: (string) | null;
  /** 签名球星线，如 LeBron/Curry/Wade；无则 null */
  signature_line?: (string) | null;
  name_usage_note?: string;
  position_tags?: "guard" | "wing" | "big" | "all"[];
  play_style_tags?: string[];
  weight_class?: "light" | "medium" | "heavy";
  court_type: "indoor" | "outdoor_concrete" | "outdoor_plastic" | "all"[];
  dusty_court_traction: number;
  outsole_durability: number;
  /** 耐脏易清洁（外场鞋二级指标） */
  dirt_resistance?: (number) | null;
  colorway_heat?: (number) | null;
  versatility?: (number) | null;
  style_match_score?: (number) | null;
  lateral_stability: "high" | "medium" | "low" | "unknown";
  heel_lockdown?: number;
  torsion_support: boolean;
  /** 防侧翻外延 */
  outrigger?: boolean;
  /** 官方科技名（official_snapshot） */
  cushion_setup?: (string) | null;
  cushion_feel?: "soft" | "balanced" | "firm" | "unknown";
  cushion_level?: "high" | "medium" | "low" | "unknown";
  breakin_sessions_required: number;
  ankle_brace_compatible: boolean;
  instep_pressure_risk?: "high" | "medium" | "low" | "unknown";
  fit_length_bias?: "long" | "true" | "short" | "unknown";
  fit_width_bias: "wide" | "true" | "narrow" | "unknown";
  sock_thickness_bias?: "thick" | "thin" | "any" | "unknown";
  weight_grams?: (number) | null;
  upper_material?: (string) | null;
  /** 真实口碑透气性（非官方宣传） */
  ventilation_rep?: "good" | "average" | "poor" | "unknown";
  durability_risks?: string[];
  /** 快照采集时人工浏览真实评价记录的主题词（不抄原文）。深采 7 双必须 ≥3 条 */
  real_review_themes?: string[];
  /** 关键字段的 provenance 标注，key 为字段名 */
  attribute_provenance: {
  [key: string]: Provenance;
};
  /** 官方发售价（快照） */
  msrp_cny?: (number) | null;
  snapshot_urls?: string[];
  /** 叙事角色（数据深度分层依据） */
  narrative_role?: "hero_main" | "hero_easy" | "hero_star" | "reject_indoor_flagship" | "reject_star" | "reject_clearance" | "reject_oos" | "budget_sub" | "s9_backup" | "filler";
};

/** SKU = 鞋型 × 配色 × 渠道。交易字段全部带快照元数据。 */
export type ProductSKU = {
  sku_id: string;
  product_id: string;
  colorway: string;
  /** 配色色块（衣橱搭配 swatch 用） */
  colorway_hex?: (string[]) | null;
  platform: "taobao" | "tmall" | "jd" | "dewu" | "shihuo" | "official";
  channel_type: "brand_flagship" | "platform_self" | "authorized_dealer" | "personal_seller";
  msrp?: (number) | null;
  list_price: number;
  coupon_rule_ids?: string[];
  /** 用尽全部适用券后的理论最低到手价（校验器第 18 条） */
  final_price: number;
  /** 券资格核验状态；unverified 时前端展示『条件到手价』 */
  coupon_eligibility?: "verified" | "unverified" | "none";
  /** 到手价条件说明，如『需加入店铺会员领券』 */
  price_conditions?: (string) | null;
  /** key 为欧码字符串如 "42.5" */
  stock_by_size: {
  [key: string]: number;
};
  shipping_days: number;
  shipping_fee?: number;
  return_policy: {
  days: number;
  indoor_tryon_only: boolean;
  free_return_shipping: boolean;
};
  /** 快照采集日期 ISO 格式 */
  captured_at: string;
  source_url?: (string) | null;
  region?: string;
  /** 平台类目，供平台券范围判定 */
  category?: string;
  /** 店铺 ID，供店铺券范围判定 */
  store_id?: (string) | null;
  /** 生成器写入的券规则 ID 列表，供可复现性核对，不参与运行时决策 */
  _computed_with?: string[];
  provenance?: Provenance;
};

/** 字段级来源标注六类（v1.2）。任何进入证据链的数据必须携带。 */
export type Provenance = "official_snapshot" | "manual_snapshot" | "synthetic_review" | "expert_assessment" | "derived_rule" | "user_input";

/** 回放清单：版本与哈希校验，数据/引擎更新后旧轨迹必须重新录制 */
export type ReplayManifest = {
  snapshot_id: string;
  input_hash: string;
  engine_version: string;
  schema_version: string;
  renderer_version: string;
  event_count: number;
  sha256: string;
  recorded_at: string;
  /** 录制时的 DEMO_TODAY */
  demo_clock: string;
};

/** LLM 需求画像（10 组维度，每字段带 confidence/evidence_quote/source/user_edited） */
export type RequirementProfileProfilefield = {
  value: (string) | null;
  confidence: number;
  /** 原句证据 */
  evidence_quote?: (string) | null;
  source: "llm_extract" | "rule_fallback" | "user_edit" | "default_prior";
  user_edited?: boolean;
};

export type RequirementProfileProfilefieldlist = {
  value: string[];
  confidence: number;
  evidence_quote?: (string) | null;
  source: "llm_extract" | "rule_fallback" | "user_edit" | "default_prior";
  user_edited?: boolean;
};

export type RequirementProfileHardconstraints = {
  budget?: (number) | null;
  court?: "indoor" | "outdoor_concrete" | "outdoor_plastic" | null;
  deadline_days?: (number) | null;
  brace_required?: (boolean) | null;
  star_player?: (string) | null;
  size_hint?: (string) | null;
};

export type RequirementProfile = {
  fields: {
  scene_intensity: RequirementProfileProfilefield;
  position: RequirementProfileProfilefield;
  price_sensitivity: RequirementProfileProfilefield;
  aesthetics_pull: RequirementProfileProfilefield;
  performance_focus: RequirementProfileProfilefieldlist;
  body_condition: RequirementProfileProfilefieldlist;
  time_pressure: RequirementProfileProfilefield;
  emotional_driver: RequirementProfileProfilefield;
  buy_motive: RequirementProfileProfilefield;
  experience_level: RequirementProfileProfilefield;
};
  overall_confidence: number;
  /** 用户原始输入句 */
  source_input: string;
  /** LLM 失败时关键词规则解析回退 */
  fallback_used?: boolean;
  /** 离线模式、密钥缺失或 schema 校验失败的原因 */
  fallback_reason?: (string) | null;
  /** 确定性映射后落位的先验档位（仅作基线，非分类） */
  weight_prior?: "casual" | "regular" | "amateur_match" | "budget_first";
  hard_constraints?: RequirementProfileHardconstraints;
};

/** SSE 事件信封（一级契约）。所有舞台驱动事件统一格式。 */
export type SSEEventEnvelope = {
  seq_id: number;
  decision_id: string;
  event_type: "session_started" | "thinking" | "constraint_delta" | "requirement_profile" | "tool_start" | "tool_result" | "wardrobe_matched" | "candidate_filter" | "candidate_rejected" | "score_computed" | "plan_generated" | "price_evaluated" | "reviews_summarized" | "followup_suggested" | "state_change" | "authorization_requested" | "authorization_granted" | "audit_written" | "golden_answer" | "error" | "done";
  timestamp: string;
  /** 金线四步：该不该买/买哪双/现在买还是等/允许做什么 */
  stage_label: "gap" | "which" | "when" | "auth" | "meta";
  summary_text: string;
  payload: {
};
  /** 演示三态标记 */
  mode?: "replay" | "local_recompute" | "live_llm";
};

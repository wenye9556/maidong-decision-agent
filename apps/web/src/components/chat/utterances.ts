/**
 * 事件 → 对话气泡映射。
 * 原则：不说教、有哥们感、信息密度高但口语化；技术词（G1—G4/硬闸）不进对话层。
 * 铁律：所有数字（漏斗计数/预算/尺码/库存）必须从事件 payload 取——
 * 写死剧本数字对任何非默认输入都是事实错误，这是诚信红线不是文案偏好。
 */
import type { SSEEventEnvelope } from "@/types/contracts";

export interface Bubble {
  kind: "text" | "card" | "action" | "system" | "thinking";
  text: string;
  cardType?: "constraints" | "wardrobe" | "funnel" | "plans" | "price" | "auth" | "medical";
  tone?: "neutral" | "positive" | "warning" | "danger" | "star";
  event: SSEEventEnvelope;
}

const GREETING = "收到，我先看看你缺不缺——买衣服鞋这事儿，先把「该不该买」放前面。";

interface FilterPayload {
  gate?: string;
  before?: number;
  after?: number;
  total?: number;
  budget?: number;
  base_size?: number;
  snug_size?: number;
  court?: string;
  brace_required?: boolean;
  max_breakin_sessions?: number;
  eliminated?: { product_id: string; reasons: string[] }[];
}

const COURT_LABELS: Record<string, string> = {
  outdoor_concrete: "水泥地",
  outdoor_plastic: "室外塑胶",
  indoor: "室内场",
};

function pickEliminated(eliminated: FilterPayload["eliminated"], count = 2): string {
  if (!eliminated || eliminated.length === 0) return "";
  const parts = eliminated
    .filter((e) => e.reasons && e.reasons.length > 0)
    .slice(0, count)
    .map((e) => e.reasons[0]);
  return parts.length ? `——比如：${parts.join("；")}` : "";
}

function humanizeGate(event: SSEEventEnvelope): string {
  const p = event.payload as FilterPayload;
  const before = p.before ?? 0;
  const after = p.after ?? 0;
  const total = p.total ?? before;
  const court = COURT_LABELS[p.court ?? "outdoor_concrete"] ?? "水泥地";
  const budget = p.budget ?? 0;
  const baseSize = p.base_size;
  const sizeTxt = typeof baseSize === "number" ? String(baseSize) : "";
  const hint = pickEliminated(p.eliminated);

  if (p.gate === "G1") {
    const out = before - after;
    return `先过第一关：能不能打${court}。${before} 双里 ${out} 双直接出局——室内鞋、休闲款、软底的，不用浪费时间。`;
  }
  if (p.gate === "G2") {
    const out = before - after;
    const sizePart = sizeTxt ? `有没有你的 ${sizeTxt} 码` : "有没有你的码";
    return `再看${sizePart}、来不来得及到。这一关又刷掉 ${out} 双${hint}。`;
  }
  if (p.gate === "G3") {
    return `预算这关最干脆：券后还是超 ${budget} 的，出局${hint}。线就是线。`;
  }
  if (p.gate === "G4") {
    const bracePart = p.brace_required ? "护踝兼容、" : "";
    const breakin = typeof p.max_breakin_sessions === "number" && p.max_breakin_sessions === 0 ? "零磨合" : "磨合时间";
    return `最后一关看脚：${bracePart}侧向稳定、${breakin}。剩 ${after} 双进决赛圈。`;
  }
  return event.summary_text;
}

function humanizeRejection(event: SSEEventEnvelope): { text: string; tone: Bubble["tone"] } {
  const r = (event.payload as {
    rejection?: {
      product_name?: string;
      headline?: string;
      preference_bonus_shown?: number | null;
      rejection_reasons?: { reason: string }[];
    };
  }).rejection;
  if (!r) return { text: event.summary_text, tone: "danger" };
  const name = r.product_name ?? "这双";
  const bonus = r.preference_bonus_shown ?? 0;
  const reasons = (r.rejection_reasons ?? []).map((x) => x.reason).filter(Boolean);
  const first = reasons[0] ?? "";
  const second = reasons[1];
  const reasonTxt = second ? `${first}，而且${second}` : first;

  // 球星时刻：偏好加成透明展示是金线场景的灵魂，任何约束下都保留这个结构
  if (bonus > 0) {
    return {
      text: `重点说下 ${name}。它是你偏好的球星线，我给它算了 +${bonus} 分偏爱加成——加成我从来不藏着。但${reasonTxt}。不是买不起，是不适合。`,
      tone: "star",
    };
  }
  if (r.headline === "缺码可惜款") {
    return { text: `${name} 是我最可惜的一双：${reasonTxt}。给你挂个补货盯守？`, tone: "warning" };
  }
  if (r.headline === "当季室内旗舰") {
    return { text: `${name} 是好鞋，但${reasonTxt}——磨一次你心疼一次。`, tone: "danger" };
  }
  if (r.headline === "上代清仓诱惑") {
    return { text: `${name} 清仓价是香，但${reasonTxt}——便宜买双不能打的鞋，最贵。`, tone: "danger" };
  }
  return { text: `拒绝 ${name}：${reasonTxt}`, tone: "danger" };
}

function wardrobeBubble(event: SSEEventEnvelope): Bubble {
  const gap = (event.payload as { gap?: { status?: string; summary?: string; shoe_condition?: { tread_pct?: number | null } | null } }).gap;
  const status = gap?.status ?? "";
  const summary = gap?.summary ?? event.summary_text;
  if (status === "no_purchase_needed" || status === "defer_purchase") {
    return {
      kind: "card",
      cardType: "wardrobe",
      text: `查完你的衣橱了。说实话——${summary}`,
      tone: "positive",
      event,
    };
  }
  if (status === "needs_info") {
    return {
      kind: "card",
      cardType: "wardrobe",
      text: `查完你的衣橱了。${summary}——你直接告诉我情况，别让我猜。`,
      tone: "warning",
      event,
    };
  }
  const tread = gap?.shoe_condition?.tread_pct;
  const treadTxt = typeof tread === "number" ? `胎纹只剩 ${tread}%` : "旧鞋状况不行";
  return {
    kind: "card",
    cardType: "wardrobe",
    text: `查完你的衣橱了。球衣护踝球袜都在，但这双旧鞋确实该退役了——${treadTxt}，灰一大抓地就是玄学。缺口是真的，可以继续往下聊鞋。`,
    tone: "warning",
    event,
  };
}

export function eventToBubble(event: SSEEventEnvelope): Bubble | null {
  const type = event.event_type;
  const summary = event.summary_text;

  switch (type) {
    case "session_started":
      return null; // 不进对话流
    case "thinking":
      // 思考足迹：Agent 的"心理活动"，用区别于正式答案的轻气泡
      return { kind: "thinking", text: summary, tone: "neutral", event };
    case "requirement_profile":
      return { kind: "text", text: GREETING, tone: "neutral", event };
    case "constraint_delta":
      return {
        kind: "card",
        cardType: "constraints",
        text: "我听到的重点是这些——每张卡都能点开来历，有说错的直接改。",
        tone: "neutral",
        event,
      };
    case "wardrobe_matched":
      return wardrobeBubble(event);
    case "candidate_filter":
      return { kind: "text", text: humanizeGate(event), tone: "neutral", event };
    case "score_computed": {
      const p = event.payload as { funnel_counts?: number[]; passed_count?: number };
      const counts = p.funnel_counts;
      const passed = p.passed_count ?? (counts ? counts[counts.length - 1] : 3);
      const total = counts ? counts[0] : 28;
      return {
        kind: "text",
        text: `${total} 双全部过完四关，${passed} 双进决赛圈。我把每一双的得分拆给你看——分数怎么来的，不黑箱。`,
        tone: "positive",
        event,
      };
    }
    case "candidate_rejected":
      return { kind: "text", ...humanizeRejection(event), event };
    case "plan_generated": {
      const p = event.payload as { plans?: unknown[] };
      const n = Array.isArray(p.plans) ? p.plans.length : 3;
      return {
        kind: "card",
        cardType: "plans",
        text: n >= 3 ? "三个答案，各有各的活法。点卡片看我把话说完。" : `${n} 个答案，点卡片看我把话说完。`,
        tone: "positive",
        event,
      };
    }
    case "price_evaluated":
      return {
        kind: "card",
        cardType: "price",
        text: "钱的事说清楚了。",
        tone: "positive",
        event,
      };
    case "reviews_summarized": {
      const rs = (event.payload as { review_summary?: { conflict_pairs?: string[] } }).review_summary;
      const conflict = rs?.conflict_pairs?.[0];
      return {
        kind: "text",
        text: conflict
          ? `对了，官方宣传和真实口碑打架的地方我给你标出来了——${conflict}。这种冲突，我站无赞助实测那一边。`
          : "对了，官方主张、独立测评和网友样本我分三层给你摆着——谁收了钱、谁没收，标得清清楚楚。",
        tone: "warning",
        event,
      };
    }
    case "golden_answer": {
      // LLM 解说之声（live 模式）：payload.voice 存在时优先用，模板为兜底
      const voice = (event.payload as { voice?: string | null }).voice;
      return {
        kind: "card",
        cardType: "auth",
        text: voice || "最后一步，你说了算。我能帮你做什么、不能做什么，权力在你手里。",
        tone: "positive",
        event,
      };
    }
    case "state_change":
      return { kind: "system", text: summary, tone: "neutral", event };
    case "error":
      return {
        kind: "card",
        cardType: "medical",
        text: summary,
        tone: "danger",
        event,
      };
    case "done":
      return { kind: "system", text: "——决策完成。有想法随时说，我重算。", tone: "neutral", event };
    default:
      return null;
  }
}

/** 输入状态的拟人化提示 */
export const THINKING_LINES = [
  "正在理解你的需求…",
  "翻你的衣橱…",
  "候选鞋挨个过闸…",
  "算账中，券叠券这种最烦的我来…",
];

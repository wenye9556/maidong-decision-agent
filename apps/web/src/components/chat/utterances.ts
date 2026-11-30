/**
 * 事件 → 对话气泡映射。
 * 原则：不说教、有哥们感、信息密度高但口语化；技术词（G1—G4/硬闸）不进对话层。
 * 每个气泡仍可点开看证据——口语是表皮，证据链在底下。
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

function humanizeGate(summary: string): string {
  // "G1 场地/场景：28 → 12" → 人话
  if (summary.includes("G1")) return "先过第一关：能不能打水泥地。28 双里 16 双直接出局——室内鞋、休闲款、软底的，不用浪费时间。";
  if (summary.includes("G2")) return "再看有没有你的码、来不来得及到。又少 3 双—— Witness 8 EP 其实性能口碑都好，但 42.5 全渠道没货，没办法，先记着。";
  if (summary.includes("G3")) return "预算这关最干脆：券后还是超 800 的，出局。驭帅 20 就差 49 块，但线就是线。";
  if (summary.includes("G4")) return "最后一关看脚：护踝兼容、侧向稳定、磨合时间。剩 3 双进决赛圈。";
  return summary;
}

function humanizeRejection(event: SSEEventEnvelope): { text: string; tone: Bubble["tone"] } {
  const r = (event.payload as { rejection?: { product_name?: string; preference_bonus_shown?: number | null; rejection_reasons?: { reason: string }[] } }).rejection;
  if (!r) return { text: event.summary_text, tone: "danger" };
  const name = r.product_name ?? "这双";
  const bonus = r.preference_bonus_shown ?? 0;
  const reason = r.rejection_reasons?.[0]?.reason ?? event.summary_text;

  if (name.includes("LeBron 23")) {
    return {
      text: `重点说下 ${name}。你是老詹粉丝，我给它算了 +${bonus} 分偏爱加成——加成我从来不藏着。但泡棉外底打水泥地是真烧钱，而且鞋内空间放不下你的硬护踝。799 卡着预算线又如何——不是买不起，是不适合。`,
      tone: "star",
    };
  }
  if (name.includes("GT Cut")) {
    return { text: `${name} 是好鞋，但它是给木地板生的。水晶底上水泥地，磨一次你心疼一次。`, tone: "danger" };
  }
  if (name.includes("Why Not")) {
    return { text: `${name} 清仓价是香，但防侧翻是上个时代的东西，中底也衰减了——便宜买双不能打的鞋，最贵。`, tone: "danger" };
  }
  if (name.includes("Witness")) {
    return { text: `${name} 是我最可惜的一双：外场口粮鞋，耐磨没对手，但 42.5 全渠道没货。给你挂个补货盯守？`, tone: "warning" };
  }
  return { text: `拒绝 ${name}：${reason}`, tone: "danger" };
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
    case "wardrobe_matched": {
      const noBuy = summary.includes("不建议买");
      return {
        kind: "card",
        cardType: "wardrobe",
        text: noBuy
          ? "查完你的衣橱了。说实话——这次我劝你别买。"
          : "查完你的衣橱了。球衣护踝球袜都在，但这双旧鞋确实该退役了——胎纹只剩 15%，水泥地灰一大，抓地就是玄学。缺口是真的，可以继续往下聊鞋。",
        tone: noBuy ? "positive" : "warning",
        event,
      };
    }
    case "candidate_filter":
      return { kind: "text", text: humanizeGate(summary), tone: "neutral", event };
    case "score_computed":
      return { kind: "text", text: "28 双全部过完四关，3 双进决赛圈。我把每一双的得分拆给你看——分数怎么来的，不黑箱。", tone: "positive", event };
    case "candidate_rejected":
      return { kind: "text", ...humanizeRejection(event), event };
    case "plan_generated":
      return {
        kind: "card",
        cardType: "plans",
        text: "三个答案，各有各的活法。点卡片看我把话说完。",
        tone: "positive",
        event,
      };
    case "price_evaluated":
      return {
        kind: "card",
        cardType: "price",
        text: "钱的事说清楚了。",
        tone: "positive",
        event,
      };
    case "reviews_summarized":
      return {
        kind: "text",
        text: "对了，官方宣传和真实口碑打架的地方我给你标出来了——官方说透气升级，但水泥地实战 45 分钟后闷脚是真实反馈。这种冲突，我站无赞助实测那一边。",
        tone: "warning",
        event,
      };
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
  "28 双挨个过闸…",
  "算账中，券叠券这种最烦的我来…",
];

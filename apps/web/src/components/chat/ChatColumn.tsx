"use client";

import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useDecisionStore } from "@/lib/store";
import { eventToBubble, THINKING_LINES, type Bubble } from "@/components/chat/utterances";
import ConstraintCardStack from "@/components/chat/cards/ConstraintCardStack";
import WardrobeCard from "@/components/chat/cards/WardrobeCard";
import PlansCard from "@/components/chat/cards/PlansCard";
import PriceCard from "@/components/chat/cards/PriceCard";
import AuthCard from "@/components/chat/cards/AuthCard";
import MedicalCard from "@/components/chat/cards/MedicalCard";

const DEMO_INPUT = "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋";

const TONE_STYLES: Record<string, string> = {
  neutral: "bg-[#141f2e] text-[#f2f6fb]",
  positive: "bg-[#65d6a4]/10 border border-[#65d6a4]/30 text-[#f2f6fb]",
  warning: "bg-[#f5c66d]/10 border border-[#f5c66d]/30 text-[#f2f6fb]",
  danger: "bg-[#ff8e98]/10 border border-[#ff8e98]/30 text-[#f2f6fb]",
  star: "bg-[#c5a8ff]/10 border border-[#c5a8ff]/40 text-[#f2f6fb]",
};

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  bubble?: Bubble;
  text?: string;
}

export default function ChatColumn() {
  const [input, setInput] = useState(DEMO_INPUT);
  const [messages, setMessages] = useState<Message[]>([]);
  const [thinkingIdx, setThinkingIdx] = useState(0);
  const released = useDecisionStore((s) => s.released);
  const status = useDecisionStore((s) => s.status);
  const mode = useDecisionStore((s) => s.mode);
  const decisionId = useDecisionStore((s) => s.decisionId);
  const connect = useDecisionStore((s) => s.connect);
  const reset = useDecisionStore((s) => s.reset);
  const setError = useDecisionStore((s) => s.setError);
  const bottomRef = useRef<HTMLDivElement>(null);
  const seenSeq = useRef(0);

  // 事件流 → 气泡（增量）
  useEffect(() => {
    const fresh = released.filter((e) => e.seq_id > seenSeq.current);
    if (fresh.length === 0) return;
    seenSeq.current = Math.max(...fresh.map((e) => e.seq_id));
    const bubbles: Message[] = [];
    for (const event of fresh) {
      const bubble = eventToBubble(event);
      if (bubble) {
        bubbles.push({ id: `e-${event.seq_id}`, role: bubble.kind === "system" ? "system" : "assistant", bubble });
      }
    }
    if (bubbles.length) {
      setMessages((prev) => {
        const existing = new Set(prev.map((m) => m.id));
        return [...prev, ...bubbles.filter((b) => !existing.has(b.id))];
      });
    }
  }, [released]);

  // 自动滚到底部
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, status]);

  // 思考提示轮转
  useEffect(() => {
    if (status !== "connecting" && status !== "streaming") return;
    const timer = setInterval(() => setThinkingIdx((i) => (i + 1) % THINKING_LINES.length), 2400);
    return () => clearInterval(timer);
  }, [status]);

  const start = async (text?: string) => {
    const content = (text ?? input).trim();
    if (!content) return;
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text: content }]);
    seenSeq.current = 0;
    try {
      const response = await fetch("/api/decisions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ input: content, mode }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "无法创建决策");
      if (data.triage === "medical") {
        // 医疗分诊的事件流走同样管道，气泡会自然呈现
      }
      reset();
      connect(data.decision_id);
    } catch (error) {
      setError(error instanceof Error ? error.message : "本地服务连接失败");
    }
  };

  const interrupt = async () => {
    const content = input.trim();
    if (!content || !decisionId) return;
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text: content }]);
    setInput("");
    // 插话路由：规则匹配优先（离线可用），未来可接 LLM 约束重抽取
    const lower = content.toLowerCase();
    let patch: Record<string, unknown> | null = null;
    if (/(太贵|便宜点|预算.*(降|减)|钱不够)/.test(content)) patch = { budget: 450 };
    else if (/(不想磨合|零磨合|马上穿|直接打)/.test(content)) patch = { max_breakin_sessions: 0 };
    else if (/(不戴护踝|不用护踝|摘了护踝)/.test(content)) patch = { brace_required: false };
    else if (/(明天|下周).*?(比赛|要打|要用)/.test(content)) patch = { shipping_days_max: 1 };
    else if (/胎纹|旧鞋/.test(content) && /(好|健康|能穿)/.test(content)) patch = { wardrobe_tread_override: 80 };

    if (patch) {
      try {
        const response = await fetch(`/api/decisions/${decisionId}/constraints`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ patch }),
        });
        const data = await response.json();
        if (data.decision_id) {
          seenSeq.current = 0;
          reset();
          connect(data.decision_id);
        }
      } catch {
        setError("重算失败，稍后再试");
      }
    } else {
      // 未识别的插话：诚实回应而不是假装理解
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: "这个我暂时只会按约束重算来回应——你可以说「太贵了」「不想磨合」「不戴护踝」「明天就要」，或者直接改上面的卡片。自由闲聊的完整理解在路上。",
        },
      ]);
    }
  };

  const isFirstRun = messages.length === 0;
  const busy = status === "connecting" || status === "streaming";

  return (
    <div className="flex h-full flex-col">
      {/* 对话流 */}
      <div className="flex-1 space-y-2.5 overflow-y-auto pb-3 pr-1">
        {isFirstRun && (
          <div className="glass rounded-2xl rounded-tl-sm p-4 text-sm leading-6 text-[#f2f6fb]">
            <div className="mb-1 flex items-center gap-2 text-xs text-[#72e4cd]">
              <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#72e4cd]" />
              买得明白
            </div>
            说吧，什么事。比赛、训练、随便玩玩都行——我先听你说，再决定要不要劝你花钱。
          </div>
        )}

        <AnimatePresence initial={false}>
          {messages.map((m) => {
            if (m.role === "user") {
              return (
                <motion.div
                  key={m.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-tr-sm bg-[#72e4cd] px-3.5 py-2 text-sm text-[#07120f]"
                >
                  {m.text}
                </motion.div>
              );
            }
            if (m.role === "system") {
              return (
                <motion.div key={m.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="text-center text-[10px] text-[#52677c]">
                  {m.bubble?.text ?? m.text}
                </motion.div>
              );
            }
            const bubble = m.bubble;
            if (!bubble) {
              return (
                <motion.div key={m.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="w-fit max-w-[92%] rounded-2xl rounded-tl-sm bg-[#141f2e] px-3.5 py-2 text-sm leading-6 text-[#f2f6fb]">
                  {m.text}
                </motion.div>
              );
            }
            // 思考足迹：轻量斜体气泡——这是 Agent 的心理活动，不是正式答案
            if (bubble.kind === "thinking") {
              return (
                <motion.div
                  key={m.id}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex items-center gap-2 pl-1 text-xs italic text-[#82b4ff]"
                >
                  <span className="inline-block h-1 w-1 animate-pulse rounded-full bg-[#82b4ff]" />
                  {bubble.text}
                </motion.div>
              );
            }
            const tone = TONE_STYLES[bubble.tone ?? "neutral"];
            return (
              <motion.div
                key={m.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.28, ease: [0.16, 1, 0.3, 1] }}
                className="flex flex-col gap-2"
              >
                <div className={`w-fit max-w-[92%] rounded-2xl rounded-tl-sm px-3.5 py-2 text-sm leading-6 ${tone}`}>
                  {bubble.text}
                </div>
                {bubble.cardType === "constraints" && <ConstraintCardStack />}
                {bubble.cardType === "wardrobe" && <WardrobeCard />}
                {bubble.cardType === "plans" && <PlansCard />}
                {bubble.cardType === "price" && <PriceCard />}
                {bubble.cardType === "auth" && <AuthCard />}
                {bubble.cardType === "medical" && <MedicalCard />}
              </motion.div>
            );
          })}
        </AnimatePresence>

        {busy && (
          <div className="flex items-center gap-2.5 text-xs text-[#8d9bad]">
            <span className="flex gap-1">
              {[0, 1, 2].map((i) => (
                <span key={i} className="inline-block h-1.5 w-1.5 animate-bounce rounded-full bg-[#72e4cd]" style={{ animationDelay: `${i * 150}ms` }} />
              ))}
            </span>
            {THINKING_LINES[thinkingIdx]}
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* 输入区 */}
      <div className="glass sticky bottom-0 rounded-2xl p-3">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              if (decisionId) interrupt();
              else start();
            }
          }}
          readOnly={mode === "replay" && isFirstRun}
          rows={2}
          placeholder={decisionId ? "接着说——「太贵了」「不想磨合」「不戴护踝」我都听得懂" : "说说你的场景…"}
          className="focus-ring w-full resize-none rounded-lg border border-[#52677c] bg-[#0f1724] p-2.5 text-sm leading-6 text-[#f2f6fb] read-only:opacity-80"
        />
        <div className="mt-2 flex items-center justify-between">
          <div className="text-[10px] text-[#8d9bad]">
            {mode === "replay" && isFirstRun ? "黄金输入锁定 · 切模式可编辑" : mode === "live_llm" ? "联网·LLM 理解 + 确定性引擎决策" : "本地规则解析"}
          </div>
          <button
            onClick={() => (decisionId ? interrupt() : start())}
            disabled={busy && !decisionId}
            className="focus-ring rounded-lg bg-[#72e4cd] px-4 py-1.5 text-sm font-semibold text-[#07120f] transition-transform hover:-translate-y-0.5 disabled:opacity-40"
          >
            {decisionId ? "发送" : status === "done" || status === "error" ? "开始" : busy ? "…" : "开始"}
          </button>
        </div>
      </div>
    </div>
  );
}

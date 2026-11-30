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
import FunnelMiniCard from "@/components/chat/cards/FunnelMiniCard";
import ProgressChain from "@/components/chat/ProgressChain";

const DEMO_INPUT = "下周六业余联赛，室外水泥地，预算 800，右脚踝旧伤，已有球衣护踝，帮我看看买不买新鞋";

/** 决策完成后的快捷插话——点一下就重算，不用打字 */
const DONE_CHIPS = ["太贵了", "不想磨合", "不戴护踝", "明天就要"];
/** 衣橱临界状态时 agent 主动给的事实确认 chips */
const NEEDS_INFO_CHIPS = ["胎纹还很健康", "确实磨平了"];

const TONE_STYLES: Record<string, string> = {
  neutral: "bg-[var(--color-surface-raised)] text-[var(--color-text-primary)]",
  positive: "bg-[var(--color-state-success)]/10 border border-[var(--color-state-success)]/30 text-[var(--color-text-primary)]",
  warning: "bg-[var(--color-state-warning)]/10 border border-[var(--color-state-warning)]/30 text-[var(--color-text-primary)]",
  danger: "bg-[var(--color-state-danger)]/10 border border-[var(--color-state-danger)]/30 text-[var(--color-text-primary)]",
  star: "bg-[var(--color-state-star)]/10 border border-[var(--color-state-star)]/40 text-[var(--color-text-primary)]",
};

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  bubble?: Bubble;
  text?: string;
}

/** 思考足迹的打字机渲染：逐字出现，让"思考"被看见而不是瞬间糊脸 */
function TypewriterText({ text, animate }: { text: string; animate: boolean }) {
  const [shown, setShown] = useState(animate ? 0 : text.length);
  useEffect(() => {
    if (!animate) {
      setShown(text.length);
      return;
    }
    if (shown >= text.length) return;
    const timer = setInterval(() => {
      setShown((n) => {
        if (n >= text.length) {
          clearInterval(timer);
          return n;
        }
        return n + 2;
      });
    }, 24);
    return () => clearInterval(timer);
  }, [animate, text, shown]);
  return (
    <>
      {text.slice(0, shown)}
      {shown < text.length && <span className="animate-pulse">▍</span>}
    </>
  );
}

export default function ChatColumn() {
  const [input, setInput] = useState("");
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
    setInput("");
    seenSeq.current = 0;
    try {
      const response = await fetch("/api/decisions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ input: content, mode }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "无法创建决策");
      reset();
      connect(data.decision_id);
    } catch (error) {
      setError(error instanceof Error ? error.message : "本地服务连接失败");
    }
  };

  const interrupt = async (text?: string) => {
    const content = (text ?? input).trim();
    if (!content || !decisionId) return;
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text: content }]);
    setInput("");
    // 自由文本插话统一走后端 /interrupt：LLM/规则重抽取 → 约束补丁 → fork 重算
    try {
      const response = await fetch(`/api/decisions/${decisionId}/interrupt`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: content }),
      });
      const data = await response.json();
      if (data.action === "recompute" && data.decision_id) {
        seenSeq.current = 0;
        reset();
        connect(data.decision_id);
      } else {
        setMessages((prev) => [
          ...prev,
          {
            id: `a-${Date.now()}`,
            role: "assistant",
            text: data.message || "这句我没接住——说说预算、尺码、场地、时间，或者直接点上面的卡片改。",
          },
        ]);
      }
    } catch {
      setError("重算失败，稍后再试");
    }
  };

  const send = () => {
    if (decisionId && status === "done") interrupt();
    else if (!decisionId) start();
    else interrupt();
  };

  const isFirstRun = messages.length === 0;
  const busy = status === "connecting" || status === "streaming";
  const lastAssistant = [...messages].reverse().find((m) => m.role !== "user");
  const showDoneChips = status === "done" && !isFirstRun;
  const hasNeedsInfo = messages.some((m) => m.bubble?.event.event_type === "state_change" && m.bubble.text.includes("信息不足"));

  return (
    <div className="flex h-full flex-col">
      <ProgressChain />

      {/* 对话流 */}
      <div className="flex-1 space-y-3 overflow-y-auto px-1 pb-3 pt-1">
        {isFirstRun && (
          <>
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4 }}
              className="glass w-fit max-w-[92%] rounded-2xl rounded-tl-sm p-4 text-sm leading-7 text-[var(--color-text-primary)]"
            >
              <div className="mb-1.5 flex items-center gap-2 text-xs text-[var(--color-accent-primary)]">
                <span className="inline-block h-1.5 w-1.5 rounded-full bg-[var(--color-accent-primary)]" />
                买得明白
              </div>
              我是买得明白。你只管说人话——比赛、训练、随便玩玩，预算多少、脚什么样、急不急，想到什么说什么。
              <br />
              <span className="text-[var(--color-text-secondary)]">我会先翻你衣橱判断该不该买，再把候选一双双过秤。筛选、评分、算账全部由确定性引擎执行，每个结论都能点开证据——包括我劝你别买的时候。</span>
            </motion.div>
            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.35, duration: 0.4 }}
              className="flex flex-col items-start gap-2"
            >
              <span className="pl-1 text-[11px] text-[var(--color-text-muted)]]">不知道从哪开始？点这个试试——</span>
              <button
                onClick={() => start(DEMO_INPUT)}
                className="focus-ring max-w-[92%] rounded-2xl rounded-tl-sm border border-[var(--color-accent-primary)]/40 bg-[var(--color-accent-primary)]/5 px-3.5 py-2 text-left text-sm leading-6 text-[var(--color-text-secondary)] transition-all hover:border-[var(--color-accent-primary)] hover:bg-[var(--color-accent-primary)]/10 hover:text-[var(--color-text-primary)]"
              >
                <span className="mr-1.5 text-[var(--color-accent-primary)]">⚡</span>
                {DEMO_INPUT}
              </button>
            </motion.div>
          </>
        )}

        <AnimatePresence initial={false}>
          {messages.map((m) => {
            if (m.role === "user") {
              return (
                <motion.div
                  key={m.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-tr-sm bg-[var(--color-accent-primary)] px-3.5 py-2 text-sm leading-6 text-[var(--color-text-onaccent)]"
                >
                  {m.text}
                </motion.div>
              );
            }
            if (m.role === "system") {
              return (
                <motion.div key={m.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="text-center text-[10px] text-[var(--color-border-interactive)]">
                  {m.bubble?.text ?? m.text}
                </motion.div>
              );
            }
            const bubble = m.bubble;
            if (!bubble) {
              return (
                <motion.div key={m.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="w-fit max-w-[92%] rounded-2xl rounded-tl-sm bg-[var(--color-surface-raised)] px-3.5 py-2 text-sm leading-6 text-[var(--color-text-primary)]">
                  {m.text}
                </motion.div>
              );
            }
            // 思考足迹：思维卡片——左侧蓝色思路线 + 💭 + 打字机。
            // 借鉴一流 agent 的「展开的思考过程」：视觉上明确区别于正式答案，又比普通斜体有存在感。
            if (bubble.kind === "thinking") {
              const isLatest = m.id === lastAssistant?.id && busy;
              return (
                <motion.div
                  key={m.id}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex items-start gap-2 border-l-2 border-[var(--color-state-info)]/50 py-0.5 pl-2.5 text-xs italic leading-5 text-[var(--color-state-info)]"
                >
                  <span className="mt-0.5 shrink-0 not-italic opacity-80">💭</span>
                  <TypewriterText text={bubble.text} animate={isLatest} />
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
                {bubble.event.event_type === "candidate_filter" && <FunnelMiniCard event={bubble.event} />}
              </motion.div>
            );
          })}
        </AnimatePresence>

        {busy && (
          <div className="flex items-center gap-2.5 text-xs text-[var(--color-text-muted)]">
            <span className="flex gap-1">
              {[0, 1, 2].map((i) => (
                <span key={i} className="inline-block h-1.5 w-1.5 animate-bounce rounded-full bg-[var(--color-accent-primary)]" style={{ animationDelay: `${i * 150}ms` }} />
              ))}
            </span>
            {THINKING_LINES[thinkingIdx]}
          </div>
        )}

        {/* 决策完成后的快捷插话 chips：一键重算，真·多轮 */}
        {showDoneChips && (
          <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="flex flex-wrap gap-1.5 pl-1">
            {(hasNeedsInfo ? NEEDS_INFO_CHIPS : DONE_CHIPS).map((chip) => (
              <button
                key={chip}
                onClick={() => interrupt(chip === "胎纹还很健康" ? "胎纹健康，旧鞋还能打" : chip)}
                className="focus-ring rounded-full border border-[var(--color-border-interactive)]/60 bg-[var(--color-surface-raised)] px-3 py-1.5 text-xs text-[var(--color-text-secondary)] transition-all hover:border-[var(--color-accent-primary)] hover:text-[var(--color-accent-primary)]"
              >
                {chip}
              </button>
            ))}
          </motion.div>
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
              send();
            }
          }}
          rows={2}
          placeholder={decisionId ? "接着说——预算、尺码、场地、磨合，随口说我都接得住" : "说说你的场景——几号比赛、打什么场、预算多少、脚什么样…"}
          className="focus-ring w-full resize-none rounded-lg border border-[var(--color-border-interactive)] bg-[var(--color-surface-base)] p-2.5 text-sm leading-6 text-[var(--color-text-primary)]"
        />
        <div className="mt-2 flex items-center justify-between">
          <div className="text-[10px] text-[var(--color-text-muted)]">
            {mode === "live_llm" ? "联网·LLM 理解 + 确定性引擎决策" : mode === "replay" ? "离线·黄金轨迹回放" : "离线·本地规则解析"}
          </div>
          <button
            onClick={send}
            disabled={busy && !decisionId}
            className="focus-ring rounded-lg bg-[var(--color-accent-primary)] px-4 py-1.5 text-sm font-semibold text-[var(--color-text-onaccent)] transition-transform hover:-translate-y-0.5 disabled:opacity-40"
          >
            {busy && !decisionId ? "…" : "发送"}
          </button>
        </div>
      </div>
    </div>
  );
}

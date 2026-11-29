"use client";

import { create } from "zustand";
import type { SSEEventEnvelope } from "@/types/contracts";

export type StageKey = "gap" | "which" | "when" | "auth";
export type DemoMode = "replay" | "local_recompute" | "live_llm";
export type ConstraintCardView = {
  id: string;
  field: string;
  label: string;
  value: unknown;
  confidence: number;
  evidence_quote?: string | null;
  constraint_type: string;
  sensitive: boolean;
};
export type DemoManifest = {
  snapshot_id: string;
  captured_at: string;
  demo_today: string;
  replay_valid: boolean;
  replay_status: string;
  catalog: { products: number; skus: number };
};

interface DecisionState {
  decisionId: string | null;
  mode: DemoMode;
  status: "idle" | "connecting" | "streaming" | "done" | "error";
  errorMessage: string | null;
  buffered: SSEEventEnvelope[];
  released: SSEEventEnvelope[];
  currentStage: StageKey;
  presenterControl: boolean;
  funnelCounts: number[];
  gateEvents: SSEEventEnvelope[];
  gapSummary: string | null;
  constraintCards: ConstraintCardView[];
  manifest: DemoManifest | null;
  enabled3D: boolean;
  toggle3D: () => void;
  setMode: (mode: DemoMode) => void;
  setManifest: (manifest: DemoManifest) => void;
  setError: (message: string) => void;
  connect: (decisionId: string) => void;
  appendEvents: (events: SSEEventEnvelope[]) => void;
  releaseNext: () => void;
  releaseStageBatch: () => void;
  releaseAll: () => void;
  togglePresenterControl: () => void;
  reset: () => void;
  setStage: (stage: StageKey) => void;
}

let eventSource: EventSource | null = null;

export const useDecisionStore = create<DecisionState>((set, get) => ({
  decisionId: null,
  // 用户确认：默认联网 LLM 模式（离线回放/重算仍为演示现场主推兜底）
  mode: "live_llm",
  status: "idle",
  // 关键修正（v2.1）：默认自动播放——事件到达即释放。
  // 驾驶舱手动控制是演讲者的可选项（按 M 切换），不是用户体验的默认门槛：
  // 否则观众看到的是永远卡在"正在理解你的需求"，事件全部压在缓冲区无人释放。
  errorMessage: null,
  buffered: [],
  released: [],
  currentStage: "gap",
  presenterControl: false,
  funnelCounts: [],
  gateEvents: [],
  gapSummary: null,
  constraintCards: [],
  manifest: null,
  enabled3D: true,
  toggle3D: () => set((state) => ({ enabled3D: !state.enabled3D })),
  setMode: (mode) => set({ mode }),
  setManifest: (manifest) => set({ manifest }),
  setError: (message) => set({ status: "error", errorMessage: message }),

  connect: (decisionId) => {
    eventSource?.close();
    set({
      decisionId,
      status: "connecting",
      errorMessage: null,
      buffered: [],
      released: [],
      funnelCounts: [],
      gateEvents: [],
      gapSummary: null,
      constraintCards: [],
      currentStage: "gap",
    });
    const es = new EventSource(`/api/decisions/${decisionId}/events`);
    eventSource = es;
    es.onopen = () => set({ status: "streaming" });

    const handler = (event: MessageEvent) => {
      try {
        const envelope = JSON.parse(event.data) as SSEEventEnvelope;
        set((state) => {
          if (state.released.some((item) => item.seq_id === envelope.seq_id) || state.buffered.some((item) => item.seq_id === envelope.seq_id)) {
            return state;
          }
          const buffered = [...state.buffered, envelope];
          return state.presenterControl ? { buffered } : applyEvents(state, [], buffered);
        });
      } catch {
        // SSE 心跳不是 JSON，忽略即可。
      }
    };

    [
      "session_started", "constraint_delta", "requirement_profile", "tool_start", "tool_result",
      "wardrobe_matched", "candidate_filter", "candidate_rejected", "score_computed",
      "plan_generated", "price_evaluated", "reviews_summarized", "followup_suggested",
      "state_change", "authorization_requested", "authorization_granted", "audit_written",
      "golden_answer", "error", "done",
    ].forEach((type) => es.addEventListener(type, handler));

    es.onerror = () => {
      const state = get();
      const hasTerminalEvent = [...state.released, ...state.buffered].some((event) => event.event_type === "done" || event.event_type === "error");
      if (!hasTerminalEvent && state.status !== "done" && state.status !== "error") {
        set({ status: "error", errorMessage: "事件流连接中断。请检查本地 API，或使用重新决策。" });
      }
      es.close();
    };
  },

  appendEvents: (events) => {
    const fresh = events.filter((event) => !get().released.some((item) => item.seq_id === event.seq_id));
    if (fresh.length) set((state) => applyEvents(state, state.buffered, fresh));
  },

  releaseNext: () => {
    const state = get();
    if (!state.buffered.length) return;
    const [next, ...rest] = state.buffered;
    set((current) => applyEvents(current, rest, [next]));
  },

  releaseStageBatch: () => {
    const state = get();
    if (!state.buffered.length) return;
    const stage = state.buffered[0].stage_label;
    let count = 0;
    for (const event of state.buffered) {
      if (event.stage_label !== stage) break;
      count += 1;
    }
    set((current) => applyEvents(current, state.buffered.slice(count), state.buffered.slice(0, Math.max(count, 1))));
  },

  releaseAll: () => set((state) => applyEvents(state, [], state.buffered)),
  togglePresenterControl: () => {
    const state = get();
    if (state.presenterControl) {
      set((current) => ({ ...applyEvents(current, [], current.buffered), presenterControl: false }));
    } else {
      set({ presenterControl: true });
    }
  },

  reset: () => {
    eventSource?.close();
    eventSource = null;
    set({
      decisionId: null,
      status: "idle",
      errorMessage: null,
      buffered: [],
      released: [],
      funnelCounts: [],
      gateEvents: [],
      gapSummary: null,
      constraintCards: [],
      currentStage: "gap",
    });
  },
  setStage: (stage) => set({ currentStage: stage }),
}));

function applyEvents(
  state: DecisionState,
  remainingBuffered: SSEEventEnvelope[],
  newReleased: SSEEventEnvelope[],
): Partial<DecisionState> {
  const released = [...state.released, ...newReleased];
  let funnelCounts = state.funnelCounts;
  let gateEvents = state.gateEvents;
  let gapSummary = state.gapSummary;
  let currentStage = state.currentStage;
  let status = state.status;
  let errorMessage = state.errorMessage;
  let constraintCards = state.constraintCards;

  for (const event of newReleased) {
    if (event.event_type === "candidate_filter") {
      const payload = event.payload as { before?: number; after?: number; gate?: string };
      if (typeof payload.before === "number" && typeof payload.after === "number") {
        const counts = funnelCounts.length ? [...funnelCounts] : [payload.before];
        const gateIndex = ["G1", "G2", "G3", "G4"].indexOf(payload.gate ?? "");
        if (gateIndex >= 0) {
          while (counts.length < gateIndex + 1) counts.push(counts[counts.length - 1]);
          counts[gateIndex] = payload.before;
          counts[gateIndex + 1] = payload.after;
          funnelCounts = counts;
        }
      }
      if (!gateEvents.some((item) => (item.payload as { gate?: string }).gate === payload.gate)) {
        gateEvents = [...gateEvents, event];
      }
    }
    if (event.event_type === "wardrobe_matched") gapSummary = event.summary_text;
    if (event.event_type === "constraint_delta") {
      constraintCards = (event.payload as { cards?: ConstraintCardView[] }).cards ?? [];
    }
    if (event.event_type === "error") {
      status = "error";
      errorMessage = event.summary_text;
    }
    if (event.stage_label !== "meta" && event.stage_label !== currentStage && status !== "error") {
      currentStage = event.stage_label as StageKey;
    }
    if (event.event_type === "done" && status !== "error") status = "done";
  }

  return {
    buffered: remainingBuffered,
    released,
    funnelCounts,
    gateEvents,
    gapSummary,
    currentStage,
    status,
    errorMessage,
    constraintCards,
  };
}

"use client";

import { create } from "zustand";
import type { SSEEventEnvelope } from "@/types/contracts";

export type StageKey = "gap" | "which" | "when" | "auth";
export type DemoMode = "replay" | "local_recompute" | "live_llm";

interface DecisionState {
  decisionId: string | null;
  mode: DemoMode;
  status: "idle" | "connecting" | "streaming" | "done" | "error";
  // ---- 演示驾驶舱：事件先入缓冲队列，演讲者按键释放 ----
  buffered: SSEEventEnvelope[];
  released: SSEEventEnvelope[];
  currentStage: StageKey;
  presenterControl: boolean;
  // ---- 派生数据缓存（由事件 payload 提取） ----
  funnelCounts: number[];
  gateEvents: SSEEventEnvelope[];
  gapSummary: string | null;
  enabled3D: boolean;
  toggle3D: () => void;
  connect: (decisionId: string) => void;
  releaseNext: () => void;
  releaseStageBatch: () => void;
  releaseAll: () => void;
  togglePresenterControl: () => void;
  reset: () => void;
  setStage: (s: StageKey) => void;
}

let eventSource: EventSource | null = null;

export const useDecisionStore = create<DecisionState>((set, get) => ({
  decisionId: null,
  mode: "replay",
  status: "idle",
  buffered: [],
  released: [],
  currentStage: "gap",
  presenterControl: true,
  funnelCounts: [],
  gateEvents: [],
  gapSummary: null,
  enabled3D: true,
  toggle3D: () => set((s) => ({ enabled3D: !s.enabled3D })),

  connect: (decisionId: string) => {
    if (eventSource) {
      eventSource.close();
    }
    set({ decisionId, status: "connecting", buffered: [], released: [], funnelCounts: [], gateEvents: [], gapSummary: null });
    const es = new EventSource(`/api/decisions/${decisionId}/events`);
    eventSource = es;

    es.onopen = () => set({ status: "streaming" });

    const handler = (e: MessageEvent) => {
      try {
        const env = JSON.parse(e.data) as SSEEventEnvelope;
        set((state) => {
          const buffered = [...state.buffered, env];
          // 非驾驶舱模式：直接释放
          if (!state.presenterControl) {
            return applyEvents(state, buffered, []);
          }
          return { buffered };
        });
      } catch {
        // 忽略心跳解析
      }
    };

    const eventTypes = [
      "session_started", "constraint_delta", "requirement_profile", "tool_start", "tool_result",
      "wardrobe_matched", "candidate_filter", "candidate_rejected", "score_computed",
      "plan_generated", "price_evaluated", "reviews_summarized", "followup_suggested",
      "state_change", "authorization_requested", "authorization_granted", "audit_written",
      "golden_answer", "error", "done",
    ];
    eventTypes.forEach((t) => es.addEventListener(t, handler));

    es.onerror = () => {
      if (get().status !== "done") {
        set({ status: "error" });
      }
      es.close();
    };
  },

  releaseNext: () => {
    const state = get();
    if (state.buffered.length === 0) return;
    const [next, ...rest] = state.buffered;
    set((s) => applyEvents(s, rest, [next]));
  },

  releaseStageBatch: () => {
    // 释放到下一个 stage 边界：释放当前 stage 剩余 + 下一 stage 第一批
    const state = get();
    if (state.buffered.length === 0) return;
    const currentStage = state.buffered[0].stage_label;
    let count = 0;
    for (const ev of state.buffered) {
      if (ev.stage_label === currentStage) count++;
      else break;
    }
    count = Math.max(count, 1);
    const batch = state.buffered.slice(0, count);
    const rest = state.buffered.slice(count);
    set((s) => applyEvents(s, rest, batch));
  },

  releaseAll: () => {
    const state = get();
    set((s) => applyEvents(s, [], [...state.buffered]));
  },

  togglePresenterControl: () => set((s) => ({ presenterControl: !s.presenterControl })),

  reset: () => {
    if (eventSource) {
      eventSource.close();
      eventSource = null;
    }
    set({
      decisionId: null,
      status: "idle",
      buffered: [],
      released: [],
      funnelCounts: [],
      gateEvents: [],
      gapSummary: null,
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

  for (const ev of newReleased) {
    if (ev.event_type === "candidate_filter") {
      const payload = ev.payload as { before?: number; after?: number; gate?: string };
      const before = payload.before;
      const after = payload.after;
      if (typeof before === "number" && typeof after === "number") {
        const counts = funnelCounts.length === 0 ? [before] : [...funnelCounts];
        // 按闸序去重追加（G1→G4 顺序到达，重放时幂等）
        const gateIndex = ["G1", "G2", "G3", "G4"].indexOf(payload.gate ?? "");
        if (gateIndex >= 0) {
          while (counts.length < gateIndex + 1) counts.push(counts[counts.length - 1]);
          counts[gateIndex] = before;
          counts[gateIndex + 1] = after;
          funnelCounts = counts;
        }
      }
      if (!gateEvents.some((g) => (g.payload as { gate?: string }).gate === payload.gate)) {
        gateEvents = [...gateEvents, ev];
      }
    }
    if (ev.event_type === "wardrobe_matched") {
      gapSummary = ev.summary_text;
    }
    if (ev.stage_label !== "meta" && ev.stage_label !== currentStage) {
      currentStage = ev.stage_label as StageKey;
    }
    if (ev.event_type === "done") {
      status = "done";
    }
  }

  return {
    buffered: remainingBuffered,
    released,
    funnelCounts,
    gateEvents,
    gapSummary,
    currentStage,
    status,
  };
}

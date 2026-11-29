import React, { useState } from "react";
import {
  ArrowUp,
  Bot,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Database,
  GitBranch,
  Inbox,
  Mail,
  Plus,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Wrench,
  Zap,
} from "lucide-react";
import FormattedMessage from "./FormattedMessage.jsx";

function humanizeThinkingStep(step) {
  if (!step) return "Thinking...";
  const sType = step.span_type || (step.tool ? "tool" : "graph");
  if (sType === "media") {
    return step.detail || "Reading attached document / media...";
  }
  if (sType === "guard") {
    return step.status === "skipped_user_chat"
      ? "Loading conversation memory & armed guardrails..."
      : "Screening content with Prompt Guard...";
  }
  if (step.tool) {
    const args = step.args || {};
    if (step.tool === "check_calendar_availability") {
      return `Checking calendar availability (${String(args.start_time || "").slice(11, 16)} – ${String(args.end_time || "").slice(11, 16)})...`;
    }
    if (step.tool === "list_calendar_events") {
      return "Reading your scheduled calendar events...";
    }
    if (step.tool === "fetch_unread_emails") {
      return "Scanning unread inbox messages...";
    }
    if (step.tool === "get_email_details") {
      return `Reading message ${args.email_id || ""}...`;
    }
    if (step.tool === "read_email_attachments") {
      return `Reading attachment(s) on ${args.email_id || "email"}...`;
    }
    if (step.tool === "send_agent_notification") {
      return `Sending notification "${args.title || "Briefing"}"...`;
    }
    if (step.tool === "stage_calendar_event") {
      return step.status === "pending_approval"
        ? `Calendar event "${args.title || "meeting"}" staged — finalizing reply...`
        : `Staging "${args.title || "meeting"}" for HITL approval...`;
    }
    if (step.tool === "stage_email_draft") {
      return step.status === "pending_approval"
        ? `Email draft to ${args.recipient || "recipient"} staged — finalizing reply...`
        : `Drafting email reply to ${args.recipient || "recipient"}...`;
    }
    if (step.tool === "cancel_calendar_event") {
      return step.status === "pending_approval"
        ? `Cancellation for ${args.event_id || "event"} staged — finalizing reply...`
        : `Staging cancellation for event ${args.event_id || ""}...`;
    }
    if (step.tool === "send_agent_notification" && step.status === "notified") {
      return `Notification sent — finalizing reply...`;
    }
    return `Running ${step.tool}...`;
  }
  if (sType === "llm") {
    if (step.status === "thinking") {
      return step.detail || "Finalizing response...";
    }
    const tcalls = step.output?.tool_calls || [];
    if (tcalls.length > 0) {
      const nextTool = tcalls[0].name;
      if (nextTool === "check_calendar_availability") return "Evaluating requested time slot against calendar...";
      if (nextTool === "stage_calendar_event") return "Preparing calendar booking payload...";
      if (nextTool === "stage_email_draft") return "Drafting email reply payload...";
      return `Planning next action (${nextTool})...`;
    }
    return "Composing final response...";
  }
  if (sType === "router") {
    return step.output?.should_continue
      ? "Continuing to next reasoning step..."
      : "Finalizing response...";
  }
  return step.detail || "Thinking...";
}

/** Claude / Gemini-style single active thinking line while running; vanishes into compact collapsible chip after completion */
function LiveSingleThinkingStatus({ steps = [] }) {
  const latest = steps[steps.length - 1];
  const phrase = humanizeThinkingStep(latest);
  return (
    <div className="flex items-center gap-2.5 text-[13.5px] text-[#4B5563] py-1">
      <span className="w-2 h-2 rounded-full bg-[#6366F1] animate-pulse shrink-0" />
      <span key={phrase} className="font-medium animate-pulse">
        {phrase}
      </span>
    </div>
  );
}

function CompletedThoughtDrawer({ steps = [], durationMs = 0 }) {
  const [open, setOpen] = useState(false);
  const meaningful = steps.filter(
    (s) => s.span_type === "llm" || s.span_type === "tool"
  );
  if (!meaningful.length) return null;

  return (
    <div className="mb-2">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-[#6B7280] hover:text-[#141519] cursor-pointer"
      >
        {open ? (
          <ChevronDown className="w-3.5 h-3.5" />
        ) : (
          <ChevronRight className="w-3.5 h-3.5" />
        )}
        <span>
          Thought across {meaningful.length} step{meaningful.length === 1 ? "" : "s"}
          {durationMs ? ` (${(durationMs / 1000).toFixed(2)}s)` : ""}
        </span>
      </button>

      {open && (
        <div className="mt-2 rounded-xl bg-white/80 border border-[#E5E7EB] p-3 space-y-2 text-xs">
          {meaningful.map((st, idx) => {
            const sType = st.span_type || (st.tool ? "tool" : "graph");
            const Icon =
              sType === "guard"
                ? ShieldCheck
                : sType === "llm"
                ? Bot
                : sType === "tool"
                ? Wrench
                : GitBranch;
            const pillCls =
              sType === "llm"
                ? "bg-[#EEF2FF] text-[#3730A3]"
                : sType === "tool"
                ? "bg-[#ECFDF5] text-[#065F46]"
                : "bg-[#F3F4F6] text-[#374151]";
            return (
              <div key={idx} className="flex items-start gap-2">
                <span
                  className={`mt-0.5 w-5 h-5 rounded-md flex items-center justify-center shrink-0 ${pillCls}`}
                >
                  <Icon className="w-3 h-3" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="font-semibold text-[#141519]">
                    {humanizeThinkingStep(st)}
                  </div>
                  {st.tool && st.output_preview && (
                    <div className="mt-0.5 font-mono text-[10px] text-[#6B7280] truncate">
                      {st.output_preview}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function AgentChatView({
  stateData,
  threadId,
  messages,
  liveTrace,
  onSendMessage,
  onNewChat,
  onNavigate,
}) {
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const isLive = stateData?.settings?.agent_mode === "live";

  const suggestions = isLive
    ? [
        {
          icon: Calendar,
          color: "text-[#2563EB]",
          text: "Check my calendar for free slots tomorrow",
          prompt: "List my scheduled calendar events for tomorrow and show open 30-minute windows.",
        },
        {
          icon: Mail,
          color: "text-[#DC2626]",
          text: "Review unread Gmail messages and check scheduling availability",
          prompt: "Fetch my recent unread Gmail emails, check calendar availability for any meeting requests, and stage HITL approvals.",
        },
        {
          icon: Inbox,
          color: "text-[#059669]",
          text: "Summarize all pending HITL actions waiting for approval",
          prompt: "Summarize what is currently staged in the HITL queue and explain any conflicts.",
        },
        {
          icon: Sparkles,
          color: "text-[#7C3AED]",
          text: "Search past email history & commitments",
          prompt: "Search my indexed email history for any pending meeting commitments or reschedules.",
        },
      ]
    : [
        {
          icon: Calendar,
          color: "text-[#2563EB]",
          text: "Check my calendar for free slots tomorrow",
          prompt: "List my scheduled calendar events for tomorrow and show open 30-minute windows.",
        },
        {
          icon: Mail,
          color: "text-[#DC2626]",
          text: "Summarize unread inbox messages",
          prompt: "Fetch unread emails in my inbox and summarize any meeting requests.",
        },
        {
          icon: Inbox,
          color: "text-[#059669]",
          text: "Summarize all pending HITL actions waiting for approval",
          prompt: "Summarize what is currently staged in the HITL queue and explain any conflicts.",
        },
        {
          icon: ShieldAlert,
          color: "text-[#D97706]",
          text: "Inspect any security alerts or blocked injections",
          prompt: "Report any suspicious prompt injection attempts detected in recent unread emails.",
        },
        {
          icon: Sparkles,
          color: "text-[#7C3AED]",
          text: "List upcoming meetings this week",
          prompt: "List all upcoming calendar events currently scheduled.",
        },
      ];

  async function sendText(text) {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setInput("");
    setLoading(true);
    try {
      await onSendMessage(trimmed);
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    sendText(input);
  }

  const modeLabel =
    stateData?.settings?.agent_mode === "live" ? "Live Mode" : "Demo Sandbox";
  const memoryBackend = stateData?.watcher?.persistence_backend || "memory";
  const windowTurns = stateData?.settings?.sliding_window_turns ?? 2;

  return (
    <section className="bg-white rounded-[28px] border border-[#ECEEF2] shadow-[0_2px_12px_rgba(15,23,42,0.03)] flex flex-col h-[calc(100vh-148px)] min-h-[540px] max-h-[780px] overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 px-6 py-4 border-b border-[#F1F3F6]">
        <div className="flex flex-wrap items-center gap-2">
          <span className="px-3 py-1 rounded-full bg-[#F4F5F7] text-xs font-semibold text-[#374151]">
            {modeLabel}
          </span>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#ECFDF5] text-[#065F46] text-xs font-semibold">
            <Database className="w-3 h-3" />
            Memory: Last {windowTurns} turn(s) ({threadId} · {memoryBackend})
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={onNewChat}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full border border-[#E5E7EB] hover:bg-[#F9FAFB] text-xs font-semibold text-[#141519] cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" /> New Thread
          </button>
          <button
            onClick={() => onNavigate("hitl")}
            className="px-3.5 py-1.5 rounded-full border border-[#E5E7EB] hover:bg-[#F9FAFB] text-xs font-semibold text-[#374151] cursor-pointer"
          >
            HITL Queue
          </button>
        </div>
      </div>

      {messages.length === 0 ? (
        <div className="flex-1 flex flex-col items-center justify-center px-6 py-12">
          <div className="w-full max-w-[680px]">
            <form onSubmit={handleSubmit} className="mb-6">
              <div className="p-[1.5px] rounded-2xl bg-gradient-to-r from-[#A5B4FC] via-[#C4B5FD] to-[#93C5FD] shadow-[0_6px_24px_rgba(124,147,245,0.12)]">
                <div className="bg-white rounded-[15px] flex items-center gap-3 px-4 py-3">
                  <Zap className="w-4 h-4 text-[#6B7280] shrink-0" />
                  <input
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder="What would you like to schedule or check?"
                    className="flex-1 bg-transparent outline-none text-[15px] text-[#141519] placeholder:text-[#9CA3AF]"
                  />
                  <button
                    type="submit"
                    disabled={!input.trim() || loading}
                    className="w-8 h-8 rounded-full bg-[#EFEFF3] hover:bg-[#141519] hover:text-white disabled:opacity-50 text-[#6B7280] flex items-center justify-center transition-colors cursor-pointer"
                  >
                    <ArrowUp className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </form>

            <div className="divide-y divide-[#F1F3F6]">
              {suggestions.map((s) => {
                const Icon = s.icon;
                return (
                  <button
                    key={s.text}
                    type="button"
                    onClick={() => sendText(s.prompt)}
                    className="w-full flex items-center gap-3.5 px-2 py-3.5 text-left hover:bg-[#F9FAFB] rounded-xl transition-colors cursor-pointer"
                  >
                    <Icon className={`w-4 h-4 shrink-0 ${s.color}`} />
                    <span className="text-[13.5px] text-[#374151] font-medium">
                      {s.text}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      ) : (
        <>
          <div className="flex-1 min-h-0 overflow-y-auto px-6 py-6 space-y-4 max-w-[840px] w-full mx-auto">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`rounded-2xl px-4 py-3 text-[14px] max-w-[88%] ${
                    m.role === "user"
                      ? "bg-[#141519] text-white"
                      : "bg-[#F4F5F7] text-[#141519]"
                  }`}
                >
                  {m.role === "assistant" && m.meta?.run_trace?.steps?.length > 0 && (
                    <CompletedThoughtDrawer
                      steps={m.meta.run_trace.steps}
                      durationMs={m.meta.run_trace.total_duration_ms}
                    />
                  )}
                  {m.role === "user" ? (
                    <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
                  ) : (
                    <FormattedMessage text={m.content} />
                  )}
                  {m.meta && (
                    <div className="mt-2.5 pt-2 border-t border-black/10 flex flex-wrap items-center gap-2 text-[11px] text-[#4B5563]">
                      <span className="px-2 py-0.5 rounded-full bg-white font-semibold">
                        Steps: {m.meta.step_count}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-white font-semibold">
                        Tokens: {m.meta.token_usage?.total_tokens || 0}
                      </span>
                      {m.meta.tool_trajectory?.length > 0 && (
                        <span className="font-mono">
                          {m.meta.tool_trajectory.join(" → ")}
                        </span>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {loading && (
              <div className="flex justify-start">
                <div className="rounded-2xl px-4 py-2.5 bg-[#F4F5F7] text-[#141519]">
                  <LiveSingleThinkingStatus steps={liveTrace?.steps || []} />
                </div>
              </div>
            )}
          </div>

          <div className="p-5 border-t border-[#F1F3F6] max-w-[840px] w-full mx-auto">
            <form onSubmit={handleSubmit}>
              <div className="p-[1.5px] rounded-2xl bg-gradient-to-r from-[#A5B4FC] via-[#C4B5FD] to-[#93C5FD]">
                <div className="bg-white rounded-[15px] flex items-center gap-3 px-4 py-2.5">
                  <Zap className="w-4 h-4 text-[#6B7280] shrink-0" />
                  <input
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder="Reply or ask Kairos to schedule one of the options..."
                    className="flex-1 bg-transparent outline-none text-[14px] text-[#141519] placeholder:text-[#9CA3AF]"
                  />
                  <button
                    type="submit"
                    disabled={!input.trim() || loading}
                    className="w-8 h-8 rounded-full bg-[#141519] disabled:opacity-40 text-white flex items-center justify-center cursor-pointer"
                  >
                    <ArrowUp className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </form>
          </div>
        </>
      )}
    </section>
  );
}

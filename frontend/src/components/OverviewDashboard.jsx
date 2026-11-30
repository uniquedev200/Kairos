import React from "react";
import {
  Bell,
  Check,
  Clock,
  HelpCircle,
  Mail,
  Sparkles,
  UserCheck,
  X,
} from "lucide-react";
import { api } from "../api.js";
import FormattedMessage from "./FormattedMessage.jsx";

export default function OverviewDashboard({
  stateData,
  onNavigate,
  onDecideHitl,
}) {
  const sandbox = stateData?.sandbox || {};
  const watcher = stateData?.watcher || {};
  const isLive = stateData?.settings?.agent_mode === "live";
  const syncStartedAt = stateData?.google_oauth?.sync_started_at;
  const emails = sandbox.emails || [];
  const hitlQueue = sandbox.hitl_queue || [];
  const pendingHitl = hitlQueue.filter((a) => a.status === "pending_approval");
  const activityLog = watcher.activity_log || [];
  const agentNotifications = watcher.agent_notifications || [];
  const processedCount = watcher.emails_processed_count || 0;
  const unreadCount = emails.filter((e) => e.is_unread).length;

  return (
    <div className="space-y-6">
      {/* Clean 2-column KPI Card (no graph/sparkline) */}
      <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 sm:p-7 shadow-[0_2px_10px_rgba(15,23,42,0.03)]">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
          <h2 className="text-[18px] font-bold text-[#141519]">Overview</h2>
          <div className="flex flex-wrap items-center gap-2 text-xs text-[#6B7280]">
            {isLive && syncStartedAt && (
              <span className="px-2.5 py-1 rounded-full bg-[#EEF2FF] text-[#3730A3] font-semibold">
                Sync from {syncStartedAt.slice(11, 19)}
              </span>
            )}
            <span className="px-2.5 py-1 rounded-full bg-[#F4F5F7] font-medium">
              Memory: {watcher.persistence_backend || "memory"}
            </span>
            {(stateData?.settings?.configured_providers || []).length > 0 ? (
              <span className="px-2.5 py-1 rounded-full bg-[#F4F5F7] font-medium">
                {String(stateData?.settings?.llm_provider || "groq").toUpperCase()} ·{" "}
                {stateData?.settings?.llm_model || "env"}
              </span>
            ) : (
              <span className="px-2.5 py-1 rounded-full bg-[#FEF2F2] text-[#991B1B] font-semibold">
                No LLM API Key
              </span>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-8 divide-y md:divide-y-0 md:divide-x divide-[#ECEEF2]">
          <div className="pr-0 md:pr-6">
            <div className="w-10 h-10 rounded-full bg-[#F4F5F7] flex items-center justify-center mb-5 text-[#141519]">
              <Mail className="w-[18px] h-[18px]" />
            </div>
            <div className="flex items-center gap-1.5 text-[13px] font-medium text-[#6B7280] mb-1">
              <span>Auto-Processed Emails</span>
              <HelpCircle className="w-3.5 h-3.5 text-[#9CA3AF]" />
            </div>
            <div className="text-[44px] font-bold tracking-tight text-[#141519] leading-none mb-3">
              {processedCount}
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#ECFDF5] text-[#15803D] font-bold">
                {unreadCount} unread remaining
              </span>
              <span className="text-[#6B7280]">watched automatically</span>
            </div>
          </div>

          <div className="pt-6 md:pt-0 md:pl-8">
            <div className="w-10 h-10 rounded-full bg-[#F4F5F7] flex items-center justify-center mb-5 text-[#6B7280]">
              <UserCheck className="w-[18px] h-[18px]" />
            </div>
            <div className="flex items-center gap-1.5 text-[13px] font-medium text-[#6B7280] mb-1">
              <span>Awaiting HITL Approval</span>
              <HelpCircle className="w-3.5 h-3.5 text-[#9CA3AF]" />
            </div>
            <div className="text-[44px] font-bold tracking-tight text-[#141519] leading-none mb-3">
              {pendingHitl.length}
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#FFF1EE] text-[#C2410C] font-bold">
                <Clock className="w-3 h-3" /> stopped at HITL
              </span>
              <span className="text-[#6B7280]">no silent dispatches</span>
            </div>
          </div>
        </div>
      </section>

      {/* Watcher Activity + Pending HITL (capped height with internal scroll) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)] h-[430px] flex flex-col overflow-hidden">
          <div className="flex items-center justify-between mb-4 shrink-0">
            <h3 className="text-[17px] font-bold text-[#141519]">
              Autonomous watcher activity
            </h3>
            <button
              onClick={() => onNavigate("monitor")}
              className="text-xs font-semibold text-[#141519] hover:underline flex items-center gap-1.5 cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5 text-[#10B981]" />
              Open Live Monitor →
            </button>
          </div>
          <div className="space-y-3 flex-1 min-h-0 overflow-y-auto pr-1">
            {activityLog.length === 0 ? (
              <p className="text-sm text-[#6B7280]">
                Watcher is scanning incoming emails...
              </p>
            ) : (
              activityLog.slice(0, 10).map((ev) => (
                <div
                  key={ev.id}
                  className="p-3.5 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2]"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-[13px] font-semibold text-[#141519]">
                      {ev.title}
                    </span>
                    <span className="text-[11px] text-[#9CA3AF]">
                      {ev.timestamp?.slice(11, 19)}
                    </span>
                  </div>
                  <div className="text-xs text-[#4B5563]">
                    <FormattedMessage text={ev.detail} />
                  </div>
                </div>
              ))
            )}
          </div>
        </section>

        <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)] h-[430px] flex flex-col overflow-hidden">
          <div className="flex items-center justify-between mb-4 shrink-0">
            <h3 className="text-[17px] font-bold text-[#141519]">
              Pending HITL approvals
            </h3>
            <button
              onClick={() => onNavigate("hitl")}
              className="text-xs font-semibold text-[#141519] hover:underline cursor-pointer"
            >
              Open full queue →
            </button>
          </div>
          <div className="space-y-3 flex-1 min-h-0 overflow-y-auto pr-1">
            {pendingHitl.length === 0 ? (
              <div className="p-6 rounded-2xl bg-[#F8F9FB] border border-dashed border-[#D1D5DB] text-center text-sm text-[#6B7280]">
                {isLive
                  ? "No pending approvals right now. New emails received after your live sync point will trigger HITL approvals here."
                  : "No pending approvals right now. Use Compose Email to test a new incoming message."}
              </div>
            ) : (
              pendingHitl.map((item) => {
                const isUrgent = item.priority === "urgent";
                return (
                <div
                  key={item.action_id}
                  className={`p-4 rounded-2xl border ${
                    isUrgent
                      ? "bg-[#FEF2F2]/70 border-[#FCA5A5]"
                      : "bg-[#F8F9FB] border-[#ECEEF2]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <div className="flex items-center gap-1.5">
                      {isUrgent && (
                        <span className="px-2 py-0.5 rounded-full bg-[#DC2626] text-white text-[10px] font-extrabold tracking-wide">
                          🚨 URGENT
                        </span>
                      )}
                      <span className="text-xs font-bold uppercase tracking-wide text-[#141519]">
                        {item.action_type.replace("_", " ")}
                      </span>
                    </div>
                    <span className="px-2.5 py-0.5 rounded-full bg-[#FFEDD5] text-[#C2410C] text-[11px] font-bold">
                      pending_approval
                    </span>
                  </div>
                  <div className="text-sm font-semibold text-[#141519] mb-1">
                    {item.payload.title || item.payload.subject}
                  </div>
                  <div className="text-xs text-[#6B7280] mb-3">
                    {item.payload.start_time
                      ? `${item.payload.start_time} → ${item.payload.end_time}`
                      : `To: ${item.payload.recipient}`}
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() =>
                        onDecideHitl(item.action_id, "approved", item.action_type)
                      }
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[#141519] text-white text-xs font-semibold hover:bg-[#272932] cursor-pointer"
                    >
                      <Check className="w-3.5 h-3.5" /> Approve &amp; Dispatch
                    </button>
                    <button
                      onClick={() =>
                        onDecideHitl(item.action_id, "rejected", item.action_type)
                      }
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-white border border-[#E5E7EB] text-[#6B7280] text-xs font-semibold hover:text-[#141519] cursor-pointer"
                    >
                      <X className="w-3.5 h-3.5" /> Reject
                    </button>
                  </div>
                </div>
                );
              })
            )}
          </div>
        </section>
      </div>

      {/* Agent Notifications (Doc/Media Briefings, Remembered Info & Urgent Alerts) */}
      <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)] space-y-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Bell className="w-4 h-4 text-[#141519]" />
            <h3 className="text-[17px] font-bold text-[#141519]">
              Agent Notifications &amp; Doc/Media Briefings ({agentNotifications.length})
            </h3>
          </div>
          {agentNotifications.length > 0 && (
            <button
              type="button"
              onClick={() => api.clearAgentNotifications()}
              className="text-xs font-semibold text-[#6B7280] hover:text-[#141519] cursor-pointer"
            >
              Clear Notifications
            </button>
          )}
        </div>

        {agentNotifications.length === 0 ? (
          <p className="text-xs text-[#6B7280]">
            No document or media briefings yet. Emails with PDF/Word/Image/Audio notes asking Kairos to remember or explain information appear here (and on Telegram).
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-[260px] overflow-y-auto pr-1">
            {agentNotifications.map((n) => (
              <div
                key={n.id}
                className={`p-4 rounded-2xl border space-y-1.5 ${
                  n.priority === "urgent"
                    ? "bg-[#FEF2F2]/70 border-[#FCA5A5]"
                    : "bg-[#F8F9FB] border-[#ECEEF2]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {n.priority === "urgent" && (
                      <span className="px-2 py-0.5 rounded-full bg-[#DC2626] text-white text-[10px] font-extrabold">
                        🚨 URGENT
                      </span>
                    )}
                    <span className="px-2 py-0.5 rounded-full bg-white border border-[#E5E7EB] text-[10px] font-bold uppercase text-[#4B5563]">
                      {(n.category || "briefing").replace("_", " ")}
                    </span>
                    {n.remembered_in_rag && (
                      <span className="px-2 py-0.5 rounded-full bg-[#DCFCE7] text-[#065F46] text-[10px] font-bold">
                        Saved in RAG Memory
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] font-mono text-[#9CA3AF]">
                    {n.timestamp?.slice(11, 19)}
                  </span>
                </div>
                <div className="text-sm font-bold text-[#141519]">{n.title}</div>
                <div className="text-xs text-[#374151]">
                  <FormattedMessage text={n.summary} />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

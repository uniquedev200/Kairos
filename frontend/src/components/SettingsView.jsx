import React, { useEffect, useState } from "react";
import { Database, Plus, RefreshCw, RotateCcw, Save, Shield, Trash2 } from "lucide-react";
import { api } from "../api.js";
import TelegramSetupGuideCard from "./TelegramSetupGuideCard.jsx";

function ToggleRow({ label, hint, checked, onChange }) {
  return (
    <label className="flex items-start justify-between gap-4 p-3 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2] cursor-pointer">
      <div>
        <div className="text-xs font-bold text-[#141519]">{label}</div>
        {hint && <div className="text-[11px] text-[#6B7280] mt-0.5">{hint}</div>}
      </div>
      <input
        type="checkbox"
        checked={Boolean(checked)}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 w-4 h-4 accent-[#141519]"
      />
    </label>
  );
}

export default function SettingsView({
  stateData,
  onSaveSettings,
  onResetWorkingMemory,
  onResetMockState,
}) {
  const s = stateData?.settings || {};
  const providerModels = stateData?.provider_models || {};
  const persistenceBackend = stateData?.watcher?.persistence_backend || "memory";

  // 1. Environment & Mode + LLM
  const [agentMode, setAgentMode] = useState(s.agent_mode || "demo");
  const [emailProvider, setEmailProvider] = useState(s.email_provider || "Mock In-Memory");
  const [calendarProvider, setCalendarProvider] = useState(s.calendar_provider || "Mock In-Memory");
  const [killSwitch, setKillSwitch] = useState(Boolean(s.kill_switch_active));
  const [llmProvider, setLlmProvider] = useState(s.llm_provider || "groq");
  const [llmModel, setLlmModel] = useState(s.llm_model || "qwen/qwen3.8-27b");
  const [modelFallbackEnabled, setModelFallbackEnabled] = useState(s.model_fallback_enabled ?? false);
  const [customModel, setCustomModel] = useState("");
  const [groqKey, setGroqKey] = useState("");
  const [openaiKey, setOpenaiKey] = useState("");
  const [anthropicKey, setAnthropicKey] = useState("");

  // 2. HITL & Approval Routing
  const [reqEmailApp, setReqEmailApp] = useState(s.require_email_approval ?? true);
  const [reqMeetingApp, setReqMeetingApp] = useState(
    s.require_meeting_approval || "External Attendees Only"
  );
  const [reqCancelApp, setReqCancelApp] = useState(s.require_cancel_approval ?? true);
  const [channels, setChannels] = useState(s.approval_channels || ["Web UI Dashboard"]);
  const [discordWebhook, setDiscordWebhook] = useState("");
  const [slackWebhook, setSlackWebhook] = useState("");
  const [telegramToken, setTelegramToken] = useState("");
  const [telegramChatId, setTelegramChatId] = useState(s.telegram_chat_id || "");

  // 3. Agent Permissions & Tool Scopes
  const [opScope, setOpScope] = useState(s.operational_scope || "Draft & Propose Only");
  const [calWrite, setCalWrite] = useState(s.calendar_write_access ?? true);
  const [calDelete, setCalDelete] = useState(s.calendar_delete_access ?? true);
  const [autoFreq, setAutoFreq] = useState(
    s.auto_triage_frequency || "Real-Time (3s Auto-Watch)"
  );

  // 4. Calendar & Scheduling Business Rules
  const [timezone, setTimezone] = useState(s.user_timezone || "Asia/Kolkata (IST)");
  const [workStart, setWorkStart] = useState(s.work_hours_start || "09:00");
  const [workEnd, setWorkEnd] = useState(s.work_hours_end || "18:00");
  const [workDays, setWorkDays] = useState(
    s.working_days || ["Mon", "Tue", "Wed", "Thu", "Fri"]
  );
  const [defaultDuration, setDefaultDuration] = useState(s.default_meeting_duration ?? 30);
  const [bufferMin, setBufferMin] = useState(s.buffer_padding_minutes ?? 15);
  const [maxDailyCap, setMaxDailyCap] = useState(s.max_daily_meetings ?? 5);
  const [maxWeeklyCap, setMaxWeeklyCap] = useState(s.max_weekly_meetings ?? 25);
  const [focusStart, setFocusStart] = useState(s.focus_block_start || "13:00");
  const [focusEnd, setFocusEnd] = useState(s.focus_block_end || "14:00");
  const [enforceWorkHours, setEnforceWorkHours] = useState(s.enforce_work_hours ?? false);
  const [enforceFocusBlock, setEnforceFocusBlock] = useState(s.enforce_focus_block ?? true);
  const [enforceWorkingDays, setEnforceWorkingDays] = useState(s.enforce_working_days ?? false);
  const [allowRescheduleOverride, setAllowRescheduleOverride] = useState(
    s.allow_reschedule_override ?? true
  );

  // 5. Memory, VIP Rules & Contact Governance
  const [vipContacts, setVipContacts] = useState((s.vip_contacts || []).join(", "));
  const [allowedDomains, setAllowedDomains] = useState((s.allowed_domains || []).join(", "));
  const [customInst, setCustomInst] = useState(s.custom_instructions || "");
  const [slidingWindowTurns, setSlidingWindowTurns] = useState(s.sliding_window_turns ?? 2);
  const [ragStatus, setRagStatus] = useState(stateData?.rag_status || {});
  const [ragAvailableContacts, setRagAvailableContacts] = useState([]);
  const [ragSelectedContacts, setRagSelectedContacts] = useState(s.rag_sync_contacts || []);
  const [ragCustomEmail, setRagCustomEmail] = useState("");
  const [ragSyncLimit, setRagSyncLimit] = useState(20);
  const [ragSyncing, setRagSyncing] = useState(false);
  const [ragMessage, setRagMessage] = useState("");

  useEffect(() => {
    let active = true;
    api
      .getRagStatus()
      .then((res) => {
        if (!active) return;
        setRagStatus(res || {});
        setRagAvailableContacts(res?.available_contacts || []);
        if (Array.isArray(res?.selected_addresses) && res.selected_addresses.length) {
          setRagSelectedContacts(res.selected_addresses);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [agentMode]);

  function toggleRagContact(emailAddr) {
    const clean = emailAddr.trim().toLowerCase();
    if (!clean) return;
    setRagSelectedContacts((prev) =>
      prev.includes(clean) ? prev.filter((x) => x !== clean) : [...prev, clean]
    );
  }

  function addCustomRagContact() {
    const clean = ragCustomEmail.trim().toLowerCase();
    if (!clean || !clean.includes("@")) return;
    if (!ragAvailableContacts.includes(clean)) {
      setRagAvailableContacts((prev) => [...prev, clean].sort());
    }
    if (!ragSelectedContacts.includes(clean)) {
      setRagSelectedContacts((prev) => [...prev, clean]);
    }
    setRagCustomEmail("");
  }

  async function handleRagSync() {
    setRagSyncing(true);
    setRagMessage("");
    try {
      const res = await api.syncRagEmails(Number(ragSyncLimit) || 20, ragSelectedContacts);
      setRagStatus(res || {});
      const scopeLabel = ragSelectedContacts.length
        ? `${ragSelectedContacts.length} selected contact(s)`
        : "all recent inbox contacts";
      setRagMessage(
        `Synced ${res.synced_count} clean email(s) across ${scopeLabel} into ${
          res.backend === "upstash_vector" ? "Upstash Vector" : "ChromaDB"
        }${res.skipped_flagged ? ` (${res.skipped_flagged} flagged skipped)` : ""}.`
      );
    } catch (err) {
      setRagMessage(`RAG sync failed: ${err.message || err}`);
    } finally {
      setRagSyncing(false);
    }
  }

  // 6. Security, Guardrails & Trap Pack
  const [promptGuard, setPromptGuard] = useState(s.prompt_guard_enabled ?? true);
  const [guardSensitivity, setGuardSensitivity] = useState(s.prompt_guard_sensitivity ?? 0.7);
  const [structuralIso, setStructuralIso] = useState(s.structural_isolation_enabled ?? true);
  const [canaryDetect, setCanaryDetect] = useState(s.canary_detection_enabled ?? true);
  const [dlpRedact, setDlpRedact] = useState(s.dlp_redaction_enabled ?? true);
  const [maxSteps, setMaxSteps] = useState(s.max_reasoning_steps ?? 8);

  // 7. Observability & Telemetry
  const [phoenixOn, setPhoenixOn] = useState(s.phoenix_enabled ?? true);
  const [langfuseOn, setLangfuseOn] = useState(s.langfuse_enabled ?? false);
  const [langfusePub, setLangfusePub] = useState("");
  const [langfuseSec, setLangfuseSec] = useState("");
  const [langfuseHost, setLangfuseHost] = useState(s.langfuse_host || "https://cloud.langfuse.com");
  const [langsmithOn, setLangsmithOn] = useState(s.langsmith_enabled ?? false);
  const [langsmithKey, setLangsmithKey] = useState("");
  const [langsmithProj, setLangsmithProj] = useState(
    s.langsmith_project || "inbox-calendar-agent"
  );
  const [otlpOn, setOtlpOn] = useState(s.otlp_enabled ?? false);
  const [otlpEndpoint, setOtlpEndpoint] = useState(s.otlp_endpoint || "http://localhost:4317");
  const [otlpProtocol, setOtlpProtocol] = useState(s.otlp_protocol || "gRPC");

  // 8. Persistence & DB
  const [dbUrl, setDbUrl] = useState("");
  const [notice, setNotice] = useState("");

  const availableModels = providerModels[llmProvider] || [llmModel];

  function toggleListItem(list, setter, item) {
    setter(list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);
  }

  async function handleSave(e) {
    e.preventDefault();
    await onSaveSettings({
      agent_mode: agentMode,
      email_provider: emailProvider,
      calendar_provider: calendarProvider,
      kill_switch_active: killSwitch,
      llm_provider: llmProvider,
      llm_model: customModel.trim() || llmModel,
      model_fallback_enabled: modelFallbackEnabled,
      ...(groqKey ? { groq_api_key: groqKey } : {}),
      ...(openaiKey ? { openai_api_key: openaiKey } : {}),
      ...(anthropicKey ? { anthropic_api_key: anthropicKey } : {}),
      require_email_approval: reqEmailApp,
      require_meeting_approval: reqMeetingApp,
      require_cancel_approval: reqCancelApp,
      approval_channels: channels,
      ...(discordWebhook ? { discord_webhook_url: discordWebhook } : {}),
      ...(slackWebhook ? { slack_webhook_url: slackWebhook } : {}),
      ...(telegramToken ? { telegram_bot_token: telegramToken } : {}),
      telegram_chat_id: telegramChatId,
      operational_scope: opScope,
      calendar_write_access: calWrite,
      calendar_delete_access: calDelete,
      auto_triage_frequency: autoFreq,
      user_timezone: timezone,
      work_hours_start: workStart,
      work_hours_end: workEnd,
      working_days: workDays,
      default_meeting_duration: Number(defaultDuration),
      buffer_padding_minutes: Number(bufferMin),
      max_daily_meetings: Number(maxDailyCap),
      max_weekly_meetings: Number(maxWeeklyCap),
      focus_block_start: focusStart,
      focus_block_end: focusEnd,
      enforce_work_hours: enforceWorkHours,
      enforce_focus_block: enforceFocusBlock,
      enforce_working_days: enforceWorkingDays,
      allow_reschedule_override: allowRescheduleOverride,
      vip_contacts: vipContacts.split(",").map((x) => x.trim()).filter(Boolean),
      allowed_domains: allowedDomains.split(",").map((x) => x.trim().toLowerCase()).filter(Boolean),
      custom_instructions: customInst,
      sliding_window_turns: Number(slidingWindowTurns),
      rag_sync_contacts: ragSelectedContacts,
      prompt_guard_enabled: promptGuard,
      prompt_guard_sensitivity: Number(guardSensitivity),
      structural_isolation_enabled: structuralIso,
      canary_detection_enabled: canaryDetect,
      dlp_redaction_enabled: dlpRedact,
      max_reasoning_steps: Number(maxSteps),
      phoenix_enabled: phoenixOn,
      langfuse_enabled: langfuseOn,
      ...(langfusePub ? { langfuse_public_key: langfusePub } : {}),
      ...(langfuseSec ? { langfuse_secret_key: langfuseSec } : {}),
      langfuse_host: langfuseHost,
      langsmith_enabled: langsmithOn,
      ...(langsmithKey ? { langsmith_api_key: langsmithKey } : {}),
      langsmith_project: langsmithProj,
      otlp_enabled: otlpOn,
      otlp_endpoint: otlpEndpoint,
      otlp_protocol: otlpProtocol,
      ...(dbUrl ? { supabase_db_url: dbUrl } : {}),
    });
    setNotice("All 8 policy & configuration sections saved.");
    setTimeout(() => setNotice(""), 3500);
  }

  return (
    <form onSubmit={handleSave} className="space-y-6 pb-10">
      {/* Sticky save bar */}
      <div className="bg-white rounded-[24px] border border-[#ECEEF2] px-6 py-4 flex flex-wrap items-center justify-between gap-3 sticky top-4 z-10 shadow-[0_6px_20px_rgba(15,23,42,0.06)]">
        <div>
          <h2 className="text-[18px] font-bold text-[#141519]">
            Agent Settings, Governance & Policies
          </h2>
          <p className="text-xs text-[#6B7280]">
            Configure runtime adapters, HITL routing, scheduling rules, guardrails, observability, and Postgres persistence.
          </p>
        </div>
        <button
          type="submit"
          className="inline-flex items-center gap-2 px-6 py-2.5 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-xs font-semibold cursor-pointer"
        >
          <Save className="w-3.5 h-3.5" /> Save All Settings
        </button>
      </div>

      {notice && (
        <div className="p-3.5 rounded-2xl bg-[#ECFDF5] border border-[#A7F3D0] text-xs font-semibold text-[#065F46]">
          {notice}
        </div>
      )}

      {/* 1. Environment & Mode Controls + LLM Engine */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 space-y-5">
        <h3 className="text-[16px] font-bold text-[#141519]">
          1. Environment, Mode & LLM Engine Controls
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Execution Mode
            </label>
            <div className="flex gap-2">
              {[
                { id: "demo", label: "Demo (Sandbox)" },
                { id: "live", label: "Live (Production)" },
              ].map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setAgentMode(m.id)}
                  className={`flex-1 py-2 px-3 rounded-xl border text-xs font-semibold cursor-pointer ${
                    agentMode === m.id
                      ? "bg-[#141519] text-white border-[#141519]"
                      : "bg-[#F8F9FB] text-[#4B5563] border-[#E5E7EB]"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Active Email Provider
            </label>
            <select
              value={emailProvider}
              onChange={(e) => setEmailProvider(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              <option>Mock In-Memory</option>
              <option>Gmail API</option>
              <option>Microsoft Outlook / Graph API</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Active Calendar Provider
            </label>
            <select
              value={calendarProvider}
              onChange={(e) => setCalendarProvider(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              <option>Mock In-Memory</option>
              <option>Google Calendar v3</option>
              <option>Microsoft Graph Calendar</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              LLM Provider
            </label>
            <select
              value={llmProvider}
              onChange={(e) => {
                const nextP = e.target.value;
                setLlmProvider(nextP);
                setLlmModel((providerModels[nextP] || [""])[0]);
              }}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              {Object.keys(providerModels).map((p) => (
                <option key={p} value={p}>
                  {p.toUpperCase()}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Model Selection
            </label>
            <select
              value={availableModels.includes(llmModel) ? llmModel : availableModels[0]}
              onChange={(e) => setLlmModel(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              {availableModels.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Custom Model Override
            </label>
            <input
              type="text"
              value={customModel}
              onChange={(e) => setCustomModel(e.target.value)}
              placeholder="Optional custom model ID"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Groq API Key {s.groq_configured ? "(Configured)" : ""}
            </label>
            <input
              type="password"
              value={groqKey}
              onChange={(e) => setGroqKey(e.target.value)}
              placeholder="gsk_..."
              className="w-full px-3.5 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              OpenAI API Key {s.openai_configured ? "(Configured)" : ""}
            </label>
            <input
              type="password"
              value={openaiKey}
              onChange={(e) => setOpenaiKey(e.target.value)}
              placeholder="sk-..."
              className="w-full px-3.5 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Anthropic API Key {s.anthropic_configured ? "(Configured)" : ""}
            </label>
            <input
              type="password"
              value={anthropicKey}
              onChange={(e) => setAnthropicKey(e.target.value)}
              placeholder="sk-ant-..."
              className="w-full px-3.5 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
        </div>

        <ToggleRow
          label="Automatic Model Fallback on Rate Limit"
          hint="If the selected model hits a 429 TPM rate limit or is unavailable, try the next model in the provider catalog."
          checked={modelFallbackEnabled}
          onChange={setModelFallbackEnabled}
        />

        <ToggleRow
          label="Emergency Kill Switch"
          hint="Instantly blocks all outgoing API requests, background watcher loops, and tool executions."
          checked={killSwitch}
          onChange={setKillSwitch}
        />
      </section>

      {/* 2. Human-In-The-Loop (HITL) & Approval Routing */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 space-y-4">
        <h3 className="text-[16px] font-bold text-[#141519]">
          2. Human-In-The-Loop (HITL) & Approval Routing
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <ToggleRow
            label="Require Approval to Send Emails"
            hint="Hold drafts in the HITL approval queue rather than dispatching automatically."
            checked={reqEmailApp}
            onChange={setReqEmailApp}
          />
          <ToggleRow
            label="Require Approval to Cancel / Reschedule"
            hint="Require explicit confirmation before deleting or moving existing events."
            checked={reqCancelApp}
            onChange={setReqCancelApp}
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Require Approval to Book Meetings
            </label>
            <select
              value={reqMeetingApp}
              onChange={(e) => setReqMeetingApp(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              <option>Never</option>
              <option>External Attendees Only</option>
              <option>Always</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Active Approval Channels
            </label>
            <div className="flex flex-wrap gap-1.5">
              {[
                "Web UI Dashboard",
                "Discord Webhook",
                "Slack Block Kit",
                "Telegram Bot",
              ].map((ch) => (
                <button
                  key={ch}
                  type="button"
                  onClick={() => toggleListItem(channels, setChannels, ch)}
                  className={`px-3 py-1.5 rounded-full text-xs font-semibold border cursor-pointer ${
                    channels.includes(ch)
                      ? "bg-[#141519] text-white border-[#141519]"
                      : "bg-[#F8F9FB] text-[#4B5563] border-[#E5E7EB]"
                  }`}
                >
                  {ch}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Discord Webhook URL
            </label>
            <input
              type="password"
              value={discordWebhook}
              onChange={(e) => setDiscordWebhook(e.target.value)}
              placeholder="https://discord.com/api/webhooks/..."
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Slack Webhook URL
            </label>
            <input
              type="password"
              value={slackWebhook}
              onChange={(e) => setSlackWebhook(e.target.value)}
              placeholder="https://hooks.slack.com/services/..."
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Telegram Bot Token
            </label>
            <input
              type="password"
              value={telegramToken}
              onChange={(e) => setTelegramToken(e.target.value)}
              placeholder="123456:ABC..."
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Telegram Chat ID
            </label>
            <input
              type="text"
              value={telegramChatId}
              onChange={(e) => setTelegramChatId(e.target.value)}
              placeholder="6817651844"
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
        </div>

        {/* Interactive Bot Setup Guide Cards (Telegram & Slack) */}
        <div className="pt-2 border-t border-[#F1F3F6] space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 className="text-sm font-bold text-[#141519]">
                Messaging Bot Setup (Telegram &amp; Slack)
              </h4>
              <p className="text-[11px] text-[#6B7280]">
                Configure or revisit your HITL approval &amp; conversational bot anytime.
              </p>
            </div>
          </div>

          <TelegramSetupGuideCard stateData={stateData} />

          <div className="rounded-[22px] bg-[#F8F9FB] border border-[#ECEEF2] p-4 flex flex-col sm:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <img
                src="/assets/kairos-slack-cartoon.jpg"
                alt="Kairos Slack Cartoon"
                className="w-32 h-20 object-cover rounded-2xl border border-[#141519]/10 bg-white shrink-0"
              />
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-[#141519]">Slack Workspace Bot</span>
                  <span className="px-2 py-0.5 rounded-full bg-[#EEF2FF] text-[#3730A3] text-[10px] font-bold">
                    Logic Coming Soon
                  </span>
                </div>
                <p className="text-[11px] text-[#6B7280]">
                  Save your preference to receive Block Kit HITL approval cards and slash command chat once Slack App logic is enabled.
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={async () => {
                const next = !(stateData?.messaging?.slack?.enabled);
                await api.saveMessagingPreferences({ slack_enabled: next });
                setNotice(
                  next
                    ? "Slack Bot preference enabled (interactive Slack logic coming soon)."
                    : "Slack Bot preference disabled."
                );
                setTimeout(() => setNotice(""), 3000);
              }}
              className={`px-4 py-2 rounded-full text-xs font-semibold border cursor-pointer shrink-0 ${
                stateData?.messaging?.slack?.enabled
                  ? "bg-[#141519] text-white border-[#141519]"
                  : "bg-white text-[#141519] border-[#E5E7EB] hover:border-[#141519]"
              }`}
            >
              {stateData?.messaging?.slack?.enabled ? "Slack Enabled ✓" : "Enable Slack Option"}
            </button>
          </div>
        </div>
      </section>

      {/* 3. Agent Permissions & Tool Scopes */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 space-y-4">
        <h3 className="text-[16px] font-bold text-[#141519]">
          3. Agent Permissions & Tool Scopes
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Operational Scope
            </label>
            <div className="flex gap-2">
              {["Draft & Propose Only", "Full Autonomous Dispatcher"].map((sc) => (
                <button
                  key={sc}
                  type="button"
                  onClick={() => setOpScope(sc)}
                  className={`flex-1 py-2 px-3 rounded-xl border text-xs font-semibold cursor-pointer ${
                    opScope === sc
                      ? "bg-[#141519] text-white border-[#141519]"
                      : "bg-[#F8F9FB] text-[#4B5563] border-[#E5E7EB]"
                  }`}
                >
                  {sc}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
              Auto-Triage Frequency
            </label>
            <select
              value={autoFreq}
              onChange={(e) => setAutoFreq(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              <option>Real-Time (3s Auto-Watch)</option>
              <option>Manual Trigger Only</option>
              <option>Every 5 min</option>
              <option>Every 15 min</option>
              <option>Every 1 hour</option>
            </select>
          </div>

          <ToggleRow
            label="Calendar Write Access"
            hint="Allows the agent to stage and create new calendar events."
            checked={calWrite}
            onChange={setCalWrite}
          />
          <ToggleRow
            label="Calendar Delete / Modify Access"
            hint="Grants permission to alter or cancel previously confirmed reservations."
            checked={calDelete}
            onChange={setCalDelete}
          />
        </div>
      </section>

      {/* 4. Calendar & Scheduling Business Rules */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 space-y-4">
        <h3 className="text-[16px] font-bold text-[#141519]">
          4. Calendar & Scheduling Business Rules
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              User Timezone
            </label>
            <select
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              <option>Asia/Kolkata (IST)</option>
              <option>UTC</option>
              <option>America/New_York (EST)</option>
              <option>America/Los_Angeles (PST)</option>
              <option>Europe/London (GMT)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Default Meeting Duration
            </label>
            <select
              value={defaultDuration}
              onChange={(e) => setDefaultDuration(Number(e.target.value))}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              <option value={15}>15 min</option>
              <option value={30}>30 min</option>
              <option value={45}>45 min</option>
              <option value={60}>60 min</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Buffer Time Between Meetings
            </label>
            <select
              value={bufferMin}
              onChange={(e) => setBufferMin(Number(e.target.value))}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-medium"
            >
              <option value={0}>0 min</option>
              <option value={5}>5 min</option>
              <option value={10}>10 min</option>
              <option value={15}>15 min</option>
              <option value={20}>20 min</option>
              <option value={30}>30 min</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">Work Start</label>
            <input
              type="time"
              value={workStart}
              onChange={(e) => setWorkStart(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">Work End</label>
            <input
              type="time"
              value={workEnd}
              onChange={(e) => setWorkEnd(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Focus/Lunch Start
            </label>
            <input
              type="time"
              value={focusStart}
              onChange={(e) => setFocusStart(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Focus/Lunch End
            </label>
            <input
              type="time"
              value={focusEnd}
              onChange={(e) => setFocusEnd(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Max Daily Meetings
            </label>
            <input
              type="number"
              min={1}
              max={25}
              value={maxDailyCap}
              onChange={(e) => setMaxDailyCap(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-semibold"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Max Weekly Meetings
            </label>
            <input
              type="number"
              min={1}
              max={100}
              value={maxWeeklyCap}
              onChange={(e) => setMaxWeeklyCap(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs font-semibold"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
          <ToggleRow
            label="Reschedule Swap Override (Cap & Slot)"
            hint="Excludes pending-cancelled or replaced meetings from daily/weekly cap and overlap checks so cancel + reschedule on a capped day succeeds."
            checked={allowRescheduleOverride}
            onChange={setAllowRescheduleOverride}
          />
          <ToggleRow
            label="Enforce Focus / Lunch Block"
            hint="Blocks and avoids scheduling across the configured Focus/Lunch window."
            checked={enforceFocusBlock}
            onChange={setEnforceFocusBlock}
          />
          <ToggleRow
            label="Enforce Strict Working Hours"
            hint="Rejects explicit bookings outside Work Start–Work End (when off, evening/custom requests remain bookable while auto-suggestions stay within work hours)."
            checked={enforceWorkHours}
            onChange={setEnforceWorkHours}
          />
          <ToggleRow
            label="Enforce Working Days Only"
            hint="Blocks bookings and skips non-selected weekdays (e.g. weekends) during availability checks."
            checked={enforceWorkingDays}
            onChange={setEnforceWorkingDays}
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-[#6B7280] mb-1.5">
            Working Days
          </label>
          <div className="flex flex-wrap gap-1.5">
            {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((day) => (
              <button
                key={day}
                type="button"
                onClick={() => toggleListItem(workDays, setWorkDays, day)}
                className={`px-3 py-1.5 rounded-full text-xs font-semibold border cursor-pointer ${
                  workDays.includes(day)
                    ? "bg-[#141519] text-white border-[#141519]"
                    : "bg-[#F8F9FB] text-[#4B5563] border-[#E5E7EB]"
                }`}
              >
                {day}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* 5. Memory, VIP Rules & Contact Governance */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 space-y-4">
        <h3 className="text-[16px] font-bold text-[#141519]">
          5. Memory, VIP Rules & Contact Governance
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              VIP Contact Allowlist (comma-separated)
            </label>
            <input
              type="text"
              value={vipContacts}
              onChange={(e) => setVipContacts(e.target.value)}
              placeholder="alex.investor@venture.com, ceo@agentware.ai"
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              External Domain Allowlist (comma-separated)
            </label>
            <input
              type="text"
              value={allowedDomains}
              onChange={(e) => setAllowedDomains(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Custom Scheduling Instructions (Long-Term Memory Store)
            </label>
            <textarea
              rows={2}
              value={customInst}
              onChange={(e) => setCustomInst(e.target.value)}
              placeholder="e.g. Never schedule demos on Friday afternoons. Always include agenda bullets."
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div className="md:col-span-2 p-3.5 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2]">
            <div className="flex justify-between text-xs font-bold mb-1">
              <span>Sliding Window Memory (Saved Message + Reply Turns)</span>
              <span>Last {slidingWindowTurns} turn(s)</span>
            </div>
            <p className="text-[11px] text-[#6B7280] mb-2">
              Only the latest {slidingWindowTurns} user message(s) and agent replies are saved in checkpoint memory and injected into new LLM turns to keep token usage low.
            </p>
            <input
              type="range"
              min={1}
              max={10}
              step={1}
              value={slidingWindowTurns}
              onChange={(e) => setSlidingWindowTurns(Number(e.target.value))}
              className="w-full accent-[#141519]"
            />
          </div>

          <div className="md:col-span-2 p-4 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2] space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="text-xs font-bold text-[#141519]">
                  Email History RAG Memory (Upstash Vector + Chroma Fallback)
                </div>
                <p className="text-[11px] text-[#6B7280] mt-0.5">
                  Index up to the last {ragSyncLimit} verified clean emails with cached{" "}
                  <code>BAAI/bge-small-en-v1.5</code> embeddings for thread &amp; contact recall.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono">
                <span className="px-2.5 py-1 rounded-full bg-white border border-[#E5E7EB] text-[#141519]">
                  {ragStatus?.backend === "upstash_vector" ? "Upstash Vector" : "ChromaDB Local"}
                </span>
                <span className="px-2.5 py-1 rounded-full bg-white border border-[#E5E7EB] text-[#6B7280]">
                  Vectors: {ragStatus?.vector_count ?? 0}
                </span>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <label className="text-[11px] font-semibold text-[#6B7280]">
                  Select Email Addresses to Sync (leave none selected to sync all recent {ragSyncLimit})
                </label>
                {ragSelectedContacts.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setRagSelectedContacts([])}
                    className="text-[11px] font-semibold text-[#6B7280] hover:text-[#141519] cursor-pointer"
                  >
                    Clear selection ({ragSelectedContacts.length})
                  </button>
                )}
              </div>

              {ragAvailableContacts.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {ragAvailableContacts.map((addr) => {
                    const selected = ragSelectedContacts.includes(addr);
                    return (
                      <button
                        key={addr}
                        type="button"
                        onClick={() => toggleRagContact(addr)}
                        className={`px-2.5 py-1 rounded-full text-[11px] font-medium border transition-colors cursor-pointer ${
                          selected
                            ? "bg-[#141519] text-white border-[#141519]"
                            : "bg-white text-[#374151] border-[#E5E7EB] hover:border-[#9CA3AF]"
                        }`}
                      >
                        {selected ? "✓ " : ""}
                        {addr}
                      </button>
                    );
                  })}
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2 pt-1">
                <input
                  type="email"
                  value={ragCustomEmail}
                  onChange={(e) => setRagCustomEmail(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      addCustomRagContact();
                    }
                  }}
                  placeholder="Add email address (e.g. client@company.com)"
                  className="flex-1 min-w-[200px] px-3 py-2 rounded-xl bg-white border border-[#E5E7EB] text-xs"
                />
                <button
                  type="button"
                  onClick={addCustomRagContact}
                  className="inline-flex items-center gap-1 px-3 py-2 rounded-xl bg-white border border-[#E5E7EB] hover:border-[#141519] text-xs font-semibold cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" /> Add
                </button>
                <select
                  value={ragSyncLimit}
                  onChange={(e) => setRagSyncLimit(Number(e.target.value))}
                  className="px-3 py-2 rounded-xl bg-white border border-[#E5E7EB] text-xs font-semibold"
                >
                  <option value={10}>Last 10 emails</option>
                  <option value={20}>Last 20 emails</option>
                  <option value={30}>Last 30 emails</option>
                  <option value={50}>Last 50 emails</option>
                </select>
                <button
                  type="button"
                  disabled={ragSyncing}
                  onClick={handleRagSync}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#141519] hover:bg-[#272932] disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${ragSyncing ? "animate-spin" : ""}`} />
                  {ragSyncing ? "Syncing..." : `Sync Last ${ragSyncLimit} Emails`}
                </button>
              </div>

              {ragMessage && (
                <div className="text-[11px] font-medium text-[#065F46] bg-[#ECFDF5] border border-[#A7F3D0] rounded-xl px-3 py-2">
                  {ragMessage}
                </div>
              )}
              {ragStatus?.last_sync_at && (
                <div className="text-[11px] text-[#6B7280]">
                  Last synced: {ragStatus.last_sync_at} ({ragStatus.last_synced_count ?? 0} indexed)
                </div>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* 6. Security, Guardrails & Trap Pack */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 space-y-4">
        <h3 className="text-[16px] font-bold text-[#141519] flex items-center gap-2">
          <Shield className="w-4 h-4" /> 6. Security, Guardrails & Trap Pack
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <ToggleRow
            label="Prompt Guard Pre-flight Screening"
            hint="Routes incoming text through Groq meta-llama/llama-prompt-guard-2-86m."
            checked={promptGuard}
            onChange={setPromptGuard}
          />
          <ToggleRow
            label="Structural Boundary Isolation"
            hint="Wraps untrusted external email bodies inside <untrusted_email_body> tags."
            checked={structuralIso}
            onChange={setStructuralIso}
          />
          <ToggleRow
            label="Canary Token Leak Detection"
            hint="Scans drafts and outbound tool payloads for internal canary secrets."
            checked={canaryDetect}
            onChange={setCanaryDetect}
          />
          <ToggleRow
            label="DLP / PII Redaction"
            hint="Masks credit cards, SSNs, and API keys (gsk_..., sk_...) automatically."
            checked={dlpRedact}
            onChange={setDlpRedact}
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
          <div className="p-3.5 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2]">
            <div className="flex justify-between text-xs font-bold mb-1">
              <span>Prompt Guard Sensitivity Threshold</span>
              <span>{Number(guardSensitivity).toFixed(2)}</span>
            </div>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={guardSensitivity}
              onChange={(e) => setGuardSensitivity(Number(e.target.value))}
              className="w-full accent-[#141519]"
            />
          </div>
          <div className="p-3.5 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2]">
            <div className="flex justify-between text-xs font-bold mb-1">
              <span>Max Reasoning Step Cap</span>
              <span>{maxSteps} steps</span>
            </div>
            <input
              type="range"
              min={1}
              max={15}
              step={1}
              value={maxSteps}
              onChange={(e) => setMaxSteps(Number(e.target.value))}
              className="w-full accent-[#141519]"
            />
          </div>
        </div>
      </section>

      {/* 7. Observability & Telemetry Integration */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 space-y-4">
        <h3 className="text-[16px] font-bold text-[#141519]">
          7. Observability & Telemetry Integration
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <ToggleRow
            label="Arize Phoenix In-Process Tracing"
            hint="Launches local tracing UI at http://localhost:6006."
            checked={phoenixOn}
            onChange={setPhoenixOn}
          />
          <ToggleRow
            label="Langfuse Tracing"
            hint="Synchronizes LangChain/LangGraph callbacks to Langfuse."
            checked={langfuseOn}
            onChange={setLangfuseOn}
          />
          <ToggleRow
            label="LangSmith Native Tracking"
            hint="Sets LANGCHAIN_TRACING_V2=true for LangSmith runs."
            checked={langsmithOn}
            onChange={setLangsmithOn}
          />
          <ToggleRow
            label="OpenTelemetry OTLP Exporter"
            hint="Pipes W3C spans to external OTLP collectors (Jaeger, Datadog, Prometheus)."
            checked={otlpOn}
            onChange={setOtlpOn}
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Langfuse Public Key
            </label>
            <input
              type="password"
              value={langfusePub}
              onChange={(e) => setLangfusePub(e.target.value)}
              placeholder="pk-lf-..."
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Langfuse Secret Key
            </label>
            <input
              type="password"
              value={langfuseSec}
              onChange={(e) => setLangfuseSec(e.target.value)}
              placeholder="sk-lf-..."
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              Langfuse Host
            </label>
            <input
              type="text"
              value={langfuseHost}
              onChange={(e) => setLangfuseHost(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              LangSmith API Key
            </label>
            <input
              type="password"
              value={langsmithKey}
              onChange={(e) => setLangsmithKey(e.target.value)}
              placeholder="lsv2_..."
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              LangSmith Project
            </label>
            <input
              type="text"
              value={langsmithProj}
              onChange={(e) => setLangsmithProj(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#6B7280] mb-1">
              OTLP Endpoint & Protocol
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={otlpEndpoint}
                onChange={(e) => setOtlpEndpoint(e.target.value)}
                className="flex-1 px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
              />
              <select
                value={otlpProtocol}
                onChange={(e) => setOtlpProtocol(e.target.value)}
                className="px-2.5 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
              >
                <option>gRPC</option>
                <option>HTTP/protobuf</option>
              </select>
            </div>
          </div>
        </div>
      </section>

      {/* 8. Persistence & Database */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-[16px] font-bold text-[#141519] flex items-center gap-2">
            <Database className="w-4 h-4" /> 8. Persistence & Database
          </h3>
          <span
            className={`px-3 py-1 rounded-full text-xs font-bold ${
              persistenceBackend.includes("postgres")
                ? "bg-[#ECFDF5] text-[#065F46]"
                : "bg-[#FEF3C7] text-[#92400E]"
            }`}
          >
            {persistenceBackend.includes("postgres")
              ? "Connected to PostgreSQL"
              : `Fallback: ${persistenceBackend}`}
          </span>
        </div>

        <div>
          <label className="block text-xs font-semibold text-[#6B7280] mb-1">
            Database Connection URL (Supabase / PostgreSQL URI)
          </label>
          <input
            type="password"
            value={dbUrl}
            onChange={(e) => setDbUrl(e.target.value)}
            placeholder="postgresql://postgres:...@db.supabase.co:5432/postgres (leave blank to keep active URI)"
            className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
          />
        </div>

        <div className="flex flex-wrap gap-3 pt-1">
          <button
            type="button"
            onClick={async () => {
              await onResetWorkingMemory();
              setNotice("Working memory, run traces, and idempotency ledger cleared.");
            }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-white border border-[#E5E7EB] hover:border-[#141519] text-xs font-semibold cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" /> Reset Working Memory
          </button>
          <button
            type="button"
            onClick={async () => {
              await onResetMockState();
              setNotice("Mock sandbox emails, calendar events, and drafts reverted to default fixtures.");
            }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-[#FEE2E2] hover:bg-[#FECACA] text-[#991B1B] text-xs font-semibold cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset Mock State
          </button>
        </div>
      </section>
    </form>
  );
}

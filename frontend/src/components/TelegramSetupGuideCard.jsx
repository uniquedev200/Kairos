import React, { useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, Loader2, Save, Sparkles, UserCheck } from "lucide-react";
import { api } from "../api.js";
import { TelegramMascotArtwork } from "./KairosMascotLogo.jsx";

/** Shared guided Telegram Bot onboarding & profile card with hand-drawn mascot artwork. */
export default function TelegramSetupGuideCard({
  stateData,
  onSaved,
  compact = false,
}) {
  const s = stateData?.settings || {};
  const tg = stateData?.messaging?.telegram || {};

  const [chatId, setChatId] = useState(tg.chat_id || s.telegram_chat_id || "");
  const [firstName, setFirstName] = useState(tg.first_name || s.telegram_first_name || "");
  const [lastName, setLastName] = useState(tg.last_name || s.telegram_last_name || "");
  const [botToken, setBotToken] = useState("");
  const [enabled, setEnabled] = useState(() =>
    tg.chat_id ? Boolean(tg.enabled ?? s.telegram_enabled ?? true) : true
  );
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [isError, setIsError] = useState(false);

  useEffect(() => {
    if (!chatId && (tg.chat_id || s.telegram_chat_id)) {
      setChatId(tg.chat_id || s.telegram_chat_id || "");
    }
    if (!firstName && (tg.first_name || s.telegram_first_name)) {
      setFirstName(tg.first_name || s.telegram_first_name || "");
    }
    if (!lastName && (tg.last_name || s.telegram_last_name)) {
      setLastName(tg.last_name || s.telegram_last_name || "");
    }
    if (tg.chat_id && typeof tg.enabled === "boolean") {
      setEnabled(tg.enabled);
    }
  }, [tg.chat_id, tg.first_name, tg.last_name, tg.enabled, s.telegram_chat_id, s.telegram_first_name, s.telegram_last_name]);

  const botUsername = tg.bot_username || "kairos_email_bot";
  const tokenPresent = Boolean(tg.bot_token_present || s.telegram_bot_configured);

  async function handleSaveInfo() {
    if (!chatId.trim()) {
      setIsError(true);
      setStatusMsg("Please enter your numeric Telegram Id from @userinfobot first.");
      return;
    }
    setSaving(true);
    setStatusMsg("");
    setIsError(false);
    try {
      const nextEnabled = !tg.chat_id ? true : enabled;
      if (!tg.chat_id) setEnabled(true);
      const res = await api.setupTelegram({
        chat_id: chatId.trim(),
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        ...(botToken.trim() ? { bot_token: botToken.trim() } : {}),
        enabled: nextEnabled,
        verify: true,
      });
      const resolvedUser = res?.verify?.bot_username || res?.telegram?.bot_username || botUsername;
      if (res?.verify?.ok) {
        setStatusMsg(
          `Connected! Sent verification ping & pending HITL cards to your Telegram via @${resolvedUser}.`
        );
      } else if (res?.verify?.needs_user_start) {
        setStatusMsg(
          `Saved & enabled! Open @${resolvedUser} in Telegram and send /start once so Kairos can deliver alerts.`
        );
      } else {
        setStatusMsg(
          `Saved Telegram info${res?.verify?.detail ? ` (${res.verify.detail})` : ""}.`
        );
      }
      if (onSaved) await onSaved(res);
    } catch (err) {
      setIsError(true);
      setStatusMsg(err.message || "Failed to save Telegram info.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* Header Hand-Drawn Mascot Banner */}
      {!compact && (
        <div className="bg-[#E0F2FE]/60 rounded-[22px] p-4 border border-[#BAE6FD] flex flex-col sm:flex-row items-center gap-4">
          <div className="bg-white rounded-2xl border border-[#BAE6FD] p-2 shrink-0">
            <TelegramMascotArtwork className="w-52 h-28" />
          </div>
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-white border border-[#BAE6FD] text-[11px] font-bold text-[#0369A1]">
              <Sparkles className="w-3 h-3" /> 2-Step Guided Setup
            </div>
            <h4 className="text-[16px] font-bold text-[#141519]">
              Pair Telegram with @{botUsername}
            </h4>
            <p className="text-xs text-[#4B5563] leading-relaxed">
              Get real-time Agent Notifications, urgent alerts, and one-tap HITL Approve / Reject controls right in Telegram — the app you already check every day.
            </p>
          </div>
        </div>
      )}

      {/* Two Design Cards Side-by-Side */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Card 1: @userinfobot */}
        <div className="rounded-[22px] bg-[#F8F9FB] border border-[#ECEEF2] p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <span className="px-2.5 py-0.5 rounded-full bg-[#141519] text-white text-[10px] font-bold uppercase tracking-wider">
              Card 1 · Get Your Info
            </span>
            <a
              href="https://t.me/userinfobot"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#0284C7] hover:underline"
            >
              Open @userinfobot <ExternalLink className="w-3 h-3" />
            </a>
          </div>
          <p className="text-xs text-[#374151] leading-relaxed">
            1. Open{" "}
            <code className="px-1.5 py-0.5 rounded bg-white border border-[#E5E7EB] font-mono text-[11px]">
              @userinfobot
            </code>{" "}
            on Telegram and tap{" "}
            <code className="px-1.5 py-0.5 rounded bg-white border border-[#E5E7EB] font-mono text-[11px]">
              /start
            </code>
            . Copy your <strong>Id</strong>, <strong>First</strong>, and <strong>Last</strong> name below so we authorize only you.
          </p>

          <div className="space-y-2.5 pt-1">
            <div>
              <label className="block text-[11px] font-semibold text-[#6B7280] mb-1">
                Telegram User Id (from @userinfobot) *
              </label>
              <input
                type="text"
                value={chatId}
                onChange={(e) => setChatId(e.target.value)}
                placeholder="e.g. 6817651844"
                className="w-full px-3 py-2 rounded-xl bg-white border border-[#E5E7EB] text-xs font-mono"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] font-semibold text-[#6B7280] mb-1">
                  First Name
                </label>
                <input
                  type="text"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  placeholder="First"
                  className="w-full px-3 py-2 rounded-xl bg-white border border-[#E5E7EB] text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-[#6B7280] mb-1">
                  Last Name
                </label>
                <input
                  type="text"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  placeholder="Last"
                  className="w-full px-3 py-2 rounded-xl bg-white border border-[#E5E7EB] text-xs"
                />
              </div>
            </div>
          </div>
        </div>

        {/* Card 2: @kairos_email_bot Activation */}
        <div className="rounded-[22px] bg-[#F8F9FB] border border-[#ECEEF2] p-4 flex flex-col justify-between space-y-3">
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="px-2.5 py-0.5 rounded-full bg-[#065F46] text-white text-[10px] font-bold uppercase tracking-wider">
                Card 2 · Enable Bot
              </span>
              <a
                href={`https://t.me/${botUsername}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#0284C7] hover:underline"
              >
                Open @{botUsername} <ExternalLink className="w-3 h-3" />
              </a>
            </div>
            <p className="text-xs text-[#374151] leading-relaxed">
              2. Open{" "}
              <code className="px-1.5 py-0.5 rounded bg-white border border-[#E5E7EB] font-mono text-[11px]">
                @{botUsername}
              </code>{" "}
              in Telegram and message{" "}
              <code className="px-1.5 py-0.5 rounded bg-white border border-[#E5E7EB] font-mono text-[11px]">
                /start
              </code>{" "}
              so Kairos can send HITL cards &amp; replies to your chat.
            </p>

            {!tokenPresent && (
              <div>
                <label className="block text-[11px] font-semibold text-[#6B7280] mb-1">
                  Bot Token (Optional override if not in .env)
                </label>
                <input
                  type="password"
                  value={botToken}
                  onChange={(e) => setBotToken(e.target.value)}
                  placeholder="123456:ABC..."
                  className="w-full px-3 py-2 rounded-xl bg-white border border-[#E5E7EB] text-xs"
                />
              </div>
            )}

            <label className="flex items-center justify-between gap-3 p-2.5 rounded-xl bg-white border border-[#E5E7EB] cursor-pointer">
              <span className="text-xs font-semibold text-[#141519] flex items-center gap-1.5">
                <UserCheck className="w-3.5 h-3.5 text-[#10B981]" />
                Enable Telegram HITL &amp; Messaging
              </span>
              <input
                type="checkbox"
                checked={enabled}
                onChange={(e) => setEnabled(e.target.checked)}
                className="w-4 h-4 accent-[#141519]"
              />
            </label>
          </div>

          <div className="space-y-2 pt-1">
            <button
              type="button"
              disabled={saving}
              onClick={handleSaveInfo}
              className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              {saving ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" /> Saving Info...
                </>
              ) : (
                <>
                  <Save className="w-3.5 h-3.5" /> Save Info
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {statusMsg && (
        <div
          className={`p-3 rounded-2xl border text-xs font-semibold flex flex-wrap items-center justify-between gap-2 ${
            isError
              ? "bg-[#FEF2F2] border-[#FECACA] text-[#991B1B]"
              : "bg-[#ECFDF5] border-[#A7F3D0] text-[#065F46]"
          }`}
        >
          <span className="flex items-center gap-2">
            {!isError && <CheckCircle2 className="w-4 h-4 shrink-0" />}
            {statusMsg}
          </span>
        </div>
      )}
    </div>
  );
}

import React, { useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, Loader2, Send, Sparkles, UserCheck } from "lucide-react";
import { api } from "../api.js";

/** Shared guided Telegram Bot (@Kairos_email_bot) onboarding & profile card with cartoons. */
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
  const [enabled, setEnabled] = useState(
    tg.enabled ?? s.telegram_enabled ?? true
  );
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [needsUserStart, setNeedsUserStart] = useState(false);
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
  }, [tg.chat_id, tg.first_name, tg.last_name, s.telegram_chat_id, s.telegram_first_name, s.telegram_last_name]);

  const botUsername = tg.bot_username || "kairos_email_bot";
  const tokenPresent = Boolean(tg.bot_token_present || s.telegram_bot_configured);

  async function handleSaveAndVerify(verify = true) {
    if (!chatId.trim()) {
      setIsError(true);
      setStatusMsg("Please enter your numeric Telegram Id from @userinfobot first.");
      return;
    }
    setSaving(true);
    setStatusMsg("");
    setIsError(false);
    setNeedsUserStart(false);
    try {
      const res = await api.setupTelegram({
        chat_id: chatId.trim(),
        first_name: firstName.trim(),
        last_name: lastName.trim(),
        ...(botToken.trim() ? { bot_token: botToken.trim() } : {}),
        enabled,
        verify,
      });
      const v = res?.verify;
      if (verify && v) {
        if (v.ok) {
          setIsError(false);
          setStatusMsg(v.detail || "Telegram bot verified & connected!");
        } else {
          setIsError(true);
          setNeedsUserStart(Boolean(v.needs_user_start));
          setStatusMsg(v.detail || "Could not reach Telegram chat yet.");
        }
      } else {
        setStatusMsg("Saved Telegram profile & HITL preferences.");
      }
      if (onSaved) await onSaved(res);
    } catch (err) {
      setIsError(true);
      setStatusMsg(err.message || "Failed to save Telegram configuration.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* Header Cartoon Banner */}
      {!compact && (
        <div className="bg-[#E0F2FE]/60 rounded-[22px] p-4 border border-[#BAE6FD] flex flex-col sm:flex-row items-center gap-4">
          <img
            src="/assets/kairos-telegram-cartoon.jpg"
            alt="Kairos Telegram Bot Mascot"
            className="w-48 h-28 object-cover rounded-2xl border border-[#141519]/10 bg-white shrink-0"
          />
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-white border border-[#BAE6FD] text-[11px] font-bold text-[#0369A1]">
              <Sparkles className="w-3 h-3" /> 2-Step Guided Setup
            </div>
            <h4 className="text-[16px] font-bold text-[#141519]">
              Pair Your Telegram Account with @{botUsername}
            </h4>
            <p className="text-xs text-[#4B5563] leading-relaxed">
              Approve/Reject pending HITL emails &amp; meetings straight from Telegram buttons, or chat with Kairos from anywhere.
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
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={saving}
                onClick={() => handleSaveAndVerify(false)}
                className="px-3.5 py-2 rounded-full bg-white border border-[#E5E7EB] hover:border-[#141519] text-xs font-semibold text-[#141519] cursor-pointer disabled:opacity-50"
              >
                Save Info Only
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={() => handleSaveAndVerify(true)}
                className="flex-1 inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
              >
                {saving ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" /> Saving &amp; Pinging...
                  </>
                ) : (
                  <>
                    <Send className="w-3.5 h-3.5" /> Save &amp; Verify @{botUsername}
                  </>
                )}
              </button>
            </div>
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
          {needsUserStart && (
            <a
              href={`https://t.me/${botUsername}?start=kairos`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-[#141519] text-white text-[11px]"
            >
              Message /start to @{botUsername} <ExternalLink className="w-3 h-3" />
            </a>
          )}
        </div>
      )}
    </div>
  );
}

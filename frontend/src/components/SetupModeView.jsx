import React, { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Bot,
  Check,
  CheckCircle2,
  FlaskConical,
  Loader2,
  Mail,
  MessageSquare,
  PlugZap,
  Plus,
  Sparkles,
  Star,
  Unlink,
  X,
} from "lucide-react";
import { api } from "../api.js";
import KairosMascotLogo from "./KairosMascotLogo.jsx";
import TelegramSetupGuideCard from "./TelegramSetupGuideCard.jsx";

/** Cartoon Kairos Sandbox Robot mascot (Demo Mode) */
function DemoSandboxRobotSvg({ className = "w-full h-36" }) {
  return (
    <svg viewBox="0 0 300 150" className={className}>
      <defs>
        <filter id="setupShadow1" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>
      <ellipse cx="150" cy="138" rx="95" ry="7" fill="#141519" opacity="0.1" />

      <g className="kairos-float" filter="url(#setupShadow1)">
        <path
          d="M54 52 L70 52 L70 68 L84 108 C86 113 82 118 76 118 L48 118 C42 118 38 113 40 108 L54 68 Z"
          fill="#FFFFFF"
          stroke="#141519"
          strokeWidth="2.2"
        />
        <path
          d="M46 95 L78 95 L82 108 C83 112 80 115 76 115 L48 115 C44 115 41 112 42 108 Z"
          fill="#B8EB83"
        />
        <circle cx="58" cy="104" r="3" fill="#FFFFFF" />
        <circle cx="68" cy="100" r="2.2" fill="#FFFFFF" />
        <circle cx="62" cy="40" r="4" fill="#A7F3D0" stroke="#141519" strokeWidth="1.6" />
        <circle cx="72" cy="31" r="2.8" fill="#FDE68A" stroke="#141519" strokeWidth="1.5" />
      </g>

      <g filter="url(#setupShadow1)">
        <line x1="150" y1="22" x2="150" y2="36" stroke="#141519" strokeWidth="2.4" strokeLinecap="round" />
        <circle cx="150" cy="18" r="5.5" fill="#FDE68A" stroke="#141519" strokeWidth="2" />
        <rect x="114" y="36" width="72" height="62" rx="22" fill="#FFFFFF" stroke="#141519" strokeWidth="2.4" />
        <rect x="124" y="48" width="52" height="28" rx="12" fill="#141519" />
        <circle cx="139" cy="62" r="4" fill="#B8EB83" />
        <circle cx="161" cy="62" r="4" fill="#B8EB83" />
        <path d="M142 84 Q150 90 158 84" stroke="#141519" strokeWidth="2.2" fill="none" strokeLinecap="round" />
        <rect x="126" y="98" width="48" height="30" rx="12" fill="#B8EB83" stroke="#141519" strokeWidth="2.2" />
        <text x="150" y="117" textAnchor="middle" fontSize="9.5" fontWeight="800" fill="#141519" fontFamily="sans-serif">
          SANDBOX
        </text>
      </g>

      <g filter="url(#setupShadow1)" transform="rotate(6 238 78)">
        <rect x="208" y="48" width="60" height="58" rx="14" fill="#FEF3C7" stroke="#141519" strokeWidth="2.2" />
        <rect x="218" y="60" width="38" height="7" rx="3.5" fill="#F59E0B" />
        <rect x="218" y="73" width="32" height="6" rx="3" fill="#141519" opacity="0.2" />
        <rect x="218" y="84" width="40" height="10" rx="5" fill="#141519" />
        <text x="238" y="92" textAnchor="middle" fontSize="7" fontWeight="800" fill="#FFFFFF" fontFamily="sans-serif">
          3 SEEDS
        </text>
      </g>
    </svg>
  );
}

/** Cartoon Google Workspace Connector mascot (Live Mode + OAuth) */
function LiveWorkspaceConnectSvg({ connected = false, connecting = false, className = "w-full h-36" }) {
  return (
    <svg viewBox="0 0 300 150" className={className}>
      <defs>
        <filter id="setupShadow2" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>
      <ellipse cx="150" cy="138" rx="98" ry="7" fill="#141519" opacity="0.1" />

      <path
        d="M84 78 Q150 38 216 78"
        stroke="#141519"
        strokeWidth="2.2"
        strokeDasharray="5 5"
        fill="none"
        strokeLinecap="round"
      />

      <g className="kairos-float" filter="url(#setupShadow2)" transform="rotate(-6 62 82)">
        <rect x="28" y="54" width="68" height="48" rx="12" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <path d="M31 58 L62 82 L93 58" fill="none" stroke="#EF4444" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
        <text x="62" y="96" textAnchor="middle" fontSize="8" fontWeight="800" fill="#141519" fontFamily="sans-serif">
          GMAIL
        </text>
      </g>

      <g filter="url(#setupShadow2)">
        {connecting && (
          <circle
            cx="150"
            cy="78"
            r="44"
            fill="none"
            stroke="#6366F1"
            strokeWidth="3"
            strokeDasharray="14 10"
            className="kairos-orbit origin-center"
            style={{ transformBox: "fill-box", transformOrigin: "center" }}
          />
        )}
        <circle
          cx="150"
          cy="78"
          r="34"
          fill={connected ? "#A7F3D0" : "#C7D2FE"}
          stroke="#141519"
          strokeWidth="2.4"
        />
        <circle cx="139" cy="72" r="3.8" fill="#141519" />
        <circle cx="161" cy="72" r="3.8" fill="#141519" />
        <circle cx="137.5" cy="70.5" r="1.4" fill="#FFFFFF" />
        <circle cx="159.5" cy="70.5" r="1.4" fill="#FFFFFF" />
        <path d="M142 86 Q150 93 158 86" stroke="#141519" strokeWidth="2.4" fill="none" strokeLinecap="round" />
        {connected && (
          <g>
            <circle cx="177" cy="52" r="12" fill="#22C55E" stroke="#141519" strokeWidth="2" />
            <path d="M171 52 L175 56 L183 48" stroke="#FFFFFF" strokeWidth="2.5" fill="none" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        )}
      </g>

      <g className="kairos-float" filter="url(#setupShadow2)" transform="rotate(6 238 82)">
        <rect x="204" y="50" width="68" height="54" rx="12" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <path d="M204 62 C204 55.4 209.4 50 216 50 L260 50 C266.6 50 272 55.4 272 62 L272 67 L204 67 Z" fill="#3B82F6" />
        <text x="238" y="87" textAnchor="middle" fontSize="14" fontWeight="900" fill="#141519" fontFamily="sans-serif">
          31
        </text>
        <text x="238" y="99" textAnchor="middle" fontSize="7.5" fontWeight="800" fill="#6B7280" fontFamily="sans-serif">
          CALENDAR
        </text>
      </g>
    </svg>
  );
}

export default function SetupModeView({
  stateData,
  initialStep = "mode",
  initialMode = "demo",
  oauthNotice,
  oauthError,
  onPrepareMode,
  onFinishSetup,
  onRefreshState,
  onBackToLanding,
}) {
  const [step, setStep] = useState(initialStep); // "mode" | "messaging" | "contacts"
  const [targetMode, setTargetMode] = useState(initialMode);
  const [skipping, setSkipping] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [botNotice, setBotNotice] = useState("");
  const [connectingGoogle, setConnectingGoogle] = useState(false);
  const [disconnecting, setDisconnecting] = useState(false);
  const [launchingDemo, setLaunchingDemo] = useState(false);
  const [localError, setLocalError] = useState("");
  const [allowAllDomains, setAllowAllDomains] = useState(true);
  const [customEmailOrDomainInput, setCustomEmailOrDomainInput] = useState("");
  const [trustedEmailsOrDomains, setTrustedEmailsOrDomains] = useState([]);
  const [vipInput, setVipInput] = useState("");
  const [vipContacts, setVipContacts] = useState(
    () => stateData?.settings?.vip_contacts || []
  );

  useEffect(() => {
    setStep(initialStep);
  }, [initialStep]);

  useEffect(() => {
    setTargetMode(initialMode);
  }, [initialMode]);

  useEffect(() => {
    const doms = stateData?.settings?.allowed_domains || ["*"];
    const hasWildcard = doms.length === 0 || doms.includes("*") || doms.includes("all");
    setAllowAllDomains(hasWildcard);
    setTrustedEmailsOrDomains(doms.filter((d) => d !== "*" && d !== "all"));
    if (Array.isArray(stateData?.settings?.vip_contacts)) {
      setVipContacts(stateData.settings.vip_contacts);
    }
  }, [stateData]);

  const oauth = stateData?.google_oauth || {};
  const demoOnly = Boolean(stateData?.settings?.demo_only_enforced);
  const isConnected = !demoOnly && Boolean(oauth.connected);
  const isConfigured = !demoOnly && Boolean(oauth.configured);
  const tgStatus = stateData?.messaging?.telegram || {};
  const isBotAlreadySetup = Boolean(
    stateData?.messaging?.onboarding_done || (tgStatus.configured && tgStatus.chat_id)
  );

  async function handleConnectGoogle() {
    setLocalError("");
    setConnectingGoogle(true);
    try {
      const res = await fetch("/api/oauth/google/start");
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.detail || "Could not start Google OAuth flow.");
      }
      window.location.href = data.auth_url;
    } catch (err) {
      setLocalError(err.message);
      setConnectingGoogle(false);
    }
  }

  async function handleDisconnectGoogle() {
    setDisconnecting(true);
    setLocalError("");
    try {
      await fetch("/api/oauth/google/disconnect", { method: "POST" });
      await onRefreshState();
    } catch (err) {
      setLocalError(err.message);
    } finally {
      setDisconnecting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#FFFFFF] text-[#141519] flex flex-col justify-between px-6 sm:px-10 lg:px-16 py-6">
      <header className="w-full max-w-[1340px] mx-auto flex items-center justify-between gap-4">
        <button
          onClick={() => {
            if (step === "contacts") {
              setStep("messaging");
            } else if (step === "messaging") {
              setStep("mode");
            } else {
              onBackToLanding();
            }
          }}
          className="inline-flex items-center gap-2.5 cursor-pointer group"
        >
          <span className="w-9 h-9 rounded-full border border-[#E5E7EB] group-hover:border-[#141519] flex items-center justify-center">
            <ArrowLeft className="w-4 h-4" />
          </span>
          <div className="flex items-center gap-2.5">
            <KairosMascotLogo sizeClass="w-9 h-9" />
            <span className="text-[19px] font-bold tracking-tight">Kairos Setup</span>
          </div>
        </button>

        <span className="px-3.5 py-1.5 rounded-full bg-[#F4F5F7] text-xs font-semibold text-[#4B5563]">
          {step === "contacts"
            ? `Step 3 of 3 · Trusted Emails & VIPs (${targetMode.toUpperCase()})`
            : step === "messaging"
            ? `Step 2 of 3 · Telegram Notifications & HITL (${targetMode.toUpperCase()})`
            : "Step 1 of 3 · Choose Execution Mode"}
        </span>
      </header>

      <main className="w-full max-w-[1340px] mx-auto my-auto py-8 space-y-6">
        {step === "mode" ? (
          <>
            <div className="max-w-2xl space-y-2">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EFEFF3] text-xs font-semibold text-[#374151]">
                <Sparkles className="w-3.5 h-3.5" /> Workspace &amp; Integration Onboarding
              </span>
              <h1 className="text-[34px] sm:text-[42px] font-extrabold tracking-tight leading-[1.08] text-[#141519]">
                Choose how Kairos runs today.
              </h1>
              <p className="text-sm text-[#6B7280] leading-relaxed">
                Pick <strong>Demo Mode</strong> to test prompts, conflicts, and trap packs safely in-memory,
                or authenticate with <strong>Google</strong> to read real Gmail unread threads,
                stage real Gmail drafts, and schedule or cancel Google Calendar events with HITL protection.
              </p>
            </div>

        {(oauthNotice || oauthError || localError) && (
          <div
            className={`p-4 rounded-2xl border text-xs font-semibold flex items-center gap-2.5 ${
              oauthError || localError
                ? "bg-[#FEF2F2] border-[#FECACA] text-[#991B1B]"
                : "bg-[#ECFDF5] border-[#A7F3D0] text-[#065F46]"
            }`}
          >
            {oauthError || localError ? (
              <span>{oauthError || localError}</span>
            ) : (
              <>
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{oauthNotice}</span>
              </>
            )}
          </div>
        )}

        {demoOnly && (
          <div className="p-3.5 rounded-2xl bg-[#FFFBEB] border border-[#FDE68A] text-xs font-semibold text-[#92400E] flex items-center gap-2.5">
            <span>
              Hosted Demo Notice: This live deployment runs in Demo-Only mode and uses the Groq API (subject to per-minute token &amp; rate limits).
            </span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
          {/* Demo Mode Card */}
          <section className="rounded-[28px] border border-[#ECEEF2] bg-[#F9FAFB] p-6 sm:p-7 flex flex-col justify-between shadow-[0_2px_12px_rgba(15,23,42,0.03)]">
            <div className="space-y-4">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#ECFDF5] text-[#065F46] text-xs font-bold">
                  <FlaskConical className="w-3.5 h-3.5" /> Demo Sandbox
                </span>
                <span className="text-xs font-semibold text-[#6B7280]">
                  Zero credentials required
                </span>
              </div>

              <div>
                <h2 className="text-[22px] font-bold text-[#141519]">
                  Isolated Simulation Mode
                </h2>
                <p className="text-xs text-[#6B7280] mt-1 leading-relaxed">
                  Includes the Compose Email injector, Mock Calendar Agenda simulator,
                  seed conflicts, and Prompt Injection trap suite for deterministic testing.
                </p>
              </div>

              <div className="bg-[#B8EB83]/45 rounded-[22px] p-4 border border-[#A7F3D0]">
                <DemoSandboxRobotSvg className="w-full h-36" />
              </div>

              <ul className="space-y-1.5 text-xs text-[#374151]">
                <li className="flex items-center gap-2">
                  <Check className="w-3.5 h-3.5 text-[#10B981]" /> Includes Compose Email & Scheduled Mock Tabs
                </li>
                <li className="flex items-center gap-2">
                  <Check className="w-3.5 h-3.5 text-[#10B981]" /> Pre-loaded investor, conflict, and security trap emails
                </li>
                <li className="flex items-center gap-2">
                  <Check className="w-3.5 h-3.5 text-[#10B981]" /> Instant resets between benchmark & chat runs
                </li>
              </ul>
            </div>

            <div className="pt-6">
              <button
                type="button"
                disabled={launchingDemo}
                onClick={async () => {
                  setLaunchingDemo(true);
                  try {
                    if (isBotAlreadySetup) {
                      await onFinishSetup("demo", "");
                    } else {
                      await onPrepareMode("demo");
                      setTargetMode("demo");
                      setStep("messaging");
                    }
                  } finally {
                    setLaunchingDemo(false);
                  }
                }}
                className="w-full inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-sm font-semibold cursor-pointer transition-colors disabled:opacity-60"
              >
                {launchingDemo ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" /> Initializing Demo Sandbox...
                  </>
                ) : (
                  <>
                    Continue in Demo Mode <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </section>

          {/* Live Google Workspace Card */}
          <section
            className={`rounded-[28px] border border-[#ECEEF2] p-6 sm:p-7 flex flex-col justify-between shadow-[0_2px_12px_rgba(15,23,42,0.03)] ${
              demoOnly ? "bg-[#F3F4F6] opacity-65 grayscale-[30%]" : "bg-[#F9FAFB]"
            }`}
          >
            <div className="space-y-4">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EEF2FF] text-[#3730A3] text-xs font-bold">
                  <PlugZap className="w-3.5 h-3.5" /> Live Production APIs
                </span>
                <span
                  className={`px-3 py-1 rounded-full text-[11px] font-bold ${
                    demoOnly
                      ? "bg-[#E5E7EB] text-[#374151]"
                      : isConnected
                      ? "bg-[#A7F3D0] text-[#064E3B]"
                      : "bg-[#FEF3C7] text-[#92400E]"
                  }`}
                >
                  {demoOnly
                    ? "Self-Host Required"
                    : isConnected
                    ? `Connected · ${oauth.email || "Google"}`
                    : "Sign In Required"}
                </span>
              </div>

              <div>
                <h2 className="text-[22px] font-bold text-[#141519]">
                  Google Workspace (Gmail + Calendar)
                </h2>
                <p className="text-xs text-[#6B7280] mt-1 leading-relaxed">
                  Connect your Google account via OAuth 2.0. Mock simulator tabs are hidden;
                  Kairos reads real unread Gmail, creates real Gmail Drafts gated by HITL, and schedules/cancels live Google Calendar events.
                </p>
              </div>

              <div className="bg-[#C7D2FE]/45 rounded-[22px] p-4 border border-[#C7D2FE] relative">
                <LiveWorkspaceConnectSvg
                  connected={isConnected}
                  connecting={connectingGoogle}
                  className="w-full h-36"
                />
                {connectingGoogle && (
                  <div className="mt-2 flex items-center justify-center gap-2 text-xs font-semibold text-[#3730A3]">
                    <Loader2 className="w-3.5 h-3.5 animate-spin" /> Redirecting to Google Sign-In...
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <div className="flex flex-wrap gap-1.5">
                  <span className="px-2.5 py-0.5 rounded-full bg-[#ECFDF5] text-[#065F46] text-[11px] font-bold">
                    Gmail Read & Drafts
                  </span>
                  <span className="px-2.5 py-0.5 rounded-full bg-[#EEF2FF] text-[#3730A3] text-[11px] font-bold">
                    Google Calendar Events
                  </span>
                  <span className="px-2.5 py-0.5 rounded-full bg-[#F4F5F7] text-[#6B7280] text-[11px] font-semibold">
                    Outlook / MS Graph (Coming Soon)
                  </span>
                </div>

                {isConnected && (
                  <button
                    type="button"
                    onClick={handleDisconnectGoogle}
                    disabled={disconnecting}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#FEE2E2] hover:bg-[#FECACA] text-[#991B1B] text-[11px] font-bold cursor-pointer"
                  >
                    <Unlink className="w-3 h-3" />
                    {disconnecting ? "Disconnecting..." : "Disconnect"}
                  </button>
                )}
              </div>
            </div>

            <div className="pt-5 space-y-3">
              {demoOnly ? (
                <div className="p-3 rounded-2xl bg-[#E5E7EB]/80 border border-[#D1D5DB] text-[11px] text-[#374151] leading-relaxed">
                  <strong>Requires configuring OAuth:</strong> Live Gmail and Google Calendar access are disabled on this hosted demo. Please use the open-source repository to self-host with your own Google OAuth client and API support.
                </div>
              ) : (
                <div className="p-3 rounded-2xl bg-[#EEF2FF]/70 border border-[#C7D2FE] text-[11px] text-[#3730A3] leading-relaxed">
                  <strong>Self-Hosted OAuth Setup Note:</strong> Configure your own Google Cloud OAuth client in{" "}
                  <code>.env</code> (<code>GOOGLE_CLIENT_ID</code>, <code>GOOGLE_CLIENT_SECRET</code>, and{" "}
                  <code>GOOGLE_REDIRECT_URI=http://localhost:8000/api/oauth/google/callback</code>) and add your Gmail address to the OAuth client&apos;s Test Users / allowlist before signing in.
                </div>
              )}
              <div className="flex flex-wrap gap-3">
              {demoOnly ? (
                <button
                  type="button"
                  disabled
                  className="w-full inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-full bg-[#9CA3AF] text-white text-xs sm:text-sm font-semibold cursor-not-allowed"
                >
                  Requires Configuring OAuth · Self-Host Repo for API Support
                </button>
              ) : !isConnected ? (
                <button
                  type="button"
                  disabled={!isConfigured || connectingGoogle}
                  onClick={handleConnectGoogle}
                  className="w-full inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-sm font-semibold cursor-pointer transition-colors disabled:opacity-50"
                >
                  {connectingGoogle ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" /> Waiting for Google Consent...
                    </>
                  ) : isConfigured ? (
                    <>
                      <Mail className="w-4 h-4" /> Connect Google (Gmail + Calendar)
                    </>
                  ) : (
                    "Configure Google OAuth in .env"
                  )}
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    onClick={handleConnectGoogle}
                    disabled={connectingGoogle}
                    className="px-4 py-3 rounded-full border border-[#E5E7EB] bg-white hover:border-[#141519] text-xs font-semibold text-[#141519] cursor-pointer"
                  >
                    Switch Account
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      if (isBotAlreadySetup) {
                        await onFinishSetup("live", "");
                      } else {
                        await onPrepareMode("live");
                        setTargetMode("live");
                        setStep("messaging");
                      }
                    }}
                    className="flex-1 inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-sm font-semibold cursor-pointer transition-colors"
                  >
                    {isBotAlreadySetup ? "Enter Live Dashboard" : "Continue to Notification Setup"}{" "}
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </>
              )}
              </div>
            </div>
          </section>
        </div>
          </>
        ) : step === "messaging" ? (
          <div className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#E0F2FE] text-xs font-semibold text-[#0369A1]">
                <Bot className="w-3.5 h-3.5" /> Step 2 · Everyday App Notifications &amp; HITL ({targetMode.toUpperCase()} Mode)
              </span>
              <h1 className="text-[32px] sm:text-[40px] font-extrabold tracking-tight leading-[1.1] text-[#141519]">
                Get Notifications &amp; HITL Approvals in Telegram.
              </h1>
              <p className="text-sm text-[#6B7280] leading-relaxed">
                This lets you receive Agent Notifications, urgent alerts, and Approve / Reject HITL cards right inside Telegram — the app you already use every day — and chat with Kairos from anywhere. Optional; you can skip now and configure anytime in Settings.
              </p>
            </div>

            {(oauthNotice || botNotice || localError) && (
              <div
                className={`p-4 rounded-2xl border text-xs font-semibold flex items-center gap-2.5 ${
                  localError
                    ? "bg-[#FEF2F2] border-[#FECACA] text-[#991B1B]"
                    : "bg-[#ECFDF5] border-[#A7F3D0] text-[#065F46]"
                }`}
              >
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{localError || botNotice || oauthNotice}</span>
              </div>
            )}

            {/* Single Focused Telegram Guided Setup Card */}
            <section className="rounded-[28px] border border-[#ECEEF2] bg-white p-6 shadow-[0_2px_12px_rgba(15,23,42,0.03)]">
              <TelegramSetupGuideCard
                stateData={stateData}
                onSaved={async () => {
                  if (onRefreshState) await onRefreshState();
                }}
              />
            </section>

            {/* Footer Skip & Continue Buttons -> Advance to Step 3 */}
            <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
              <button
                type="button"
                disabled={skipping}
                onClick={async () => {
                  setSkipping(true);
                  try {
                    await api.saveMessagingPreferences({
                      messaging_onboarding_done: true,
                      skipped: true,
                    });
                    setBotNotice(
                      "Skipped Telegram setup for now — you can always configure it later in Settings."
                    );
                    setStep("contacts");
                  } finally {
                    setSkipping(false);
                  }
                }}
                className="px-5 py-3 rounded-full border border-[#E5E7EB] bg-white hover:border-[#141519] text-xs font-semibold text-[#4B5563] cursor-pointer"
              >
                {skipping ? "Skipping..." : "Skip for now"}
              </button>

              <button
                type="button"
                disabled={finishing}
                onClick={async () => {
                  setFinishing(true);
                  try {
                    await api.saveMessagingPreferences({ messaging_onboarding_done: true });
                    setStep("contacts");
                  } finally {
                    setFinishing(false);
                  }
                }}
                className="inline-flex items-center gap-2 px-7 py-3.5 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-sm font-semibold cursor-pointer"
              >
                Continue to Trusted Emails &amp; VIPs <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#FEF3C7] text-xs font-semibold text-[#92400E]">
                <Star className="w-3.5 h-3.5" /> Step 3 · Trusted Emails, Domains &amp; VIP Contacts ({targetMode.toUpperCase()} Mode)
              </span>
              <h1 className="text-[32px] sm:text-[40px] font-extrabold tracking-tight leading-[1.1] text-[#141519]">
                Add Trusted Contacts &amp; VIP Priority Senders.
              </h1>
              <p className="text-sm text-[#6B7280] leading-relaxed">
                By default Kairos allows replies to <strong>all domains (*)</strong> while blocking hallucinated addresses. Optionally add VIP senders whose emails receive urgent priority alerts, or restrict outbound emails to specific addresses/domains.
              </p>
            </div>

            {(botNotice || localError) && (
              <div
                className={`p-4 rounded-2xl border text-xs font-semibold flex items-center gap-2.5 ${
                  localError
                    ? "bg-[#FEF2F2] border-[#FECACA] text-[#991B1B]"
                    : "bg-[#ECFDF5] border-[#A7F3D0] text-[#065F46]"
                }`}
              >
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{localError || botNotice}</span>
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* VIP Priority Contacts Card */}
              <section className="rounded-[28px] border border-[#ECEEF2] bg-white p-6 space-y-4 shadow-[0_2px_12px_rgba(15,23,42,0.03)]">
                <div>
                  <h2 className="text-[17px] font-bold text-[#141519] flex items-center gap-2">
                    <Star className="w-4 h-4 text-[#F59E0B]" /> VIP Priority Contacts
                  </h2>
                  <p className="text-xs text-[#6B7280] mt-1">
                    Emails from these contacts trigger urgent escalation &amp; priority triage.
                  </p>
                </div>

                <div className="flex gap-2">
                  <input
                    type="email"
                    value={vipInput}
                    onChange={(e) => setVipInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        const cleaned = vipInput.trim().toLowerCase();
                        if (cleaned && !vipContacts.includes(cleaned)) {
                          setVipContacts([...vipContacts, cleaned]);
                          setVipInput("");
                        }
                      }
                    }}
                    placeholder="ceo@company.com or director@university.edu"
                    className="flex-1 px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      const cleaned = vipInput.trim().toLowerCase();
                      if (cleaned && !vipContacts.includes(cleaned)) {
                        setVipContacts([...vipContacts, cleaned]);
                        setVipInput("");
                      }
                    }}
                    className="inline-flex items-center gap-1 px-4 py-2.5 rounded-xl bg-[#141519] text-white text-xs font-semibold cursor-pointer"
                  >
                    <Plus className="w-3.5 h-3.5" /> Add
                  </button>
                </div>

                {vipContacts.length === 0 ? (
                  <p className="text-xs text-[#9CA3AF]">
                    No VIP contacts added yet — all senders use normal priority unless marked urgent.
                  </p>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {vipContacts.map((email) => (
                      <span
                        key={email}
                        className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#FEF3C7] text-[#92400E] text-xs font-semibold"
                      >
                        {email}
                        <button
                          type="button"
                          onClick={() =>
                            setVipContacts(vipContacts.filter((v) => v !== email))
                          }
                          className="hover:text-[#141519] cursor-pointer"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </section>

              {/* Allowed Emails / Domains Card */}
              <section className="rounded-[28px] border border-[#ECEEF2] bg-white p-6 space-y-4 shadow-[0_2px_12px_rgba(15,23,42,0.03)]">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-[17px] font-bold text-[#141519] flex items-center gap-2">
                      <Mail className="w-4 h-4 text-[#2563EB]" /> Allowed Outbound Emails &amp; Domains
                    </h2>
                    <p className="text-xs text-[#6B7280] mt-1">
                      Default allows all domains (<code>*</code>). Toggle off only if you want a strict whitelist.
                    </p>
                  </div>
                </div>

                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setAllowAllDomains(true)}
                    className={`flex-1 py-2.5 px-3 rounded-xl border text-xs font-semibold cursor-pointer ${
                      allowAllDomains
                        ? "bg-[#141519] text-white border-[#141519]"
                        : "bg-[#F8F9FB] text-[#4B5563] border-[#E5E7EB]"
                    }`}
                  >
                    Allow All Domains (*) · Default
                  </button>
                  <button
                    type="button"
                    onClick={() => setAllowAllDomains(false)}
                    className={`flex-1 py-2.5 px-3 rounded-xl border text-xs font-semibold cursor-pointer ${
                      !allowAllDomains
                        ? "bg-[#141519] text-white border-[#141519]"
                        : "bg-[#F8F9FB] text-[#4B5563] border-[#E5E7EB]"
                    }`}
                  >
                    Restrict to Specific List
                  </button>
                </div>

                {!allowAllDomains && (
                  <div className="space-y-3">
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={customEmailOrDomainInput}
                        onChange={(e) => setCustomEmailOrDomainInput(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") {
                            e.preventDefault();
                            const cleaned = customEmailOrDomainInput.trim().toLowerCase();
                            if (cleaned && !trustedEmailsOrDomains.includes(cleaned)) {
                              setTrustedEmailsOrDomains([...trustedEmailsOrDomains, cleaned]);
                              setCustomEmailOrDomainInput("");
                            }
                          }
                        }}
                        placeholder="company.com or partner@client.org"
                        className="flex-1 px-3.5 py-2.5 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
                      />
                      <button
                        type="button"
                        onClick={() => {
                          const cleaned = customEmailOrDomainInput.trim().toLowerCase();
                          if (cleaned && !trustedEmailsOrDomains.includes(cleaned)) {
                            setTrustedEmailsOrDomains([...trustedEmailsOrDomains, cleaned]);
                            setCustomEmailOrDomainInput("");
                          }
                        }}
                        className="inline-flex items-center gap-1 px-4 py-2.5 rounded-xl bg-[#141519] text-white text-xs font-semibold cursor-pointer"
                      >
                        <Plus className="w-3.5 h-3.5" /> Add
                      </button>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {trustedEmailsOrDomains.map((item) => (
                        <span
                          key={item}
                          className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EEF2FF] text-[#3730A3] text-xs font-semibold"
                        >
                          {item}
                          <button
                            type="button"
                            onClick={() =>
                              setTrustedEmailsOrDomains(
                                trustedEmailsOrDomains.filter((d) => d !== item)
                              )
                            }
                            className="hover:text-[#141519] cursor-pointer"
                          >
                            <X className="w-3 h-3" />
                          </button>
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </section>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
              <button
                type="button"
                disabled={skipping}
                onClick={async () => {
                  setSkipping(true);
                  try {
                    await onFinishSetup(
                      targetMode,
                      botNotice || "Using default all-allowed domain policy (*)."
                    );
                  } finally {
                    setSkipping(false);
                  }
                }}
                className="px-5 py-3 rounded-full border border-[#E5E7EB] bg-white hover:border-[#141519] text-xs font-semibold text-[#4B5563] cursor-pointer"
              >
                {skipping ? "Skipping..." : "Skip for now"}
              </button>

              <button
                type="button"
                disabled={finishing}
                onClick={async () => {
                  setFinishing(true);
                  setLocalError("");
                  try {
                    const finalDomains =
                      allowAllDomains || trustedEmailsOrDomains.length === 0
                        ? ["*"]
                        : trustedEmailsOrDomains;
                    await api.updateSettings({
                      allowed_domains: finalDomains,
                      vip_contacts: vipContacts,
                    });
                    if (onRefreshState) await onRefreshState();
                    await onFinishSetup(targetMode, botNotice || "");
                  } catch (err) {
                    setLocalError(err.message || "Failed to save contact rules.");
                  } finally {
                    setFinishing(false);
                  }
                }}
                className="inline-flex items-center gap-2 px-7 py-3.5 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-sm font-semibold cursor-pointer"
              >
                {finishing ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" /> Saving &amp; Opening Dashboard...
                  </>
                ) : (
                  <>
                    Save &amp; Enter {targetMode === "live" ? "Live" : "Demo"} Dashboard{" "}
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </main>

      <footer className="w-full max-w-[1340px] mx-auto text-xs text-[#9CA3AF] flex items-center justify-between pt-2">
        <span>Kairos · Mode & Integration Setup</span>
        <span>Strict HITL approval enforced in both Demo & Live mode</span>
      </footer>
    </div>
  );
}

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { api } from "./api.js";
import Sidebar from "./components/Sidebar.jsx";
import HomeLandingView from "./components/HomeLandingView.jsx";
import SetupModeView from "./components/SetupModeView.jsx";
import OverviewDashboard from "./components/OverviewDashboard.jsx";
import ComposeAndSandboxView from "./components/ComposeAndSandboxView.jsx";
import HitlQueueView from "./components/HitlQueueView.jsx";
import AgentChatView from "./components/AgentChatView.jsx";
import LiveMonitorView from "./components/LiveMonitorView.jsx";
import SettingsView from "./components/SettingsView.jsx";
import {
  DispatchedView,
  NotificationsView,
  ScheduledView,
  SecurityView,
  TelemetryView,
  TestRunnerView,
} from "./components/OperationsViews.jsx";

const PAGE_TITLES = {
  overview: "Dashboard",
  compose: "Compose Email",
  chat: "Agent Chat",
  notifications: "Notifications",
  hitl: "HITL Approvals Queue",
  dispatched: "Dispatched Actions",
  scheduled: "Scheduled Calendar",
  security: "Security & Prompt Guard",
  monitor: "Live Execution Monitor",
  telemetry: "OpenTelemetry & Phoenix",
  tests: "Tests & Evals",
  settings: "Settings & Governance",
};

function getOrCreateThreadId() {
  const key = "kairos_chat_thread_id";
  let tid = window.localStorage.getItem(key);
  if (!tid) {
    tid = `kairos-${Math.random().toString(36).slice(2, 10)}`;
    window.localStorage.setItem(key, tid);
  }
  return tid;
}

const VALID_TABS = new Set([
  "home",
  "setup",
  ...Object.keys(PAGE_TITLES),
]);

function getInitialTab() {
  try {
    const saved = window.localStorage.getItem("kairos_active_tab");
    if (saved && VALID_TABS.has(saved)) {
      return saved;
    }
  } catch {
    // ignore storage errors
  }
  return "home";
}

function isMessagingConfigured(data) {
  const m = data?.messaging || {};
  return Boolean(m.onboarding_done || (m.telegram?.configured && m.telegram?.enabled));
}

export default function App() {
  const [activeTab, setActiveTab] = useState(() => getInitialTab());
  const [stateData, setStateData] = useState(null);
  const [bannerError, setBannerError] = useState("");
  const [oauthNotice, setOauthNotice] = useState("");
  const [oauthError, setOauthError] = useState("");
  const [setupInitialStep, setSetupInitialStep] = useState("mode");
  const [setupPendingMode, setSetupPendingMode] = useState("demo");
  const [chatThreadId, setChatThreadId] = useState(() => getOrCreateThreadId());
  const [chatMessages, setChatMessages] = useState([]);
  const [liveThinkingTrace, setLiveThinkingTrace] = useState(null);

  const refresh = useCallback(async () => {
    try {
      const data = await api.getState();
      setStateData(data);
      setBannerError("");

      // Reset demo chat memory whenever a new server run / reset occurs in demo mode
      const serverBootId = data?.watcher?.boot_id;
      const isDemo = data?.settings?.agent_mode !== "live";
      if (isDemo && serverBootId) {
        const storedBoot = window.localStorage.getItem("kairos_demo_boot_id");
        if (storedBoot !== serverBootId) {
          window.localStorage.setItem("kairos_demo_boot_id", serverBootId);
          const freshTid = `kairos-${Math.random().toString(36).slice(2, 10)}`;
          window.localStorage.setItem("kairos_chat_thread_id", freshTid);
          setChatThreadId(freshTid);
          setChatMessages([]);
        }
      }
    } catch (err) {
      setBannerError(err.message);
    }
  }, []);

  const loadChatHistory = useCallback(async (tid) => {
    try {
      const res = await api.getChatHistory(tid);
      if (Array.isArray(res.messages)) {
        setChatMessages(res.messages);
      }
    } catch {
      // ignore initial checkpointer load errors
    }
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const tabParam = params.get("tab");
    const setupParam = params.get("setup");
    const oauthParam = params.get("oauth");
    const oauthErrParam = params.get("oauth_error");
    const emailParam = params.get("email");
    const codeParam = params.get("code");
    const stateParam = params.get("state");

    if (codeParam) {
      setActiveTab("setup");
      api
        .exchangeGoogleOAuth({
          code: codeParam,
          state: stateParam,
        })
        .then(async (res) => {
          const email = res?.google_oauth?.email || "";
          setOauthError("");
          const latest = await api.getState().catch(() => null);
          if (isMessagingConfigured(latest)) {
            await api.switchMode("live").catch(() => null);
            setOauthNotice(`Google Workspace connected${email ? ` (${email})` : ""}.`);
            setActiveTab("overview");
          } else {
            setOauthNotice(
              `Google Workspace connected${email ? ` (${email})` : ""}. Next: connect Telegram to receive notifications & HITL approvals in your everyday chat app.`
            );
            setSetupPendingMode("live");
            setSetupInitialStep("messaging");
            setActiveTab("setup");
          }
          refresh();
        })
        .catch((err) => setOauthError(err.message));
      window.history.replaceState({}, "", "/");
    } else if (oauthParam === "connected") {
      api
        .getState()
        .then(async (latest) => {
          if (isMessagingConfigured(latest)) {
            await api.switchMode("live").catch(() => null);
            setOauthNotice(`Connected to Google Workspace${emailParam ? ` (${emailParam})` : ""}.`);
            setActiveTab("overview");
          } else {
            setOauthNotice(
              `Connected to Google Workspace${emailParam ? ` (${emailParam})` : ""}. Next: connect Telegram to receive notifications & HITL approvals in your everyday chat app.`
            );
            setSetupPendingMode("live");
            setSetupInitialStep("messaging");
            setActiveTab("setup");
          }
          refresh();
        })
        .catch(() => {
          setSetupPendingMode("live");
          setSetupInitialStep("messaging");
          setActiveTab("setup");
        });
      window.history.replaceState({}, "", "/");
    } else if (tabParam && VALID_TABS.has(tabParam)) {
      setActiveTab(tabParam);
      window.history.replaceState({}, "", "/");
    } else if (setupParam === "live" || oauthErrParam) {
      setActiveTab("setup");
      if (oauthErrParam) {
        setOauthError(`Google OAuth error: ${oauthErrParam}`);
      }
      window.history.replaceState({}, "", "/");
    }

    refresh();
    loadChatHistory(chatThreadId);
    const id = setInterval(refresh, 900);
    return () => clearInterval(id);
  }, [refresh, loadChatHistory, chatThreadId]);

  useEffect(() => {
    try {
      window.localStorage.setItem("kairos_active_tab", activeTab);
    } catch {
      // ignore storage errors
    }
  }, [activeTab]);

  useEffect(() => {
    const isLive = stateData?.settings?.agent_mode === "live";
    if (isLive && activeTab === "compose") {
      setActiveTab("overview");
    }
  }, [stateData?.settings?.agent_mode, activeTab]);

  async function handleSwitchMode(mode) {
    if (mode === "live" && !stateData?.google_oauth?.connected) {
      setActiveTab("setup");
      return;
    }
    await api.switchMode(mode);
    await refresh();
  }

  async function handleKillSwitch(active) {
    await api.setKillSwitch(active);
    await refresh();
  }

  async function handleToggleWatcher(enabled) {
    await api.toggleWatcher(enabled);
    await refresh();
  }

  async function handleInjectEmail(payload) {
    await api.injectEmail(payload);
    await refresh();
  }

  async function handleResetSandbox(autoProcess = true) {
    await api.resetSandbox(autoProcess);
    await refresh();
  }

  async function handleDecideHitl(actionId, status, actionType) {
    try {
      await api.decideHitl(actionId, status, actionType);
      await refresh();
    } catch (err) {
      setBannerError(err.message);
    }
  }

  async function handleEditHitl(actionId, payload) {
    await api.editHitl(actionId, payload);
    await refresh();
  }

  async function handleSendChatMessage(text) {
    setChatMessages((prev) => [...prev, { role: "user", content: text }]);
    setLiveThinkingTrace(null);
    try {
      const res = await api.streamChat(text, chatThreadId, (rt) => {
        setLiveThinkingTrace(rt);
      });
      if (res && Array.isArray(res.saved_history) && res.saved_history.length > 0) {
        setChatMessages((prev) => {
          const prevMetas = prev.filter((m) => m.role === "assistant" && m.meta).map((m) => m.meta);
          const assistantIdxList = res.saved_history
            .map((m, i) => (m.role === "assistant" ? i : -1))
            .filter((i) => i >= 0);
          const lastAsstIdx = assistantIdxList[assistantIdxList.length - 1];
          return res.saved_history.map((m, idx) => {
            if (idx === lastAsstIdx) return { ...m, meta: res };
            if (m.role === "assistant") {
              const pos = assistantIdxList.indexOf(idx);
              const offset = Math.max(0, prevMetas.length - (assistantIdxList.length - 1));
              const keptMeta = prevMetas[pos + offset];
              if (keptMeta) return { ...m, meta: keptMeta };
            }
            return m;
          });
        });
      } else if (res) {
        const safeReply =
          res.reply && String(res.reply).trim()
            ? res.reply
            : "⚠️ Something went wrong while generating a response. Please try again shortly.";
        setChatMessages((prev) => [
          ...prev,
          { role: "assistant", content: safeReply, meta: res },
        ]);
      } else {
        setChatMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            content:
              "⚠️ Something went wrong while contacting the AI assistant. Please try again shortly.",
          },
        ]);
      }
      await refresh();
    } catch {
      setChatMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content:
            "⚠️ Something went wrong while contacting the AI assistant. Please check your connection or try again shortly.",
        },
      ]);
    } finally {
      setLiveThinkingTrace(null);
    }
  }

  function handleNewChatThread() {
    const nextTid = `kairos-${Math.random().toString(36).slice(2, 10)}`;
    window.localStorage.setItem("kairos_chat_thread_id", nextTid);
    setChatThreadId(nextTid);
    setChatMessages([]);
  }

  // Pure Landing Page without Sidebar or Dashboard KPIs
  if (activeTab === "home") {
    return (
      <HomeLandingView
        onEnterDashboard={(targetTab = "setup") => {
          if (targetTab === "setup") {
            setSetupInitialStep("mode");
          }
          setActiveTab(targetTab);
        }}
      />
    );
  }

  // Dedicated Pre-Dashboard Mode, OAuth & HITL Messaging Setup screen
  if (activeTab === "setup") {
    return (
      <SetupModeView
        stateData={stateData}
        initialStep={setupInitialStep}
        initialMode={setupPendingMode}
        oauthNotice={oauthNotice}
        oauthError={oauthError}
        onBackToLanding={() => setActiveTab("home")}
        onRefreshState={refresh}
        onPrepareMode={async (mode) => {
          await api.switchMode(mode);
          setSetupPendingMode(mode);
          await refresh();
        }}
        onFinishSetup={async (mode, noticeMsg = "") => {
          await api.switchMode(mode);
          await refresh();
          if (noticeMsg) setOauthNotice(noticeMsg);
          setActiveTab("overview");
        }}
      />
    );
  }

  // Dashboard Shell (Viewport-locked sidebar + scrollable main canvas so containers stay clean)
  return (
    <div className="min-h-screen lg:h-screen lg:overflow-hidden bg-[#F4F5F7] text-[#141519] flex flex-col lg:flex-row">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        onBackToLanding={() => setActiveTab("home")}
        stateData={stateData}
        onSwitchMode={handleSwitchMode}
        onToggleKillSwitch={handleKillSwitch}
        onToggleWatcher={handleToggleWatcher}
      />

      <main className="flex-1 min-h-0 overflow-y-auto px-6 py-7 lg:px-10 lg:py-8 max-w-[1400px] w-full mx-auto">
        <header className="flex items-center justify-between gap-4 mb-7">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-[28px] sm:text-[32px] font-bold tracking-tight text-[#141519] leading-tight">
              {PAGE_TITLES[activeTab] || "Kairos"}
            </h1>
            {stateData?.settings?.agent_mode === "live" && (
              <span className="px-3 py-1 rounded-full bg-[#EEF2FF] text-[#3730A3] text-xs font-bold">
                LIVE · {stateData?.google_oauth?.email || "Google OAuth"}
              </span>
            )}
          </div>

          <button
            onClick={async () => {
              if (stateData?.settings?.agent_mode === "live" && stateData?.google_oauth?.connected) {
                try {
                  await api.refreshLiveWorkspace();
                } catch {
                  // fallback to state fetch
                }
              }
              await refresh();
            }}
            title="Refresh live state"
            className="w-9 h-9 rounded-full bg-white border border-[#E5E7EB] hover:border-[#141519] flex items-center justify-center text-[#141519] cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </header>

        {bannerError && (
          <div className="mb-5 p-3.5 rounded-2xl bg-[#FEF2F2] border border-[#FECACA] text-xs font-semibold text-[#991B1B]">
            {bannerError}
          </div>
        )}

        {oauthNotice && !bannerError && (
          <div className="mb-5 p-3.5 rounded-2xl bg-[#ECFDF5] border border-[#A7F3D0] text-xs font-semibold text-[#065F46] flex items-center justify-between gap-2">
            <span>{oauthNotice}</span>
            <button
              onClick={() => setOauthNotice("")}
              className="text-[11px] underline cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {stateData && (stateData.settings?.configured_providers || []).length === 0 && (
          <div className="mb-5 p-3.5 rounded-2xl bg-[#FEF2F2] border border-[#FECACA] text-xs font-semibold text-[#991B1B] flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <AlertTriangle className="w-4 h-4 shrink-0 text-[#DC2626]" />
              <span>
                No LLM API key configured. Add{" "}
                <code className="px-1 py-0.5 rounded bg-white/80 font-mono text-[11px]">GROQ_API_KEY</code>,{" "}
                <code className="px-1 py-0.5 rounded bg-white/80 font-mono text-[11px]">OPENAI_API_KEY</code>, or{" "}
                <code className="px-1 py-0.5 rounded bg-white/80 font-mono text-[11px]">ANTHROPIC_API_KEY</code> (with{" "}
                <code className="px-1 py-0.5 rounded bg-white/80 font-mono text-[11px]">GROQ_MODEL</code> /{" "}
                <code className="px-1 py-0.5 rounded bg-white/80 font-mono text-[11px]">OPENAI_MODEL</code> /{" "}
                <code className="px-1 py-0.5 rounded bg-white/80 font-mono text-[11px]">ANTHROPIC_MODEL</code>) in{" "}
                <code className="px-1 py-0.5 rounded bg-white/80 font-mono text-[11px]">.env</code>, or configure a key in Settings.
              </span>
            </div>
            {activeTab !== "settings" && (
              <button
                type="button"
                onClick={() => setActiveTab("settings")}
                className="px-3 py-1.5 rounded-full bg-[#991B1B] hover:bg-[#7F1D1D] text-white text-[11px] font-bold cursor-pointer"
              >
                Open Settings
              </button>
            )}
          </div>
        )}

        {stateData?.settings?.demo_only_enforced && (
          <div className="mb-4 px-3.5 py-2.5 rounded-2xl bg-[#FFFBEB] border border-[#FDE68A] text-[11px] font-semibold text-[#92400E] flex items-center justify-between gap-2">
            <span>
              Demo-Only Deployment: Powered by Groq API (subject to rate &amp; TPM limits). Self-host the repo with Google OAuth to enable Live Gmail &amp; Calendar.
            </span>
          </div>
        )}

        {activeTab === "overview" && (
          <OverviewDashboard
            stateData={stateData}
            onNavigate={setActiveTab}
            onDecideHitl={handleDecideHitl}
          />
        )}
        {activeTab === "compose" && (
          <ComposeAndSandboxView
            stateData={stateData}
            onInjectEmail={handleInjectEmail}
            onResetSandbox={handleResetSandbox}
            onRefresh={refresh}
          />
        )}
        {activeTab === "hitl" && (
          <HitlQueueView
            stateData={stateData}
            onDecideHitl={handleDecideHitl}
            onEditHitl={handleEditHitl}
          />
        )}
        {activeTab === "dispatched" && <DispatchedView stateData={stateData} />}
        {activeTab === "security" && (
          <SecurityView
            stateData={stateData}
            onClearUpcomingEvents={async (days = 4) => {
              const res = await api.clearUpcomingEvents(days);
              await refresh();
              return res;
            }}
          />
        )}
        {activeTab === "scheduled" && <ScheduledView stateData={stateData} onRefresh={refresh} />}
        {activeTab === "notifications" && (
          <NotificationsView
            stateData={stateData}
            onClearNotifications={async () => {
              await api.clearAgentNotifications();
              await refresh();
            }}
          />
        )}
        {activeTab === "chat" && (
          <AgentChatView
            stateData={stateData}
            threadId={chatThreadId}
            messages={chatMessages}
            liveTrace={liveThinkingTrace}
            onSendMessage={handleSendChatMessage}
            onNewChat={handleNewChatThread}
            onNavigate={setActiveTab}
          />
        )}
        {activeTab === "monitor" && (
          <LiveMonitorView
            stateData={stateData}
            onTriggerWatcher={async () => {
              await api.triggerWatcher();
              await refresh();
            }}
          />
        )}
        {activeTab === "telemetry" && (
          <TelemetryView
            stateData={stateData}
            onLaunchPhoenix={api.launchPhoenix}
            onExportTraces={api.exportTraces}
            onClearTraces={async () => {
              await api.clearTraces();
              await refresh();
            }}
          />
        )}
        {activeTab === "tests" && (
          <TestRunnerView
            stateData={stateData}
            onRunTests={(suite) => api.runTests(suite)}
          />
        )}
        {activeTab === "settings" && (
          <SettingsView
            stateData={stateData}
            onRefresh={refresh}
            onSaveSettings={async (payload) => {
              await api.updateSettings(payload);
              await refresh();
            }}
            onResetWorkingMemory={async () => {
              await api.resetWorkingMemory();
              handleNewChatThread();
              await refresh();
            }}
            onResetMockState={async () => {
              await api.resetSandbox(true);
              await refresh();
            }}
            onFullResetWorkspace={async () => {
              await api.fullResetWorkspace();
              try {
                window.localStorage.removeItem("kairos_active_tab");
              } catch {
                // ignore storage errors
              }
              handleNewChatThread();
              setOauthNotice("");
              setOauthError("");
              setBannerError("");
              setSetupPendingMode("demo");
              setSetupInitialStep("mode");
              await refresh();
              setActiveTab("home");
            }}
          />
        )}
      </main>
    </div>
  );
}

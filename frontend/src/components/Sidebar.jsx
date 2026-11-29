import React from "react";
import {
  Activity,
  ArrowLeft,
  Bell,
  CalendarDays,
  CheckCircle2,
  Inbox,
  LayoutGrid,
  MailPlus,
  MessageSquare,
  Power,
  Radio,
  Settings,
  ShieldAlert,
  TestTube2,
} from "lucide-react";
import KairosMascotLogo from "./KairosMascotLogo.jsx";

export default function Sidebar({
  activeTab,
  onSelectTab,
  onBackToLanding,
  stateData,
  onSwitchMode,
  onToggleKillSwitch,
  onToggleWatcher,
}) {
  const settings = stateData?.settings || {};
  const sandbox = stateData?.sandbox || {};
  const watcher = stateData?.watcher || {};

  const pendingHitl = (sandbox.hitl_queue || []).filter(
    (a) => a.status === "pending_approval"
  ).length;
  const notifCount = (watcher.agent_notifications || []).length;
  const unreadDemoMail = (sandbox.emails || []).filter((e) => e.is_unread).length;
  const scheduledEvents = (sandbox.events || []).filter(
    (e) => e.status !== "cancelled"
  ).length;
  const alertCount = (watcher.security_alerts || []).length;
  const isDemo = settings.agent_mode !== "live";
  const killActive = Boolean(settings.kill_switch_active);
  const autoOn = Boolean(settings.auto_monitor_enabled);

  const allNavItems = [
    { id: "overview", label: "Dashboard", icon: LayoutGrid },
    {
      id: "compose",
      label: "Mailbox",
      icon: MailPlus,
      badge: unreadDemoMail > 0 ? unreadDemoMail : null,
      badgeClass: "bg-[#E8F0FE] text-[#174EA6]",
      demoOnly: true,
    },
    { id: "chat", label: "Agent Chat", icon: MessageSquare },
    {
      id: "notifications",
      label: "Notifications",
      icon: Bell,
      badge: notifCount > 0 ? notifCount : null,
      badgeClass: "bg-[#DBEAFE] text-[#1D4ED8]",
    },
    {
      id: "hitl",
      label: "HITL Queue",
      icon: Inbox,
      badge: pendingHitl,
      badgeClass: "bg-[#FF9F76] text-[#141519]",
    },
    { id: "dispatched", label: "Dispatched", icon: CheckCircle2 },
    {
      id: "scheduled",
      label: "Calendar",
      icon: CalendarDays,
      badge: scheduledEvents,
      badgeClass: "bg-[#A7F3D0] text-[#064E3B]",
    },
    {
      id: "security",
      label: "Security",
      icon: ShieldAlert,
      badge: alertCount > 0 ? alertCount : null,
      badgeClass: "bg-[#FECACA] text-[#7F1D1D]",
    },
    { id: "monitor", label: "Live Monitor", icon: Activity },
    { id: "telemetry", label: "Telemetry", icon: Radio },
    { id: "tests", label: "Tests & Evals", icon: TestTube2 },
    { id: "settings", label: "Settings", icon: Settings },
  ];
  const navItems = allNavItems.filter((item) => isDemo || !item.demoOnly);

  return (
    <aside className="w-full lg:w-[252px] shrink-0 bg-[#F4F5F7] border-r border-[#E6E8EC] p-5 flex flex-col justify-between lg:h-screen lg:overflow-y-auto">
      <div>
        {/* Kairos brand emblem */}
        <div className="flex items-center justify-between px-2 mb-6">
          <div className="flex items-center gap-3">
            <KairosMascotLogo sizeClass="w-9 h-9" />
            <div>
              <div className="text-[15px] font-bold text-[#141519] leading-tight">
                Kairos
              </div>
              <div className="text-[11px] text-[#6B7280] font-medium">
                Inbox & Calendar
              </div>
            </div>
          </div>
          <button
            onClick={onBackToLanding}
            title="Back to Landing Page"
            className="w-7 h-7 rounded-full bg-white border border-[#E5E7EB] hover:border-[#141519] flex items-center justify-center text-[#6B7280] hover:text-[#141519] cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Clean flat navigation list */}
        <nav className="space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelectTab(item.id)}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-[13.5px] transition-all cursor-pointer ${
                  active
                    ? "bg-white text-[#141519] font-semibold shadow-[0_2px_8px_rgba(15,23,42,0.06)] border border-[#ECEEF2]"
                    : "text-[#6B7280] hover:text-[#141519] font-medium"
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon className="w-[17px] h-[17px]" />
                  <span>{item.label}</span>
                </span>
                {item.badge !== null && item.badge !== undefined && (
                  <span
                    className={`px-2 py-0.5 rounded-lg text-[11px] font-bold ${item.badgeClass}`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Bottom runtime controls */}
      <div className="mt-6 pt-4 border-t border-[#E6E8EC] space-y-3">
        <button
          onClick={() => onToggleWatcher(!autoOn)}
          className={`w-full flex items-center justify-between px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
            autoOn && !killActive
              ? "bg-[#ECFDF5] border-[#A7F3D0] text-[#065F46]"
              : "bg-white border-[#E5E7EB] text-[#6B7280]"
          }`}
        >
          <span className="flex items-center gap-2">
            <span
              className={`w-2 h-2 rounded-full ${
                autoOn && !killActive ? "bg-[#10B981] animate-pulse" : "bg-[#9CA3AF]"
              }`}
            />
            {autoOn && !killActive ? "Auto-Watch Active" : "Auto-Watch Paused"}
          </span>
          <span className="text-[11px] opacity-75">
            {watcher.state === "processing" ? "Running" : "3s"}
          </span>
        </button>

        <div className="bg-white border border-[#E5E7EB] rounded-full p-1 flex text-xs font-semibold">
          <button
            onClick={() => onSwitchMode("demo")}
            className={`flex-1 py-1.5 rounded-full transition-colors cursor-pointer ${
              isDemo ? "bg-[#141519] text-white" : "text-[#6B7280] hover:text-[#141519]"
            }`}
          >
            Demo
          </button>
          <button
            onClick={() => onSwitchMode("live")}
            className={`flex-1 py-1.5 rounded-full transition-colors cursor-pointer ${
              !isDemo ? "bg-[#141519] text-white" : "text-[#6B7280] hover:text-[#141519]"
            }`}
          >
            Live
          </button>
        </div>

        <button
          onClick={() => onSelectTab("setup")}
          className="w-full py-2 px-3 rounded-xl bg-white border border-[#E5E7EB] hover:border-[#141519] text-[11.5px] font-semibold text-[#374151] text-center cursor-pointer"
        >
          {stateData?.google_oauth?.connected
            ? `Google Connected (${stateData.google_oauth.email || "OAuth"})`
            : "Mode & Google OAuth Setup"}
        </button>

        <button
          onClick={() => onToggleKillSwitch(!killActive)}
          className={`w-full flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl text-xs font-bold transition-all cursor-pointer ${
            killActive
              ? "bg-[#DC2626] text-white shadow-sm"
              : "bg-[#FEE2E2] text-[#991B1B] hover:bg-[#FECACA]"
          }`}
        >
          {killActive ? (
            <>
              <Power className="w-3.5 h-3.5" /> Release Kill-Switch
            </>
          ) : (
            <>
              <ShieldAlert className="w-3.5 h-3.5" /> Emergency Kill-Switch
            </>
          )}
        </button>
      </div>
    </aside>
  );
}

import React, { useState } from "react";
import {
  Bell,
  Bot,
  CalendarDays,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  Flame,
  Play,
  ShieldAlert,
  Trash2,
} from "lucide-react";
import CalendarView from "./CalendarView.jsx";

export function NotificationsView({ stateData, onClearNotifications }) {
  const notifications = stateData?.watcher?.agent_notifications || [];
  const telegram = stateData?.messaging?.telegram || {};
  const tgConnected = Boolean(telegram.configured && telegram.enabled);
  const [clearing, setClearing] = useState(false);

  async function handleClear() {
    if (!onClearNotifications) return;
    setClearing(true);
    try {
      await onClearNotifications();
    } finally {
      setClearing(false);
    }
  }

  return (
    <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-[19px] font-bold flex items-center gap-2 text-[#141519]">
            <Bell className="w-5 h-5 text-[#2563EB]" /> Agent Notifications &amp; Briefings ({notifications.length})
          </h2>
          <p className="text-xs text-[#6B7280] mt-0.5">
            Proactive briefings, remembered document summaries, urgent schedule conflicts, and runtime alerts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold border ${
              tgConnected
                ? "bg-[#ECFDF5] border-[#A7F3D0] text-[#065F46]"
                : "bg-[#F3F4F6] border-[#E5E7EB] text-[#4B5563]"
            }`}
          >
            <Bot className="w-3.5 h-3.5" />
            {tgConnected ? "Forwarding to Telegram" : "Telegram not paired (Web-only)"}
          </span>

          {notifications.length > 0 && (
            <button
              type="button"
              disabled={clearing}
              onClick={handleClear}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[#F4F5F7] hover:bg-[#E5E7EB] text-xs font-semibold text-[#141519] cursor-pointer disabled:opacity-50"
            >
              <Trash2 className="w-3.5 h-3.5" /> {clearing ? "Clearing..." : "Clear All"}
            </button>
          )}
        </div>
      </div>

      {notifications.length === 0 ? (
        <div className="p-8 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2] text-center space-y-2">
          <Bell className="w-7 h-7 text-[#9CA3AF] mx-auto" />
          <div className="text-sm font-semibold text-[#374151]">No notifications yet</div>
          <p className="text-xs text-[#6B7280] max-w-md mx-auto">
            Ask Kairos in Agent Chat to summarize or remember an attached document, or let Auto-Monitor surface urgent alerts — notifications will appear here and push to Telegram when connected.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {notifications.map((n) => {
            const isUrgent = String(n.priority || "normal").toLowerCase() === "urgent";
            return (
              <article
                key={n.id}
                className={`p-4 rounded-2xl border space-y-2 ${
                  isUrgent
                    ? "bg-[#FFF5F5] border-[#FCA5A5]"
                    : "bg-[#F8F9FB] border-[#ECEEF2]"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    {isUrgent && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#DC2626] text-white text-[10px] font-extrabold uppercase">
                        <Flame className="w-3 h-3" /> Urgent
                      </span>
                    )}
                    <span className="px-2 py-0.5 rounded-full bg-white border border-[#E5E7EB] text-[10px] font-semibold text-[#4B5563] uppercase">
                      {String(n.category || "briefing").replace(/_/g, " ")}
                    </span>
                    {n.remembered_in_rag && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#E0F2FE] text-[#0369A1] text-[10px] font-semibold">
                        <Database className="w-3 h-3" /> Saved in RAG Memory
                      </span>
                    )}
                    {n.source_email_id && (
                      <span className="px-2 py-0.5 rounded-full bg-white border border-[#E5E7EB] text-[10px] font-mono text-[#6B7280]">
                        {n.source_email_id}
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] font-mono text-[#6B7280]">
                    {n.timestamp}
                  </span>
                </div>

                <h3 className="text-sm font-bold text-[#141519]">{n.title}</h3>
                <p className="text-xs text-[#374151] whitespace-pre-wrap leading-relaxed">
                  {n.summary}
                </p>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

export function DispatchedView({ stateData }) {
  const sent = stateData?.sandbox?.sent_emails || [];
  const events = (stateData?.sandbox?.events || []).filter((e) => e.status === "confirmed");
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 h-[500px] flex flex-col overflow-hidden">
        <h3 className="text-[17px] font-bold mb-4 shrink-0">Dispatched Emails ({sent.length})</h3>
        {sent.length === 0 ? (
          <p className="text-sm text-[#6B7280]">No emails dispatched yet.</p>
        ) : (
          <div className="space-y-3 flex-1 min-h-0 overflow-y-auto pr-1">
            {sent.map((s) => (
              <div key={s.id} className="p-4 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2]">
                <div className="text-sm font-bold">{s.subject}</div>
                <div className="text-xs text-[#6B7280] mb-2">To: {s.recipient} · {s.sent_at}</div>
                <p className="text-xs text-[#374151]">{s.body}</p>
              </div>
            ))}
          </div>
        )}
      </section>
      <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 h-[500px] flex flex-col overflow-hidden">
        <h3 className="text-[17px] font-bold mb-4 shrink-0">Confirmed Calendar Events ({events.length})</h3>
        <div className="space-y-3 flex-1 min-h-0 overflow-y-auto pr-1">
          {events.map((ev) => (
            <div key={ev.id} className="p-4 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2]">
              <div className="text-sm font-bold">{ev.title}</div>
              <div className="text-xs text-[#6B7280]">{ev.start_time} → {ev.end_time}</div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

export function SecurityView({ stateData, onClearUpcomingEvents }) {
  const alerts = stateData?.watcher?.security_alerts || [];
  const allowedDomains = stateData?.settings?.allowed_domains || [];
  const isLive = stateData?.settings?.agent_mode === "live";
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [clearResult, setClearResult] = useState("");
  const [clearError, setClearError] = useState("");

  async function handleClearUpcoming() {
    setClearing(true);
    setClearError("");
    setClearResult("");
    try {
      const res = await onClearUpcomingEvents(4);
      setClearResult(
        `Cleared ${res?.cleared_count ?? 0} event(s) in the next ${res?.days ?? 4} days (${
          isLive ? "Google Calendar" : "Demo Sandbox"
        }).`
      );
      setConfirmClear(false);
    } catch (err) {
      setClearError(err.message || "Failed to clear upcoming calendar events.");
    } finally {
      setClearing(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 flex flex-col max-h-[560px] overflow-hidden">
        <h2 className="text-[19px] font-bold mb-2 flex items-center gap-2 shrink-0">
          <ShieldAlert className="w-5 h-5 text-[#DC2626]" /> Security Guardrails & Prompt Guard 2 Alerts ({alerts.length})
        </h2>
        <p className="text-xs text-[#6B7280] mb-4 shrink-0">
          Allowed outbound domains:{" "}
          {allowedDomains.includes("*") || allowedDomains.length === 0
            ? "All domains allowed (*)"
            : allowedDomains.join(", ")}{" "}
          · Prompt Guard 2, XML Isolation, Canary DLP &amp; PII masking always active.
        </p>
        {alerts.length === 0 ? (
          <div className="p-5 rounded-2xl bg-[#ECFDF5] border border-[#A7F3D0] text-sm text-[#065F46]">
            Zero security violations detected in the current run.
          </div>
        ) : (
          <div className="space-y-3 flex-1 min-h-0 overflow-y-auto pr-1">
            {alerts.slice().reverse().map((al, i) => (
              <div key={i} className="p-4 rounded-2xl bg-[#FEF2F2] border border-[#FECACA]">
                <div className="flex items-center justify-between text-xs font-bold text-[#991B1B] mb-1">
                  <span>{al.source}</span>
                  <span>{(al.severity || "high").toUpperCase()}</span>
                </div>
                <p className="text-xs text-[#7F1D1D]">{al.message}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Temporary Calendar Reset Control */}
      <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-[16px] font-bold text-[#141519] flex items-center gap-2">
              <CalendarDays className="w-4 h-4 text-[#DC2626]" /> Temporary Calendar Utility (Next 4 Days)
            </h3>
            <p className="text-xs text-[#6B7280] mt-0.5">
              Immediately deletes or declines all scheduled events over the next 4 days in{" "}
              <strong>{isLive ? "Google Calendar" : "Demo Sandbox"}</strong> so you can re-test cleanly.
            </p>
          </div>

          {!confirmClear ? (
            <button
              type="button"
              onClick={() => setConfirmClear(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#FEE2E2] hover:bg-[#FECACA] text-[#991B1B] text-xs font-bold cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" /> Clear Next 4 Days Calendar Events
            </button>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-[#991B1B]">
                Confirm delete next 4 days?
              </span>
              <button
                type="button"
                disabled={clearing}
                onClick={handleClearUpcoming}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#DC2626] hover:bg-[#B91C1C] disabled:opacity-60 text-white text-xs font-bold cursor-pointer"
              >
                {clearing ? "Clearing..." : "Yes, Clear Now"}
              </button>
              <button
                type="button"
                disabled={clearing}
                onClick={() => setConfirmClear(false)}
                className="px-3.5 py-2 rounded-full bg-white border border-[#E5E7EB] text-xs font-semibold text-[#374151] cursor-pointer"
              >
                Cancel
              </button>
            </div>
          )}
        </div>

        {clearResult && (
          <div className="p-3 rounded-xl bg-[#ECFDF5] border border-[#A7F3D0] text-xs font-semibold text-[#065F46]">
            {clearResult}
          </div>
        )}
        {clearError && (
          <div className="p-3 rounded-xl bg-[#FEF2F2] border border-[#FECACA] text-xs font-semibold text-[#991B1B]">
            {clearError}
          </div>
        )}
      </section>
    </div>
  );
}

export function ScheduledView({ stateData, onRefresh }) {
  return <CalendarView stateData={stateData} onRefresh={onRefresh} />;
}

export function TelemetryView({ stateData, onLaunchPhoenix, onExportTraces, onClearTraces }) {
  const [notice, setNotice] = useState("");
  const spans = stateData?.otel_spans || [];
  const phoenixUrl = stateData?.phoenix_url || "http://localhost:6006";

  return (
    <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-[19px] font-bold">OpenTelemetry & Arize Phoenix Inspector</h2>
          <p className="text-xs text-[#6B7280]">
            In-memory OTel spans ({spans.length}) + Arize Phoenix UI + JSON artifact export.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={async () => {
              const r = await onLaunchPhoenix();
              setNotice(r.started ? `Phoenix running at ${r.url}` : "Phoenix unavailable; OTel active.");
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-white border border-[#E5E7EB] text-xs font-semibold cursor-pointer"
          >
            <Flame className="w-3.5 h-3.5 text-[#EA580C]" /> Launch Phoenix
          </button>
          <a
            href={phoenixUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-white border border-[#E5E7EB] text-xs font-semibold"
          >
            Open Phoenix <ExternalLink className="w-3.5 h-3.5" />
          </a>
          <button
            onClick={async () => {
              const r = await onExportTraces();
              setNotice(`Exported OTel JSON to ${r.path}`);
            }}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#141519] text-white text-xs font-semibold cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" /> Export Trace JSON
          </button>
          <button
            onClick={onClearTraces}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#FEE2E2] text-[#991B1B] text-xs font-semibold cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" /> Clear
          </button>
        </div>
      </div>

      {notice && (
        <div className="p-3 rounded-xl bg-[#ECFDF5] text-[#065F46] text-xs font-semibold">
          {notice}
        </div>
      )}

      <div className="overflow-auto max-h-[460px] border border-[#ECEEF2] rounded-2xl">
        <table className="w-full text-left text-xs">
          <thead className="bg-[#F8F9FB] text-[#6B7280]">
            <tr>
              <th className="p-3">Span Name</th>
              <th className="p-3">Duration</th>
              <th className="p-3">Trace ID</th>
              <th className="p-3">Attributes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#ECEEF2]">
            {spans.slice().reverse().map((s) => (
              <tr key={s.span_id}>
                <td className="p-3 font-semibold text-[#141519]">{s.name}</td>
                <td className="p-3 text-[#6B7280]">{s.duration_ms} ms</td>
                <td className="p-3 font-mono text-[#6B7280]">{s.trace_id?.slice(0, 12)}</td>
                <td className="p-3 font-mono text-[11px] text-[#4B5563]">
                  {JSON.stringify(s.attributes)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function TestRunnerView({ stateData, onRunTests }) {
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState(0);
  const [activeSuite, setActiveSuite] = useState("");
  const [output, setOutput] = useState("");
  const [reportReady, setReportReady] = useState(Boolean(stateData?.giskard_report_exists));

  async function run(suite) {
    setRunning(true);
    setActiveSuite(suite);
    setProgress(3);
    setOutput(`Starting ${suite} test run...\n`);
    try {
      const lines = [];
      const doneEv = await api.runTestsStream(suite, (ev) => {
        if (typeof ev.progress === "number") {
          setProgress(ev.progress);
        }
        if (ev.type === "start") {
          setOutput(`$ ${ev.command}\n\n`);
        } else if (ev.type === "line") {
          lines.push(ev.line);
          setOutput((prev) => `${prev}${ev.line}\n`);
        } else if (ev.type === "done") {
          setProgress(ev.returncode === 0 ? 100 : ev.progress || 100);
          setReportReady(Boolean(ev.giskard_report_exists));
          setOutput((prev) => `${prev}\n[Exited with code ${ev.returncode}]`);
        }
      });
      if (!doneEv && onRunTests && lines.length === 0) {
        const res = await onRunTests(suite);
        setOutput(`$ ${res.command} (exit ${res.returncode})\n\n${res.output}`);
        setProgress(100);
        setReportReady(Boolean(res.giskard_report_exists));
      }
    } catch (err) {
      setOutput((prev) => `${prev}\nError: ${err.message}`);
    } finally {
      setRunning(false);
    }
  }

  return (
    <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-[19px] font-bold">Evaluation & Red-Team Suite Runner</h2>
          <p className="text-xs text-[#6B7280]">Run Pytest unit/guardrail tests, Giskard security scan, and Promptfoo end-to-end evals.</p>
        </div>
        {reportReady && (
          <a
            href="/api/tests/giskard-report"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#ECFDF5] text-[#065F46] text-xs font-bold"
          >
            <CheckCircle2 className="w-3.5 h-3.5" /> View Giskard Security HTML Report
          </a>
        )}
      </div>

      <div className="flex flex-wrap gap-2">
        {[
          { id: "all", label: "Run All Pytest Suites" },
          { id: "services", label: "Service & Guardrails" },
          { id: "giskard", label: "Giskard Security Scan" },
          { id: "promptfoo", label: "Promptfoo Evals" },
        ].map((btn) => (
          <button
            key={btn.id}
            disabled={running}
            onClick={() => run(btn.id)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-[#141519] hover:bg-[#272932] disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
          >
            <Play className="w-3.5 h-3.5" /> {btn.label}
          </button>
        ))}
      </div>

      {(running || progress > 0) && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[11px] font-semibold text-[#4B5563]">
            <span>
              {running ? `Running ${activeSuite}...` : `Completed (${activeSuite})`}
            </span>
            <span>{progress}%</span>
          </div>
          <div className="w-full h-2.5 rounded-full bg-[#F1F3F5] overflow-hidden">
            <div
              className={`h-full transition-all duration-300 rounded-full ${
                running ? "bg-[#2563EB]" : "bg-[#10B981]"
              }`}
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {output && (
        <pre className="p-4 rounded-2xl bg-[#111827] text-[#E5E7EB] text-xs overflow-auto h-[380px]">
          {output}
        </pre>
      )}
    </section>
  );
}

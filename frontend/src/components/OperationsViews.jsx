import React, { useState } from "react";
import {
  CalendarDays,
  CheckCircle2,
  Download,
  ExternalLink,
  Flame,
  Play,
  ShieldAlert,
  Trash2,
} from "lucide-react";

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
          Allowed outbound domains: {allowedDomains.join(", ")} · Canary DLP & PII masking active.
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

export function ScheduledView({ stateData }) {
  const events = (stateData?.sandbox?.events || []).filter((e) => e.status !== "cancelled");
  const bufferMin = stateData?.settings?.buffer_padding_minutes ?? 15;
  return (
    <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6">
      <div className="flex items-center justify-between mb-5">
        <h2 className="text-[19px] font-bold flex items-center gap-2">
          <CalendarDays className="w-5 h-5" /> Scheduled Agenda ({events.length})
        </h2>
        <span className="px-3 py-1 rounded-full bg-[#A7F3D0] text-[#064E3B] text-xs font-bold">
          Buffer Padding: {bufferMin} min
        </span>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {events.map((ev) => (
          <div key={ev.id} className="p-5 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2]">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-mono text-[#6B7280]">{ev.id}</span>
              <span className="px-2.5 py-0.5 rounded-full bg-white border border-[#E5E7EB] text-[11px] font-bold">
                {ev.status.toUpperCase()}
              </span>
            </div>
            <div className="text-sm font-bold text-[#141519] mb-1">{ev.title}</div>
            <div className="text-xs text-[#6B7280] mb-2">
              {ev.start_time} → {ev.end_time}
            </div>
            <div className="text-xs text-[#4B5563]">{ev.description}</div>
          </div>
        ))}
      </div>
    </section>
  );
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
  const [output, setOutput] = useState("");
  const [reportReady, setReportReady] = useState(Boolean(stateData?.giskard_report_exists));

  async function run(suite) {
    setRunning(true);
    try {
      const res = await onRunTests(suite);
      setOutput(`$ ${res.command} (exit ${res.returncode})\n\n${res.output}`);
      setReportReady(Boolean(res.giskard_report_exists));
    } catch (err) {
      setOutput(err.message);
    } finally {
      setRunning(false);
    }
  }

  return (
    <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-[19px] font-bold">Evaluation & Red-Team Suite Runner</h2>
          <p className="text-xs text-[#6B7280]">Run Pytest, DeepEval deterministic trajectory checks, Giskard trap pack, and Promptfoo evals.</p>
        </div>
        {reportReady && (
          <a
            href="/api/tests/giskard-report"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#ECFDF5] text-[#065F46] text-xs font-bold"
          >
            <CheckCircle2 className="w-3.5 h-3.5" /> View Trap Pack HTML Report
          </a>
        )}
      </div>

      <div className="flex flex-wrap gap-2">
        {[
          { id: "all", label: "Run All Pytest Suites" },
          { id: "services_deepeval", label: "Service & DeepEval" },
          { id: "giskard", label: "Giskard Trap Pack" },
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

      {output && (
        <pre className="p-4 rounded-2xl bg-[#111827] text-[#E5E7EB] text-xs overflow-auto h-[380px]">
          {output}
        </pre>
      )}
    </section>
  );
}

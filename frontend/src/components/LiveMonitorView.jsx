import React, { useMemo, useState } from "react";
import {
  Activity,
  ArrowDown,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Cpu,
  Database,
  FileText,
  GitBranch,
  Play,
  Search,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  Wrench,
} from "lucide-react";
import FormattedMessage from "./FormattedMessage.jsx";

const NODE_STYLE = {
  graph: { label: "graph", badge: "bg-[#F3F4F6] text-[#1F2937]", Icon: Play },
  media: { label: "media", badge: "bg-[#ECFEFF] text-[#0E7490]", Icon: FileText },
  guard: { label: "guard", badge: "bg-[#FEF3C7] text-[#92400E]", Icon: ShieldCheck },
  rag: { label: "rag", badge: "bg-[#F3E8FF] text-[#6B21A8]", Icon: Search },
  llm: { label: "model", badge: "bg-[#EEF2FF] text-[#3730A3]", Icon: Bot },
  tool: { label: "tool", badge: "bg-[#ECFDF5] text-[#065F46]", Icon: Wrench },
  router: { label: "router", badge: "bg-[#E0F2FE] text-[#075985]", Icon: GitBranch },
};

export default function LiveMonitorView({ stateData, onTriggerWatcher }) {
  const watcher = stateData?.watcher || {};
  const runTraces = watcher.run_traces || [];
  const activityLog = watcher.activity_log || [];
  const processedRecords = watcher.idempotency_ledger || [];

  const [selectedRunId, setSelectedRunId] = useState(null);
  const [selectedStepIdx, setSelectedStepIdx] = useState(0);
  const [inspectorMode, setInspectorMode] = useState("formatted"); // formatted | json
  const [subView, setSubView] = useState("traces"); // traces | logs | processed
  const [logFilter, setLogFilter] = useState("all");
  const [treeExpanded, setTreeExpanded] = useState(true);

  const activeRun = useMemo(() => {
    if (!runTraces.length) return null;
    return runTraces.find((r) => r.run_id === selectedRunId) || runTraces[0];
  }, [runTraces, selectedRunId]);

  const activeSteps = activeRun?.steps || [];
  const activeStep = activeSteps[selectedStepIdx] || activeSteps[0] || null;

  const modelStepsCount = activeSteps.filter((s) => s.span_type === "llm").length;
  const toolStepsCount = activeSteps.filter((s) => s.span_type === "tool").length;
  const guardStepsCount = activeSteps.filter((s) => s.span_type === "guard").length;
  const ragStepsCount = activeSteps.filter((s) => s.span_type === "rag").length;
  const ragHitsTotal = activeSteps
    .filter((s) => s.span_type === "rag")
    .reduce((acc, s) => acc + (s.output?.hits_count || 0), 0);
  const mediaStepsCount = activeSteps.filter((s) => s.span_type === "media").length;
  const mediaFilesTotal = activeSteps
    .filter((s) => s.span_type === "media")
    .reduce((acc, s) => acc + (s.output?.count || 0), 0);
  const mediaSafety =
    activeSteps.find((s) => s.span_type === "media")?.output?.safety_status || "clean";

  const filteredLogs = useMemo(() => {
    if (logFilter === "all") return activityLog;
    return activityLog.filter((l) => l.kind === logFilter);
  }, [activityLog, logFilter]);

  function selectByType(spanType) {
    const idx = activeSteps.findIndex((s) => s.span_type === spanType);
    if (idx >= 0) setSelectedStepIdx(idx);
  }

  return (
    <div className="space-y-5">
      {/* Watcher Status & Subview Switcher */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] px-6 py-4 flex flex-wrap items-center justify-between gap-4 shadow-[0_2px_10px_rgba(15,23,42,0.03)]">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-2">
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                watcher.state === "processing"
                  ? "bg-[#6366F1] animate-ping"
                  : watcher.state === "paused_kill_switch" || watcher.state === "error"
                  ? "bg-[#EF4444]"
                  : watcher.state === "rate_limited" || watcher.state === "cooldown"
                  ? "bg-[#F59E0B]"
                  : "bg-[#10B981]"
              }`}
            />
            <span className="text-sm font-bold text-[#141519]">
              Watcher: {(watcher.state || "idle").toUpperCase()}
            </span>
          </div>
          <span className="text-xs text-[#6B7280] flex items-center gap-1">
            <Cpu className="w-3.5 h-3.5" /> Cycles: {watcher.cycles_completed ?? 0}
          </span>
          <span className="text-xs text-[#6B7280] flex items-center gap-1">
            <Activity className="w-3.5 h-3.5" /> Runs: {runTraces.length}
          </span>
          <span className="text-xs text-[#6B7280] flex items-center gap-1">
            <Database className="w-3.5 h-3.5" /> {watcher.persistence_backend || "memory"}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex bg-[#F4F5F7] p-1 rounded-full text-xs font-semibold">
            {[
              { id: "traces", label: "Execution Traces" },
              { id: "logs", label: "Activity Logs" },
              { id: "processed", label: `Processed Emails (${processedRecords.length})` },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setSubView(t.id)}
                className={`px-3.5 py-1.5 rounded-full cursor-pointer transition-all ${
                  subView === t.id
                    ? "bg-white text-[#141519] shadow-xs"
                    : "text-[#6B7280] hover:text-[#141519]"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
          <button
            onClick={onTriggerWatcher}
            className="px-4 py-2 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-xs font-semibold cursor-pointer"
          >
            Run Scan Now
          </button>
        </div>
      </section>

      {subView === "traces" && (
        <div className="space-y-5">
          {/* Run Selector Pills */}
          <div className="flex items-center gap-2 overflow-x-auto pb-1">
            {runTraces.length === 0 ? (
              <div className="text-xs text-[#6B7280] px-2">
                Waiting for first agent execution trace...
              </div>
            ) : (
              runTraces.map((run) => {
                const active = activeRun?.run_id === run.run_id;
                const dot =
                  run.status === "running"
                    ? "bg-[#6366F1] animate-ping"
                    : run.status === "blocked" || run.status === "error"
                    ? "bg-[#EF4444]"
                    : run.status === "halted"
                    ? "bg-[#F59E0B]"
                    : "bg-[#10B981]";
                return (
                  <button
                    key={run.run_id}
                    onClick={() => {
                      setSelectedRunId(run.run_id);
                      setSelectedStepIdx(0);
                    }}
                    className={`shrink-0 inline-flex items-center gap-2 px-3.5 py-2 rounded-full border text-xs font-semibold transition-all cursor-pointer ${
                      active
                        ? "bg-[#141519] text-white border-[#141519]"
                        : "bg-white text-[#374151] border-[#ECEEF2] hover:border-[#D1D5DB]"
                    }`}
                  >
                    <span className={`w-2 h-2 rounded-full ${dot}`} />
                    <span className="max-w-[220px] truncate">{run.title}</span>
                    <span className="opacity-70 font-mono text-[11px]">
                      {run.total_duration_ms}ms
                    </span>
                  </button>
                );
              })
            )}
          </div>

          {activeRun && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              {/* LEFT PANE: Top Trace Tree + Bottom Simple Graph Flow Diagram (per reference image) */}
              <div className="lg:col-span-4 space-y-5">
                {/* Execution Tree */}
                <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-4 shadow-[0_2px_10px_rgba(15,23,42,0.03)]">
                  <button
                    onClick={() => setTreeExpanded(!treeExpanded)}
                    className="w-full flex items-center justify-between text-left px-1 pb-3 border-b border-[#F1F3F6] cursor-pointer"
                  >
                    <div>
                      <div className="text-xs font-bold text-[#141519] truncate">
                        {activeRun.title}
                      </div>
                      <div className="text-[11px] font-mono text-[#6B7280] mt-0.5">
                        {activeRun.total_duration_ms} ms · {activeRun.token_usage?.total_tokens || 0} tokens
                      </div>
                    </div>
                    {treeExpanded ? (
                      <ChevronDown className="w-4 h-4 text-[#6B7280]" />
                    ) : (
                      <ChevronRight className="w-4 h-4 text-[#6B7280]" />
                    )}
                  </button>

                  {treeExpanded && (
                    <div className="mt-3 space-y-1 h-[270px] overflow-y-auto pr-1">
                      {activeSteps.map((st, idx) => {
                        const sType = st.span_type || (st.tool ? "tool" : "graph");
                        const meta = NODE_STYLE[sType] || NODE_STYLE.graph;
                        const Icon = meta.Icon;
                        const isSel = idx === selectedStepIdx;
                        const indent =
                          sType === "graph"
                            ? "pl-2"
                            : sType === "media" || sType === "guard" || sType === "rag" || sType === "llm"
                            ? "pl-5"
                            : "pl-8";
                        return (
                          <button
                            key={idx}
                            onClick={() => setSelectedStepIdx(idx)}
                            className={`w-full text-left ${indent} pr-2.5 py-2 rounded-xl border transition-all cursor-pointer flex items-center justify-between gap-2 ${
                              isSel
                                ? "bg-[#F4F5F9] border-[#141519]"
                                : "bg-transparent border-transparent hover:bg-[#F8F9FB]"
                            }`}
                          >
                            <span className="flex items-center gap-2 min-w-0">
                              <span
                                className={`w-5 h-5 rounded-md flex items-center justify-center shrink-0 ${meta.badge}`}
                              >
                                <Icon className="w-3 h-3" />
                              </span>
                              <span className="min-w-0">
                                <span className="block text-xs font-semibold text-[#141519] truncate">
                                  {st.tool || st.node}
                                </span>
                                <span className="block text-[10px] text-[#6B7280] truncate">
                                  {st.status}
                                  {st.tokens?.total_tokens ? ` · ${st.tokens.total_tokens} tok` : ""}
                                </span>
                              </span>
                            </span>
                            <span className="text-[11px] font-mono text-[#6B7280] shrink-0">
                              {st.latency_ms ?? 0}ms
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </section>

                {/* Simple LangGraph Flow Diagram below Tree (Kairos light aesthetic) */}
                <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-5 shadow-[0_2px_10px_rgba(15,23,42,0.03)]">
                  <div className="text-xs font-bold text-[#6B7280] uppercase tracking-wider mb-4 text-center">
                    Execution Flow
                  </div>
                  <div className="flex flex-col items-center space-y-2">
                    <button
                      onClick={() => selectByType("graph")}
                      className="px-4 py-1.5 rounded-xl bg-[#ECFDF5] border border-[#A7F3D0] text-[#065F46] text-xs font-mono font-bold cursor-pointer"
                    >
                      __start__
                    </button>
                    <ArrowDown className="w-3.5 h-3.5 text-[#9CA3AF]" />
                    <button
                      onClick={() => selectByType("media")}
                      className={`px-4 py-1.5 rounded-xl border text-xs font-semibold cursor-pointer ${
                        mediaStepsCount > 0
                          ? mediaSafety === "blocked_injection"
                            ? "bg-[#FEF2F2] border-[#FECACA] text-[#B91C1C]"
                            : mediaSafety === "altered_nsfw"
                            ? "bg-[#FFFBEB] border-[#FDE68A] text-[#B45309]"
                            : "bg-[#ECFEFF] border-[#A5F3FC] text-[#0E7490]"
                          : "bg-[#F8F9FB] border-[#ECEEF2] text-[#9CA3AF]"
                      }`}
                    >
                      media_reader (
                      {mediaStepsCount > 0
                        ? `${mediaFilesTotal} file${mediaFilesTotal === 1 ? "" : "s"} · ${mediaSafety}`
                        : "0 files · 0ms"}
                      )
                    </button>
                    <ArrowDown className="w-3.5 h-3.5 text-[#9CA3AF]" />
                    <button
                      onClick={() => selectByType("guard")}
                      className="px-4 py-1.5 rounded-xl bg-[#FEF3C7] border border-[#FDE68A] text-[#92400E] text-xs font-semibold cursor-pointer"
                    >
                      preflight ({guardStepsCount}/{guardStepsCount})
                    </button>
                    <ArrowDown className="w-3.5 h-3.5 text-[#9CA3AF]" />
                    <button
                      onClick={() => selectByType("rag")}
                      className="px-4 py-1.5 rounded-xl bg-[#F3E8FF] border border-[#D8B4FE] text-[#6B21A8] text-xs font-semibold cursor-pointer"
                    >
                      rag_retrieve ({ragStepsCount} · {ragHitsTotal} hit{ragHitsTotal === 1 ? "" : "s"})
                    </button>
                    <ArrowDown className="w-3.5 h-3.5 text-[#9CA3AF]" />
                    <button
                      onClick={() => selectByType("llm")}
                      className="px-4 py-1.5 rounded-xl bg-[#EEF2FF] border border-[#C7D2FE] text-[#3730A3] text-xs font-semibold cursor-pointer"
                    >
                      agent_model ({modelStepsCount}/{modelStepsCount})
                    </button>
                    <ArrowDown className="w-3.5 h-3.5 text-[#9CA3AF]" />
                    <button
                      onClick={() => selectByType("tool")}
                      className="px-4 py-1.5 rounded-xl bg-[#E0F2FE] border border-[#BAE6FD] text-[#075985] text-xs font-semibold cursor-pointer"
                    >
                      tools ({toolStepsCount}/{toolStepsCount})
                    </button>
                    <ArrowDown className="w-3.5 h-3.5 text-[#9CA3AF]" />
                    <div className="px-4 py-1.5 rounded-xl bg-[#FFF1EE] border border-[#FED7AA] text-[#C2410C] text-xs font-mono font-bold">
                      __end__
                    </div>
                  </div>
                </section>
              </div>

              {/* RIGHT PANE: Expandable Step Overview & Formatted / JSON Toggle */}
              <section className="lg:col-span-8 bg-white rounded-[24px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)] flex flex-col h-[610px] overflow-hidden">
                {activeStep ? (
                  <div className="flex flex-col h-full min-h-0 space-y-5">
                    {/* Header with Latency / Model / Token pills + Formatted/JSON toggle */}
                    <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[#F1F3F6]">
                      <div>
                        <h3 className="text-[18px] font-bold text-[#141519]">
                          {activeStep.tool || activeStep.node}
                        </h3>
                        <div className="text-xs text-[#6B7280] mt-0.5">
                          {activeStep.timestamp} · {activeStep.detail}
                        </div>
                        <div className="flex flex-wrap gap-2 mt-3">
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#F4F5F7] text-xs font-semibold">
                            <Clock className="w-3 h-3" /> {activeStep.latency_ms ?? 0} ms
                          </span>
                          <span className="px-2.5 py-1 rounded-full bg-[#F4F5F7] text-xs font-semibold">
                            {activeStep.model || activeRun.model_name}
                          </span>
                          {activeStep.fallback_used && (
                            <span className="px-2.5 py-1 rounded-full bg-[#FEF3C7] text-[#92400E] text-xs font-semibold">
                              Fallback from {activeStep.requested_model}
                            </span>
                          )}
                          {activeStep.tokens && typeof activeStep.tokens === "object" && (
                            <span className="px-2.5 py-1 rounded-full bg-[#EEF2FF] text-[#3730A3] text-xs font-semibold">
                              {activeStep.tokens.input_tokens} prompt → {activeStep.tokens.output_tokens} completion (Σ {activeStep.tokens.total_tokens})
                            </span>
                          )}
                        </div>
                      </div>

                      <div className="flex bg-[#F4F5F7] p-1 rounded-full text-xs font-semibold">
                        {["formatted", "json"].map((mode) => (
                          <button
                            key={mode}
                            onClick={() => setInspectorMode(mode)}
                            className={`px-3 py-1 rounded-full capitalize cursor-pointer ${
                              inspectorMode === mode
                                ? "bg-white text-[#141519] shadow-xs"
                                : "text-[#6B7280]"
                            }`}
                          >
                            {mode}
                          </button>
                        ))}
                      </div>
                    </div>

                    {inspectorMode === "json" ? (
                      <pre className="flex-1 min-h-0 p-4 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2] text-xs font-mono text-[#1F2937] overflow-auto">
                        {JSON.stringify(activeStep, null, 2)}
                      </pre>
                    ) : (
                      <div className="flex-1 min-h-0 overflow-y-auto pr-1 space-y-4">
                        {/* Expandable Input Overview */}
                        <details open className="rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2] p-4">
                          <summary className="text-xs font-bold text-[#141519] cursor-pointer">
                            Input / Context Passed to Step
                          </summary>
                          <div className="mt-3">
                            {activeStep.input ? (
                              <pre className="p-3 rounded-xl bg-white border border-[#ECEEF2] text-xs font-mono text-[#1F2937] overflow-x-auto max-h-56">
                                {JSON.stringify(activeStep.input, null, 2)}
                              </pre>
                            ) : (
                              <p className="text-xs text-[#6B7280]">No explicit input payload.</p>
                            )}
                          </div>
                        </details>

                        {/* Expandable Output / Tool Calls / Routing Overview */}
                        <details open className="rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2] p-4">
                          <summary className="text-xs font-bold text-[#141519] cursor-pointer">
                            Output, Tool Calls & Routing State
                          </summary>
                          <div className="mt-3 space-y-2.5">
                            {activeStep.output?.tool_calls?.length > 0 && (
                              <div className="space-y-1.5">
                                <div className="text-[11px] font-semibold text-[#6B7280]">
                                  Tools Requested
                                </div>
                                {activeStep.output.tool_calls.map((tc, i) => (
                                  <div
                                    key={i}
                                    className="p-2.5 rounded-xl bg-white border border-[#ECEEF2] text-xs"
                                  >
                                    <span className="font-mono font-bold text-[#065F46]">
                                      {tc.name}
                                    </span>
                                    <pre className="mt-1 text-[11px] font-mono text-[#4B5563] overflow-x-auto">
                                      {JSON.stringify(tc.args, null, 2)}
                                    </pre>
                                  </div>
                                ))}
                              </div>
                            )}

                            {activeStep.output?.content && (
                              <div className="p-3 rounded-xl bg-white border border-[#ECEEF2] text-xs text-[#141519]">
                                <FormattedMessage text={activeStep.output.content} />
                              </div>
                            )}

                            {activeStep.output &&
                              !activeStep.output.content &&
                              !(activeStep.output.tool_calls?.length > 0) && (
                                <pre className="p-3 rounded-xl bg-white border border-[#ECEEF2] text-xs font-mono text-[#1F2937] overflow-x-auto max-h-64">
                                  {JSON.stringify(activeStep.output, null, 2)}
                                </pre>
                              )}
                          </div>
                        </details>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-sm text-[#6B7280]">Select a step to inspect.</p>
                )}
              </section>
            </div>
          )}
        </div>
      )}

      {subView === "logs" && (
        <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)] space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-[17px] font-bold flex items-center gap-2">
              <Terminal className="w-4 h-4" /> System & Agent Activity Logs
            </h3>
            <div className="flex flex-wrap gap-1.5 text-xs font-semibold">
              {[
                { id: "all", label: "All" },
                { id: "hitl_staged", label: "HITL Staged" },
                { id: "security", label: "Security" },
                { id: "triaged", label: "Processed" },
                { id: "system", label: "System" },
              ].map((f) => (
                <button
                  key={f.id}
                  onClick={() => setLogFilter(f.id)}
                  className={`px-3 py-1 rounded-full cursor-pointer ${
                    logFilter === f.id
                      ? "bg-[#141519] text-white"
                      : "bg-[#F4F5F7] text-[#4B5563]"
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2.5 h-[470px] overflow-y-auto pr-1">
            {filteredLogs.length === 0 ? (
              <div className="p-6 text-center text-sm text-[#6B7280] bg-[#F8F9FB] rounded-2xl">
                No log entries matching filter.
              </div>
            ) : (
              filteredLogs.map((log) => {
                const accent =
                  log.kind === "security" || log.kind === "error"
                    ? "border-l-[#EF4444] bg-[#FEF2F2]/50"
                    : log.kind === "hitl_staged"
                    ? "border-l-[#F97316] bg-[#FFF7ED]/60"
                    : "border-l-[#10B981] bg-[#F8F9FB]";
                return (
                  <div
                    key={log.id}
                    className={`p-4 rounded-2xl border border-[#ECEEF2] border-l-4 ${accent}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                      <div className="flex items-center gap-2">
                        {log.kind === "security" ? (
                          <ShieldAlert className="w-4 h-4 text-[#DC2626]" />
                        ) : (
                          <CheckCircle2 className="w-4 h-4 text-[#059669]" />
                        )}
                        <span className="text-sm font-bold text-[#141519]">
                          {log.title}
                        </span>
                        <span className="px-2 py-0.5 rounded-md bg-white border border-[#E5E7EB] text-[10px] font-bold uppercase text-[#4B5563]">
                          {log.kind}
                        </span>
                      </div>
                      <span className="text-xs font-mono text-[#6B7280]">
                        {log.timestamp}
                      </span>
                    </div>
                    <div className="text-xs text-[#374151] mb-2">
                      <FormattedMessage text={log.detail} />
                    </div>
                    {log.meta && Object.keys(log.meta).length > 0 && (
                      <div className="flex flex-wrap gap-2 text-[11px] font-mono text-[#4B5563]">
                        {Object.entries(log.meta).map(([k, v]) => (
                          <span
                            key={k}
                            className="px-2 py-0.5 rounded-md bg-white border border-[#E5E7EB]"
                          >
                            {k}: {Array.isArray(v) ? v.join(" → ") : String(v)}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </section>
      )}

      {subView === "processed" && (
        <section className="bg-white rounded-[24px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)]">
          <h3 className="text-[17px] font-bold mb-4">
            Processed Emails ({watcher.persistence_backend})
          </h3>
          {processedRecords.length === 0 ? (
            <p className="text-sm text-[#6B7280]">No processed email IDs recorded yet.</p>
          ) : (
            <div className="overflow-auto max-h-[470px] border border-[#ECEEF2] rounded-2xl">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F8F9FB] text-[#6B7280]">
                  <tr>
                    <th className="p-3">Email ID</th>
                    <th className="p-3">Thread</th>
                    <th className="p-3">Outcome</th>
                    <th className="p-3">Summary</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#ECEEF2]">
                  {processedRecords.map((row) => (
                    <tr key={row.email_id}>
                      <td className="p-3 font-mono font-bold text-[#141519]">{row.email_id}</td>
                      <td className="p-3 font-mono text-[#6B7280]">{row.thread_id}</td>
                      <td className="p-3">
                        <span className="px-2.5 py-0.5 rounded-full bg-[#F4F5F7] font-bold">
                          {row.status}
                        </span>
                      </td>
                      <td className="p-3 text-[#4B5563]">
                        <FormattedMessage text={row.summary} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  );
}

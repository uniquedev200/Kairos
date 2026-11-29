import React, { useState } from "react";
import { Check, Edit3, Save, X } from "lucide-react";

export default function HitlQueueView({ stateData, onDecideHitl, onEditHitl }) {
  const [editingId, setEditingId] = useState(null);
  const [editJson, setEditJson] = useState("");
  const [editError, setEditError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const queue = stateData?.sandbox?.hitl_queue || [];
  const pending = queue.filter((a) => a.status === "pending_approval");
  const resolved = queue.filter((a) => a.status !== "pending_approval");

  async function decide(actionId, status, actionType) {
    setBusyId(actionId);
    try {
      await onDecideHitl(actionId, status, actionType);
    } finally {
      setBusyId(null);
    }
  }

  function startEdit(item) {
    setEditingId(item.action_id);
    setEditJson(JSON.stringify(item.payload, null, 2));
    setEditError("");
  }

  async function saveEdit(actionId) {
    try {
      const parsed = JSON.parse(editJson);
      await onEditHitl(actionId, parsed);
      setEditingId(null);
      setEditError("");
    } catch (err) {
      setEditError(err.message || "Invalid JSON payload");
    }
  }

  return (
    <div className="space-y-6">
      <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)]">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h2 className="text-[19px] font-bold text-[#141519]">
              Pending Human-in-the-Loop Approvals ({pending.length})
            </h2>
            <p className="text-xs text-[#6B7280] mt-0.5">
              Every calendar booking, email reply, and cancellation stops here until approved or rejected.
            </p>
          </div>
        </div>

        {pending.length === 0 ? (
          <div className="p-8 rounded-2xl bg-[#F8F9FB] border border-dashed border-[#D1D5DB] text-center text-sm text-[#6B7280]">
            No pending HITL actions. Inject or populate an email in Compose Inbox to watch the agent stage one automatically.
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 max-h-[430px] overflow-y-auto pr-1">
            {pending.map((item) => {
              const isUrgent = item.priority === "urgent";
              return (
              <div
                key={item.action_id}
                className={`p-5 rounded-2xl border flex flex-col justify-between ${
                  isUrgent
                    ? "bg-[#FEF2F2]/70 border-[#FCA5A5]"
                    : "bg-[#F8F9FB] border-[#ECEEF2]"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      {isUrgent && (
                        <span className="px-2.5 py-1 rounded-full bg-[#DC2626] text-white text-[11px] font-extrabold">
                          🚨 URGENT PRIORITY
                        </span>
                      )}
                      <span className="px-3 py-1 rounded-full bg-white border border-[#E5E7EB] text-xs font-bold text-[#141519]">
                        {item.action_type.replace("_", " ").toUpperCase()}
                      </span>
                    </div>
                    <span className="px-3 py-1 rounded-full bg-[#FFEDD5] text-[#C2410C] text-[11px] font-bold">
                      pending_approval
                    </span>
                  </div>
                  {isUrgent && item.urgency_reason && (
                    <div className="text-[11px] font-semibold text-[#991B1B] mb-2">
                      {item.urgency_reason}
                    </div>
                  )}

                  {editingId === item.action_id ? (
                    <div className="space-y-2 mb-4">
                      <textarea
                        rows={7}
                        value={editJson}
                        onChange={(e) => setEditJson(e.target.value)}
                        className="w-full font-mono text-xs p-3 rounded-xl bg-white border border-[#D1D5DB] outline-none"
                      />
                      {editError && (
                        <p className="text-xs text-[#DC2626]">{editError}</p>
                      )}
                      <div className="flex gap-2">
                        <button
                          onClick={() => saveEdit(item.action_id)}
                          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[#141519] text-white text-xs font-semibold cursor-pointer"
                        >
                          <Save className="w-3.5 h-3.5" /> Save Payload
                        </button>
                        <button
                          onClick={() => setEditingId(null)}
                          className="px-3.5 py-1.5 rounded-full bg-white border border-[#E5E7EB] text-xs font-semibold cursor-pointer"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <pre className="text-xs bg-white border border-[#ECEEF2] rounded-xl p-3.5 mb-4 overflow-x-auto text-[#1F2937]">
                      {JSON.stringify(item.payload, null, 2)}
                    </pre>
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    disabled={busyId === item.action_id}
                    onClick={() => decide(item.action_id, "approved", item.action_type)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#141519] hover:bg-[#272932] disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
                  >
                    <Check className="w-3.5 h-3.5" />{" "}
                    {busyId === item.action_id ? "Dispatching..." : "Approve & Dispatch"}
                  </button>
                  <button
                    disabled={busyId === item.action_id}
                    onClick={() => startEdit(item)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-white border border-[#E5E7EB] hover:bg-[#F3F4F6] text-xs font-semibold text-[#141519] cursor-pointer"
                  >
                    <Edit3 className="w-3.5 h-3.5" /> Edit Payload
                  </button>
                  <button
                    disabled={busyId === item.action_id}
                    onClick={() => decide(item.action_id, "rejected", item.action_type)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#FEE2E2] hover:bg-[#FECACA] disabled:opacity-50 text-[#991B1B] text-xs font-semibold cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" /> Reject
                  </button>
                </div>
              </div>
              );
            })}
          </div>
        )}
      </section>

      {resolved.length > 0 && (
        <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)]">
          <h3 className="text-[16px] font-bold text-[#141519] mb-4">
            Resolved Actions ({resolved.length})
          </h3>
          <div className="space-y-2.5 max-h-[260px] overflow-y-auto pr-1">
            {resolved.slice().reverse().map((item) => (
              <div
                key={item.action_id}
                className="flex flex-wrap items-center justify-between gap-2 p-3.5 rounded-2xl bg-[#F8F9FB] border border-[#ECEEF2]"
              >
                <div className="text-xs">
                  <strong className="text-[#141519]">
                    {item.action_type.replace("_", " ").toUpperCase()}
                  </strong>{" "}
                  · <code>{item.action_id}</code> ·{" "}
                  <span className="text-[#6B7280]">
                    {item.payload.title || item.payload.subject}
                  </span>
                </div>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                    item.status === "dispatched"
                      ? "bg-[#A7F3D0] text-[#065F46]"
                      : "bg-[#FEE2E2] text-[#991B1B]"
                  }`}
                >
                  {item.status.toUpperCase()}
                </span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

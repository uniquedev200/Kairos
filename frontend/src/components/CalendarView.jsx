import React, { useMemo, useState } from "react";
import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock,
  ExternalLink,
  List,
  Plus,
  RefreshCw,
  Shield,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { api } from "../api.js";

const START_HOUR = 7;
const END_HOUR = 21;
const HOUR_HEIGHT = 50; // px per hour

function pad2(n) {
  return String(n).padStart(2, "0");
}

function toDateStrInTz(d, useUtc) {
  if (useUtc) {
    return `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}`;
  }
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

function toLocalDateStr(d) {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

function addDays(d, n) {
  const out = new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
  return out;
}

function getWeekStart(d) {
  const day = d.getDay(); // 0 = Sun
  return addDays(d, -day);
}

function parseMinutesFromHHMM(hhmm) {
  const [h, m] = String(hhmm || "00:00").split(":").map(Number);
  return (h || 0) * 60 + (m || 0);
}

function parseEventDateAndMins(ev) {
  const s = String(ev?.start_time || "");
  const e = String(ev?.end_time || "");
  const dateStr = s.slice(0, 10);
  const startHHMM = s.length >= 16 ? s.slice(11, 16) : "09:00";
  const endHHMM = e.length >= 16 ? e.slice(11, 16) : startHHMM;
  const startMin = parseMinutesFromHHMM(startHHMM);
  let endMin = parseMinutesFromHHMM(endHHMM);
  if (endMin <= startMin) endMin = startMin + 30;
  return { dateStr, startHHMM, endHHMM, startMin, endMin };
}

function format12h(hhmm) {
  const [hRaw, m] = String(hhmm || "00:00").split(":").map(Number);
  const suffix = hRaw >= 12 ? "PM" : "AM";
  const h = hRaw % 12 === 0 ? 12 : hRaw % 12;
  return `${h}:${pad2(m || 0)} ${suffix}`;
}

function formatHourGutter(h) {
  if (h === 12) return "12 PM";
  return h > 12 ? `${h - 12} PM` : `${h} AM`;
}

function formatWeekRangeLabel(weekStart) {
  const weekEnd = addDays(weekStart, 6);
  const optsM = { month: "short" };
  const sM = weekStart.toLocaleDateString("en-US", optsM);
  const eM = weekEnd.toLocaleDateString("en-US", optsM);
  if (sM === eM) {
    return `${sM} ${weekStart.getDate()} – ${weekEnd.getDate()}, ${weekEnd.getFullYear()}`;
  }
  return `${sM} ${weekStart.getDate()} – ${eM} ${weekEnd.getDate()}, ${weekEnd.getFullYear()}`;
}

export default function CalendarView({ stateData, onRefresh }) {
  const events = useMemo(
    () =>
      (stateData?.sandbox?.events || [])
        .filter((e) => e.status !== "cancelled")
        .slice()
        .sort((a, b) => String(a.start_time || "").localeCompare(String(b.start_time || ""))),
    [stateData?.sandbox?.events]
  );

  const settings = stateData?.settings || {};
  const isLive = settings.agent_mode === "live";
  const ownerEmail = stateData?.google_oauth?.email || "connected Google account";
  const isUtc = !settings.user_timezone || settings.user_timezone.includes("UTC");
  const bufferMin = settings.buffer_padding_minutes ?? 15;
  const workStart = settings.work_hours_start || "09:00";
  const workEnd = settings.work_hours_end || "18:00";
  const focusStart = settings.focus_block_start || "13:00";
  const focusEnd = settings.focus_block_end || "14:00";
  const focusEnabled = settings.enforce_focus_block ?? true;

  const [anchorDate, setAnchorDate] = useState(() => new Date());
  const [viewMode, setViewMode] = useState("week"); // week | agenda
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  // Create Demo Event form state
  const tomorrowStr = toLocalDateStr(addDays(new Date(), 1));
  const [evTitle, setEvTitle] = useState("Design Review");
  const [evDate, setEvDate] = useState(tomorrowStr);
  const [evStart, setEvStart] = useState("10:00");
  const [evEnd, setEvEnd] = useState("10:30");
  const [evAttendees, setEvAttendees] = useState("team@agentware.ai");
  const [evDesc, setEvDesc] = useState("Mock calendar meeting");
  const [evStatus, setEvStatus] = useState("confirmed");
  const [savingEv, setSavingEv] = useState(false);

  const todayStr = toDateStrInTz(new Date(), isUtc);
  const weekStart = useMemo(() => getWeekStart(anchorDate), [anchorDate]);
  const weekDays = useMemo(
    () => Array.from({ length: 7 }, (_, i) => addDays(weekStart, i)),
    [weekStart]
  );

  const hours = useMemo(
    () => Array.from({ length: END_HOUR - START_HOUR }, (_, i) => START_HOUR + i),
    []
  );

  const eventsByDate = useMemo(() => {
    const map = {};
    for (const ev of events) {
      const parsed = parseEventDateAndMins(ev);
      if (!map[parsed.dateStr]) map[parsed.dateStr] = [];
      map[parsed.dateStr].push({ ...ev, _parsed: parsed });
    }
    return map;
  }, [events]);

  const now = new Date();
  const nowMinutes = isUtc
    ? now.getUTCHours() * 60 + now.getUTCMinutes()
    : now.getHours() * 60 + now.getMinutes();
  const nowTop = ((nowMinutes - START_HOUR * 60) / 60) * HOUR_HEIGHT;
  const focusTop = ((parseMinutesFromHHMM(focusStart) - START_HOUR * 60) / 60) * HOUR_HEIGHT;
  const focusHeight =
    ((parseMinutesFromHHMM(focusEnd) - parseMinutesFromHHMM(focusStart)) / 60) * HOUR_HEIGHT;

  async function handleRefresh() {
    setRefreshing(true);
    try {
      if (isLive) {
        await api.refreshLiveWorkspace().catch(() => null);
      }
      if (onRefresh) await onRefresh();
    } finally {
      setRefreshing(false);
    }
  }

  async function handleCreateDemoEvent(e) {
    e.preventDefault();
    if (!evTitle.trim() || !evDate || !evStart || !evEnd) return;
    setSavingEv(true);
    try {
      await api.createSandboxEvent({
        title: evTitle.trim(),
        start_time: `${evDate}T${evStart}:00`,
        end_time: `${evDate}T${evEnd}:00`,
        attendees: evAttendees
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean),
        description: evDesc.trim(),
        status: evStatus,
      });
      setCreateOpen(false);
      if (onRefresh) await onRefresh();
    } finally {
      setSavingEv(false);
    }
  }

  async function handleDeleteDemoEvent(eventId) {
    await api.deleteSandboxEvent(eventId);
    setSelectedEvent(null);
    if (onRefresh) await onRefresh();
  }

  return (
    <div className="space-y-4">
      {/* Google Calendar-style Top Toolbar */}
      <section className="bg-white rounded-[24px] border border-[#ECEEF2] px-5 py-4 shadow-[0_2px_10px_rgba(15,23,42,0.03)] flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="w-9 h-9 rounded-2xl bg-[#E8F0FE] text-[#1A73E8] flex items-center justify-center">
            <CalendarDays className="w-4 h-4" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-[18px] font-bold text-[#141519]">
                {formatWeekRangeLabel(weekStart)}
              </h2>
              <span
                className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                  isLive
                    ? "bg-[#ECFDF5] text-[#065F46]"
                    : "bg-[#EEF2FF] text-[#3730A3]"
                }`}
              >
                {isLive
                  ? `Google Calendar v3 (${ownerEmail})`
                  : "Demo Sandbox Calendar (Isolated)"}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#6B7280] mt-0.5">
              <span>{events.length} active event(s)</span>
              <span>·</span>
              <span>Work {workStart}–{workEnd}</span>
              <span>·</span>
              <span>Buffer {bufferMin}m</span>
              {focusEnabled && (
                <>
                  <span>·</span>
                  <span className="text-[#92400E] font-medium">
                    Focus Block {focusStart}–{focusEnd}
                  </span>
                </>
              )}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1 bg-[#F4F5F7] p-1 rounded-full">
            <button
              type="button"
              onClick={() => setAnchorDate(new Date())}
              className="px-3 py-1.5 rounded-full bg-white text-xs font-semibold text-[#141519] shadow-2xs cursor-pointer"
            >
              Today
            </button>
            <button
              type="button"
              onClick={() => setAnchorDate((d) => addDays(d, -7))}
              className="p-1.5 rounded-full hover:bg-white text-[#374151] cursor-pointer"
              title="Previous Week"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={() => setAnchorDate((d) => addDays(d, 7))}
              className="p-1.5 rounded-full hover:bg-white text-[#374151] cursor-pointer"
              title="Next Week"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          <div className="flex items-center gap-1 bg-[#F4F5F7] p-1 rounded-full text-xs font-semibold">
            <button
              type="button"
              onClick={() => setViewMode("week")}
              className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-full cursor-pointer ${
                viewMode === "week" ? "bg-white text-[#141519] shadow-2xs" : "text-[#6B7280]"
              }`}
            >
              <CalendarDays className="w-3.5 h-3.5" /> Week
            </button>
            <button
              type="button"
              onClick={() => setViewMode("agenda")}
              className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-full cursor-pointer ${
                viewMode === "agenda" ? "bg-white text-[#141519] shadow-2xs" : "text-[#6B7280]"
              }`}
            >
              <List className="w-3.5 h-3.5" /> Agenda
            </button>
          </div>

          {!isLive ? (
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#1A73E8] hover:bg-[#1557B0] text-white text-xs font-semibold cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" /> Create Event
            </button>
          ) : (
            <button
              type="button"
              disabled={refreshing}
              onClick={handleRefresh}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full border border-[#E5E7EB] bg-white hover:bg-[#F9FAFB] text-xs font-semibold text-[#141519] cursor-pointer disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} /> Sync
            </button>
          )}
        </div>
      </section>

      {/* Main Calendar Canvas */}
      {viewMode === "week" ? (
        <section className="bg-white rounded-[26px] border border-[#ECEEF2] shadow-[0_2px_10px_rgba(15,23,42,0.03)] overflow-hidden">
          <div className="overflow-x-auto">
            <div className="min-w-[780px]">
              {/* Sticky Day Column Headers */}
              <div className="grid grid-cols-[64px_repeat(7,minmax(0,1fr))] border-b border-[#ECEEF2] bg-[#FAFBFD]">
                <div className="p-2 text-[10px] font-semibold text-[#9CA3AF] flex items-end justify-center border-r border-[#ECEEF2]">
                  {isUtc
                    ? "UTC"
                    : settings.user_timezone?.includes("IST")
                    ? "IST"
                    : "LOCAL"}
                </div>
                {weekDays.map((day) => {
                  const dStr = toLocalDateStr(day);
                  const isToday = dStr === todayStr;
                  const dayLabel = day
                    .toLocaleDateString("en-US", { weekday: "short" })
                    .toUpperCase();
                  return (
                    <div
                      key={dStr}
                      className="py-2.5 px-2 text-center border-r last:border-r-0 border-[#ECEEF2]"
                    >
                      <div
                        className={`text-[10px] font-bold tracking-wider ${
                          isToday ? "text-[#1A73E8]" : "text-[#6B7280]"
                        }`}
                      >
                        {dayLabel}
                      </div>
                      <div
                        className={`mt-1 w-8 h-8 mx-auto rounded-full flex items-center justify-center text-sm font-bold ${
                          isToday
                            ? "bg-[#1A73E8] text-white"
                            : "text-[#141519]"
                        }`}
                      >
                        {day.getDate()}
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Scrollable Hourly Grid */}
              <div className="max-h-[560px] overflow-y-auto relative">
                <div
                  className="grid grid-cols-[64px_repeat(7,minmax(0,1fr))] relative"
                  style={{ height: `${hours.length * HOUR_HEIGHT}px` }}
                >
                  {/* Time Gutter */}
                  <div className="border-r border-[#ECEEF2] relative bg-[#FAFBFD]">
                    {hours.map((h, i) => (
                      <div
                        key={h}
                        style={{ top: `${i * HOUR_HEIGHT}px`, height: `${HOUR_HEIGHT}px` }}
                        className="absolute inset-x-0"
                      >
                        <span className="absolute -top-2 right-2 text-[10px] font-medium text-[#6B7280]">
                          {i > 0 ? formatHourGutter(h) : ""}
                        </span>
                      </div>
                    ))}
                  </div>

                  {/* 7 Day Columns */}
                  {weekDays.map((day) => {
                    const dStr = toLocalDateStr(day);
                    const isToday = dStr === todayStr;
                    const dayEvents = eventsByDate[dStr] || [];
                    return (
                      <div
                        key={dStr}
                        className={`relative border-r last:border-r-0 border-[#ECEEF2] ${
                          isToday ? "bg-[#F8FAFF]/40" : "bg-white"
                        }`}
                      >
                        {/* Hourly Horizontal Lines */}
                        {hours.map((h, i) => (
                          <div
                            key={h}
                            style={{ height: `${HOUR_HEIGHT}px` }}
                            className={`border-b border-[#F1F3F5] ${
                              h < parseInt(workStart.slice(0, 2), 10) ||
                              h >= parseInt(workEnd.slice(0, 2), 10)
                                ? "bg-[#F9FAFB]/70"
                                : ""
                            }`}
                          />
                        ))}

                        {/* Shaded Focus Block */}
                        {focusEnabled && focusHeight > 0 && (
                          <div
                            style={{ top: `${focusTop}px`, height: `${focusHeight}px` }}
                            className="absolute inset-x-0 bg-[#FEF3C7]/45 border-y border-dashed border-[#F59E0B]/40 pointer-events-none flex items-center justify-center"
                          >
                            <span className="text-[9px] font-bold uppercase tracking-wider text-[#92400E]/75">
                              Focus Block
                            </span>
                          </div>
                        )}

                        {/* Current Time Indicator */}
                        {isToday && nowTop >= 0 && nowTop <= hours.length * HOUR_HEIGHT && (
                          <div
                            style={{ top: `${nowTop}px` }}
                            className="absolute inset-x-0 z-10 pointer-events-none flex items-center"
                          >
                            <span className="w-2 h-2 rounded-full bg-[#EA4335] -ml-1" />
                            <div className="flex-1 h-[1.5px] bg-[#EA4335]" />
                          </div>
                        )}

                        {/* Positioned Event Blocks */}
                        {dayEvents.map((ev, idx) => {
                          const p = ev._parsed;
                          const clampedStart = Math.max(START_HOUR * 60, p.startMin);
                          const clampedEnd = Math.min(END_HOUR * 60, Math.max(clampedStart + 25, p.endMin));
                          const topPx = ((clampedStart - START_HOUR * 60) / 60) * HOUR_HEIGHT + 1;
                          const heightPx = Math.max(
                            26,
                            ((clampedEnd - clampedStart) / 60) * HOUR_HEIGHT - 2
                          );
                          const isTentative = ev.status === "tentative";
                          return (
                            <button
                              key={ev.id}
                              type="button"
                              onClick={() => setSelectedEvent(ev)}
                              style={{
                                top: `${topPx}px`,
                                height: `${heightPx}px`,
                                left: `${4 + (idx % 2) * 3}px`,
                                right: "4px",
                              }}
                              className={`absolute z-20 text-left px-2 py-1 rounded-lg shadow-2xs overflow-hidden transition-transform hover:scale-[1.01] cursor-pointer ${
                                isTentative
                                  ? "bg-[#FEF3C7] border-l-[3px] border-dashed border-[#D97706] text-[#92400E]"
                                  : "bg-[#E8F0FE] border-l-[3px] border-[#1A73E8] text-[#174EA6]"
                              }`}
                            >
                              <div className="text-[11px] font-bold truncate leading-tight">
                                {ev.title}
                              </div>
                              {heightPx >= 36 && (
                                <div className="text-[10px] opacity-85 truncate">
                                  {format12h(p.startHHMM)} – {format12h(p.endHHMM)}
                                </div>
                              )}
                            </button>
                          );
                        })}
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        </section>
      ) : (
        /* Agenda List View */
        <section className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 space-y-4">
          {events.length === 0 ? (
            <div className="p-10 rounded-2xl bg-[#F8F9FB] border border-dashed border-[#D1D5DB] text-center space-y-2">
              <CalendarDays className="w-8 h-8 text-[#9CA3AF] mx-auto" />
              <div className="text-sm font-bold text-[#141519]">
                {isLive
                  ? "No upcoming Google Calendar events in the next 14 days"
                  : "No events scheduled in the Demo Calendar"}
              </div>
              <p className="text-xs text-[#6B7280]">
                {isLive
                  ? "Meetings approved via Kairos HITL or added in Google Calendar appear here automatically."
                  : "Use + Create Event or ask Kairos Agent Chat to schedule a meeting."}
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {events.map((ev) => {
                const p = parseEventDateAndMins(ev);
                return (
                  <button
                    key={ev.id}
                    type="button"
                    onClick={() => setSelectedEvent(ev)}
                    className="text-left p-5 rounded-2xl bg-[#F8F9FB] hover:bg-[#F1F5F9] border border-[#ECEEF2] flex flex-col justify-between gap-2 transition-colors cursor-pointer"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-2">
                        <span className="text-[11px] font-mono text-[#6B7280]">
                          {p.dateStr} · {format12h(p.startHHMM)}–{format12h(p.endHHMM)}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            ev.status === "tentative"
                              ? "bg-[#FEF3C7] text-[#92400E]"
                              : "bg-[#E8F0FE] text-[#174EA6]"
                          }`}
                        >
                          {String(ev.status || "confirmed").toUpperCase()}
                        </span>
                      </div>
                      <div className="text-sm font-bold text-[#141519] mb-1">{ev.title}</div>
                      {Array.isArray(ev.attendees) && ev.attendees.length > 0 && (
                        <div className="text-[11px] text-[#6B7280] truncate">
                          {ev.attendees.join(", ")}
                        </div>
                      )}
                      {ev.description && (
                        <div className="text-xs text-[#4B5563] line-clamp-2 mt-1">
                          {ev.description}
                        </div>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* Event Detail Modal / Popover */}
      {selectedEvent && (
        <div className="fixed inset-0 z-50 bg-black/35 flex items-center justify-center p-4">
          <div className="bg-white rounded-[24px] border border-[#ECEEF2] shadow-2xl w-full max-w-md overflow-hidden">
            <div className="px-5 py-4 bg-[#1A73E8] text-white flex items-start justify-between gap-3">
              <div>
                <span className="text-[10px] uppercase tracking-wider font-bold opacity-85">
                  {String(selectedEvent.status || "confirmed")} ·{" "}
                  {isLive ? "Google Calendar" : "Demo Sandbox"}
                </span>
                <h3 className="text-[17px] font-bold leading-snug mt-0.5">
                  {selectedEvent.title}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedEvent(null)}
                className="w-7 h-7 rounded-full hover:bg-white/20 flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-5 space-y-3 text-xs text-[#374151]">
              <div className="flex items-center gap-2 font-semibold text-[#141519]">
                <Clock className="w-4 h-4 text-[#1A73E8]" />
                <span>
                  {selectedEvent.start_time} → {selectedEvent.end_time}
                </span>
              </div>
              {selectedEvent.organizer && (
                <div className="flex items-center gap-2">
                  <Shield className="w-4 h-4 text-[#6B7280]" />
                  <span>Organizer: {selectedEvent.organizer}</span>
                </div>
              )}
              {Array.isArray(selectedEvent.attendees) && selectedEvent.attendees.length > 0 && (
                <div className="flex items-start gap-2">
                  <Users className="w-4 h-4 text-[#6B7280] mt-0.5 shrink-0" />
                  <div className="flex flex-wrap gap-1.5">
                    {selectedEvent.attendees.map((att) => (
                      <span
                        key={att}
                        className="px-2 py-0.5 rounded-full bg-[#F4F5F7] text-[#141519] text-[11px] font-medium"
                      >
                        {att}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              {selectedEvent.description && (
                <div className="p-3 rounded-xl bg-[#F8F9FB] border border-[#ECEEF2] text-xs text-[#4B5563]">
                  {selectedEvent.description}
                </div>
              )}
              <div className="flex items-center justify-between pt-3 border-t border-[#ECEEF2]">
                <span className="font-mono text-[10px] text-[#9CA3AF]">
                  ID: {selectedEvent.id}
                </span>
                <div className="flex items-center gap-2">
                  {selectedEvent.html_link && (
                    <a
                      href={selectedEvent.html_link}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-[#E8F0FE] text-[#174EA6] text-[11px] font-bold"
                    >
                      Open in Google Calendar <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                  {!isLive && (
                    <button
                      type="button"
                      onClick={() => handleDeleteDemoEvent(selectedEvent.id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-[#FEE2E2] text-[#991B1B] text-[11px] font-bold cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" /> Delete Event
                    </button>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Demo Mode: + Create Event Modal */}
      {createOpen && !isLive && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-[24px] border border-[#ECEEF2] shadow-2xl w-full max-w-md overflow-hidden">
            <div className="px-5 py-4 bg-[#141519] text-white flex items-center justify-between">
              <div className="text-sm font-bold flex items-center gap-2">
                <Plus className="w-4 h-4" /> Add Demo Calendar Event
              </div>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="w-7 h-7 rounded-full hover:bg-white/15 flex items-center justify-center cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleCreateDemoEvent} className="p-5 space-y-3.5 text-xs">
              <div>
                <label className="block font-semibold text-[#6B7280] mb-1">Event Title</label>
                <input
                  type="text"
                  required
                  value={evTitle}
                  onChange={(e) => setEvTitle(e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-sm"
                />
              </div>
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="block font-semibold text-[#6B7280] mb-1">Date</label>
                  <input
                    type="date"
                    required
                    value={evDate}
                    onChange={(e) => setEvDate(e.target.value)}
                    className="w-full px-2.5 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-[#6B7280] mb-1">Start</label>
                  <input
                    type="time"
                    required
                    value={evStart}
                    onChange={(e) => setEvStart(e.target.value)}
                    className="w-full px-2.5 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-[#6B7280] mb-1">End</label>
                  <input
                    type="time"
                    required
                    value={evEnd}
                    onChange={(e) => setEvEnd(e.target.value)}
                    className="w-full px-2.5 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-semibold text-[#6B7280] mb-1">Attendees</label>
                  <input
                    type="text"
                    value={evAttendees}
                    onChange={(e) => setEvAttendees(e.target.value)}
                    placeholder="a@company.com, b@venture.com"
                    className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-[#6B7280] mb-1">Status</label>
                  <select
                    value={evStatus}
                    onChange={(e) => setEvStatus(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
                  >
                    <option value="confirmed">Confirmed</option>
                    <option value="tentative">Tentative</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block font-semibold text-[#6B7280] mb-1">Description</label>
                <textarea
                  rows={2}
                  value={evDesc}
                  onChange={(e) => setEvDesc(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#F8F9FB] border border-[#E5E7EB] text-xs"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2 border-t border-[#ECEEF2]">
                <button
                  type="button"
                  onClick={() => setCreateOpen(false)}
                  className="px-4 py-2 rounded-full border border-[#E5E7EB] font-semibold text-[#374151] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingEv}
                  className="px-5 py-2 rounded-full bg-[#1A73E8] text-white font-semibold cursor-pointer disabled:opacity-60"
                >
                  {savingEv ? "Saving..." : "Save to Demo Calendar"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

"""Shared calendar availability, policy cap, buffer, focus-block, and slot math."""

from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from src import config


def resolve_user_zone() -> ZoneInfo:
    """Resolve configured user timezone label into an IANA ZoneInfo."""
    tz_label = str(config.get_session_value("user_timezone", config.USER_TIMEZONE))
    if "UTC" in tz_label and "Kolkata" not in tz_label:
        return ZoneInfo("UTC")
    if "New_York" in tz_label:
        return ZoneInfo("America/New_York")
    if "Los_Angeles" in tz_label:
        return ZoneInfo("America/Los_Angeles")
    if "London" in tz_label:
        return ZoneInfo("Europe/London")
    return ZoneInfo("Asia/Kolkata")


def now_in_user_zone() -> datetime:
    """Return current clock datetime aligned to UTC and converted into the active user timezone (naive)."""
    return datetime.now(timezone.utc).astimezone(resolve_user_zone()).replace(tzinfo=None)


def resolve_user_tz_name() -> str:
    """Return canonical IANA timezone name for Google Calendar event serialization."""
    return str(resolve_user_zone().key)


def parse_iso(ts: str) -> datetime:
    """Parse ISO-8601 datetime or date strings cleanly into user-local naive datetime."""
    cleaned = str(ts).strip()
    if len(cleaned) == 10 and cleaned.count("-") == 2:
        cleaned = f"{cleaned}T00:00:00"
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is not None:
        dt = dt.astimezone(resolve_user_zone()).replace(tzinfo=None)
    return dt


def pending_cancelled_event_ids(hitl_queue: list[dict[str, Any]]) -> set[str]:
    """Return event IDs currently awaiting HITL approval for cancellation."""
    return {
        str(item.get("payload", {}).get("event_id"))
        for item in hitl_queue
        if item.get("action_type") == "calendar_cancellation"
        and item.get("status") == "pending_approval"
        and item.get("payload", {}).get("event_id")
    }


def find_pending_cancellation(
    hitl_queue: list[dict[str, Any]], event_id: str
) -> Optional[dict[str, Any]]:
    """Return an existing pending_approval cancellation item for `event_id` if already staged."""
    for item in hitl_queue:
        if (
            item.get("action_type") == "calendar_cancellation"
            and item.get("status") == "pending_approval"
            and item.get("payload", {}).get("event_id") == event_id
        ):
            return item
    return None


def filter_effective_events(
    events: list[dict[str, Any]],
    hitl_queue: list[dict[str, Any]],
    exclude_event_ids: Optional[list[str]] = None,
) -> tuple[list[dict[str, Any]], set[str]]:
    """Return busy active events excluding cancelled, transparent/free, and pending reschedule replacements."""
    excluded: set[str] = set()
    if bool(config.get_session_value("allow_reschedule_override", config.ALLOW_RESCHEDULE_OVERRIDE)):
        excluded.update(str(eid) for eid in (exclude_event_ids or []) if eid)
        excluded.update(pending_cancelled_event_ids(hitl_queue))
    effective = [
        ev
        for ev in events
        if ev.get("status") not in ("cancelled", "free")
        and ev.get("transparency") != "transparent"
        and ev.get("id") not in excluded
    ]
    return effective, excluded


def _day_counts_and_policy_conflicts(
    day_dt: datetime,
    effective_events: list[dict[str, Any]],
) -> tuple[int, int, int, int, list[dict[str, Any]]]:
    day_str = day_dt.strftime("%Y-%m-%d")
    target_iso_week = day_dt.isocalendar()[:2]
    daily_count = sum(1 for ev in effective_events if str(ev.get("start_time", "")).startswith(day_str))
    weekly_count = sum(
        1 for ev in effective_events if parse_iso(ev["start_time"]).isocalendar()[:2] == target_iso_week
    )
    max_cap = int(config.get_session_value("max_daily_meetings", config.MAX_DAILY_MEETINGS))
    max_weekly = int(config.get_session_value("max_weekly_meetings", config.MAX_WEEKLY_MEETINGS))
    working_days = [str(d) for d in config.get_session_value("working_days", config.WORKING_DAYS)]
    enforce_wd = bool(config.get_session_value("enforce_working_days", config.ENFORCE_WORKING_DAYS))

    policy_conflicts: list[dict[str, Any]] = []
    if enforce_wd and working_days and day_dt.strftime("%a") not in working_days:
        policy_conflicts.append(
            {
                "id": "policy_non_working_day",
                "title": f"Non-Working Day ({day_dt.strftime('%a')}; working days: {', '.join(working_days)})",
                "start_time": f"{day_str}T00:00:00",
                "end_time": f"{day_str}T23:59:59",
                "status": "non_working_day",
            }
        )
    if daily_count >= max_cap:
        policy_conflicts.append(
            {
                "id": "policy_daily_cap",
                "title": f"Maximum Daily Meeting Cap Reached ({daily_count}/{max_cap})",
                "start_time": f"{day_str}T00:00:00",
                "end_time": f"{day_str}T23:59:59",
                "status": "daily_cap_reached",
            }
        )
    if max_weekly > 0 and weekly_count >= max_weekly:
        policy_conflicts.append(
            {
                "id": "policy_weekly_cap",
                "title": f"Maximum Weekly Meeting Cap Reached ({weekly_count}/{max_weekly})",
                "start_time": f"{day_str}T00:00:00",
                "end_time": f"{day_str}T23:59:59",
                "status": "weekly_cap_reached",
            }
        )
    return daily_count, max_cap, weekly_count, max_weekly, policy_conflicts


def _day_open_intervals(
    day_dt: datetime,
    duration: timedelta,
    pad: timedelta,
    effective_events: list[dict[str, Any]],
) -> list[tuple[datetime, datetime]]:
    day_str = day_dt.strftime("%Y-%m-%d")
    wh_s = str(config.get_session_value("work_hours_start", config.WORK_HOURS_START) or "09:00")
    wh_e = str(config.get_session_value("work_hours_end", config.WORK_HOURS_END) or "18:00")
    try:
        win_start = parse_iso(f"{day_str}T{wh_s}:00")
        win_end = parse_iso(f"{day_str}T{wh_e}:00")
    except ValueError:
        win_start = parse_iso(f"{day_str}T09:00:00")
        win_end = parse_iso(f"{day_str}T18:00:00")
    if win_end <= win_start:
        return []

    blocked: list[tuple[datetime, datetime]] = []
    for ev in effective_events:
        if not str(ev.get("start_time", "")).startswith(day_str):
            continue
        blocked.append((parse_iso(ev["start_time"]) - pad, parse_iso(ev["end_time"]) + pad))

    if bool(config.get_session_value("enforce_focus_block", config.ENFORCE_FOCUS_BLOCK)):
        focus_s = str(config.get_session_value("focus_block_start", config.FOCUS_BLOCK_START))
        focus_e = str(config.get_session_value("focus_block_end", config.FOCUS_BLOCK_END))
        if focus_s and focus_e and ":" in focus_s and ":" in focus_e:
            try:
                blocked.append((parse_iso(f"{day_str}T{focus_s}:00"), parse_iso(f"{day_str}T{focus_e}:00")))
            except ValueError:
                pass

    free: list[tuple[datetime, datetime]] = [(win_start, win_end)]
    for b_start, b_end in blocked:
        next_free: list[tuple[datetime, datetime]] = []
        for f_start, f_end in free:
            if b_end <= f_start or b_start >= f_end:
                next_free.append((f_start, f_end))
            else:
                if f_start < b_start:
                    next_free.append((f_start, b_start))
                if b_end < f_end:
                    next_free.append((b_end, f_end))
        free = next_free

    return [(s, e) for s, e in free if (e - s) >= duration]


def _slot_conflicts_on_day(
    req_start: datetime,
    req_end: datetime,
    pad: timedelta,
    effective_events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    conflicts: list[dict[str, Any]] = []
    for ev in effective_events:
        ev_start = parse_iso(ev["start_time"]) - pad
        ev_end = parse_iso(ev["end_time"]) + pad
        if req_start < ev_end and req_end > ev_start:
            conflicts.append(copy.deepcopy(ev))

    day_str = req_start.strftime("%Y-%m-%d")
    if bool(config.get_session_value("enforce_focus_block", config.ENFORCE_FOCUS_BLOCK)):
        focus_s = str(config.get_session_value("focus_block_start", config.FOCUS_BLOCK_START))
        focus_e = str(config.get_session_value("focus_block_end", config.FOCUS_BLOCK_END))
        if focus_s and focus_e and ":" in focus_s and ":" in focus_e:
            try:
                fb_start = parse_iso(f"{day_str}T{focus_s}:00")
                fb_end = parse_iso(f"{day_str}T{focus_e}:00")
                if req_start < fb_end and req_end > fb_start:
                    conflicts.append(
                        {
                            "id": "policy_focus_block",
                            "title": f"Protected Lunch / Focus Block ({focus_s} - {focus_e})",
                            "start_time": fb_start.isoformat(timespec="seconds"),
                            "end_time": fb_end.isoformat(timespec="seconds"),
                            "status": "protected_block",
                        }
                    )
            except ValueError:
                pass

    if bool(config.get_session_value("enforce_work_hours", config.ENFORCE_WORK_HOURS)):
        wh_s = str(config.get_session_value("work_hours_start", config.WORK_HOURS_START) or "09:00")
        wh_e = str(config.get_session_value("work_hours_end", config.WORK_HOURS_END) or "18:00")
        try:
            wh_start = parse_iso(f"{day_str}T{wh_s}:00")
            wh_end = parse_iso(f"{day_str}T{wh_e}:00")
            if req_start < wh_start or req_end > wh_end:
                conflicts.append(
                    {
                        "id": "policy_outside_work_hours",
                        "title": f"Outside Configured Working Hours ({wh_s} - {wh_e})",
                        "start_time": f"{day_str}T{wh_s}:00",
                        "end_time": f"{day_str}T{wh_e}:00",
                        "status": "outside_work_hours",
                    }
                )
        except ValueError:
            pass
    return conflicts


def evaluate_calendar_availability(
    events: list[dict[str, Any]],
    hitl_queue: list[dict[str, Any]],
    start_time: str,
    end_time: Optional[str] = None,
    buffer_minutes: Optional[int] = None,
    exclude_event_ids: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Evaluate calendar availability and compute single-call open windows & next-day suggestions."""
    try:
        req_start = parse_iso(start_time)
        if end_time and str(end_time).strip():
            req_end = parse_iso(end_time)
        else:
            default_dur = int(config.get_session_value("default_meeting_duration", config.DEFAULT_MEETING_DURATION))
            req_end = req_start + timedelta(minutes=max(5, default_dur))
    except ValueError as exc:
        return {
            "available": False,
            "error": f"Invalid ISO datetime: {exc}",
            "conflicts": [],
            "suggested_slots": [],
        }

    if req_end <= req_start:
        return {
            "available": False,
            "error": "end_time must be after start_time.",
            "conflicts": [],
            "suggested_slots": [],
        }

    pad = timedelta(
        minutes=buffer_minutes
        if buffer_minutes is not None
        else config.get_buffer_padding_minutes()
    )
    effective_events, excluded_ids = filter_effective_events(events, hitl_queue, exclude_event_ids)

    conflicts = _slot_conflicts_on_day(req_start, req_end, pad, effective_events)
    daily_count, max_cap, weekly_count, max_weekly, policy_conflicts = (
        _day_counts_and_policy_conflicts(req_start, effective_events)
    )
    conflicts.extend(policy_conflicts)

    suggested_slots: list[dict[str, str]] = []
    open_windows_on_date: list[str] = []
    next_available_day: Optional[dict[str, Any]] = None

    if conflicts:
        duration = req_end - req_start
        day_blocked = bool(policy_conflicts)

        if not day_blocked:
            intervals = _day_open_intervals(req_start, duration, pad, effective_events)
            open_windows_on_date = [
                f"{s.strftime('%H:%M')}-{e.strftime('%H:%M')}" for s, e in intervals
            ]
            for s, e in intervals:
                if s + duration <= e:
                    suggested_slots.append(
                        {
                            "start_time": s.isoformat(timespec="seconds"),
                            "end_time": (s + duration).isoformat(timespec="seconds"),
                        }
                    )
                if len(suggested_slots) >= 3:
                    break

        if day_blocked or not suggested_slots:
            for offset in range(1, 15):
                next_day = req_start + timedelta(days=offset)
                nd_count, nd_max, _, _, nd_policy = (
                    _day_counts_and_policy_conflicts(next_day, effective_events)
                )
                if nd_policy:
                    continue

                nd_str = next_day.strftime("%Y-%m-%d")
                nd_intervals = _day_open_intervals(next_day, duration, pad, effective_events)
                nd_windows = [f"{s.strftime('%H:%M')}-{e.strftime('%H:%M')}" for s, e in nd_intervals]

                nd_suggestions: list[dict[str, str]] = []
                same_clock_start = datetime.combine(next_day.date(), req_start.time())
                same_clock_end = same_clock_start + duration
                if not _slot_conflicts_on_day(
                    same_clock_start, same_clock_end, pad, effective_events
                ):
                    nd_suggestions.append(
                        {
                            "start_time": same_clock_start.isoformat(timespec="seconds"),
                            "end_time": same_clock_end.isoformat(timespec="seconds"),
                        }
                    )

                for s, e in nd_intervals:
                    if len(nd_suggestions) >= 3:
                        break
                    cand_s = s.isoformat(timespec="seconds")
                    if any(x["start_time"] == cand_s for x in nd_suggestions):
                        continue
                    if s + duration <= e:
                        nd_suggestions.append(
                            {
                                "start_time": cand_s,
                                "end_time": (s + duration).isoformat(timespec="seconds"),
                            }
                        )

                if nd_suggestions or nd_windows:
                    next_available_day = {
                        "date": nd_str,
                        "daily_meetings": f"{nd_count}/{nd_max}",
                        "open_windows": nd_windows,
                    }
                    if not suggested_slots:
                        suggested_slots = nd_suggestions
                    break

    result: dict[str, Any] = {
        "available": len(conflicts) == 0,
        "requested_start": req_start.isoformat(timespec="seconds"),
        "requested_end": req_end.isoformat(timespec="seconds"),
        "buffer_minutes": int(pad.total_seconds() // 60),
        "daily_meetings": f"{daily_count}/{max_cap}",
        "conflicts": conflicts,
        "suggested_slots": suggested_slots,
    }
    if max_weekly > 0:
        result["weekly_meetings"] = f"{weekly_count}/{max_weekly}"
    if excluded_ids:
        result["excluded_event_ids"] = sorted(excluded_ids)
    if conflicts:
        result["open_windows_on_date"] = open_windows_on_date
        if next_available_day is not None:
            result["next_available_day"] = next_available_day
    else:
        result["policy_note"] = "Slot is free and clears all scheduled events, buffer padding, and focus blocks."
    return result

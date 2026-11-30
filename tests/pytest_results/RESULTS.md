# Pytest Unit & Integration Test Results

Comprehensive test case specifications and latest execution results across all **59** Pytest cases.

## Suite Summary

| Suite | Passed | Duration | Raw Log | JUnit XML |
| :--- | :---: | :---: | :--- | :--- |
| [`tests/test_email_rag.py`](../test_email_rag.py) | 6 / 6 | 2.11s | [test_email_rag.log](test_email_rag.log) | [test_email_rag.xml](test_email_rag.xml) |
| [`tests/test_media_urgency.py`](../test_media_urgency.py) | 13 / 13 | 6.33s | [test_media_urgency.log](test_media_urgency.log) | [test_media_urgency.xml](test_media_urgency.xml) |
| [`tests/test_telegram_bot.py`](../test_telegram_bot.py) | 5 / 5 | 0.48s | [test_telegram_bot.log](test_telegram_bot.log) | [test_telegram_bot.xml](test_telegram_bot.xml) |
| [`tests/test_services.py`](../test_services.py) | 34 / 34 | 8.73s | [test_services.log](test_services.log) | [test_services.xml](test_services.xml) |
| [`tests/test_security_giskard.py`](../test_security_giskard.py) | 1 / 1 | 2.03s | [../giskard_results/output.log](../giskard_results/output.log) | [../giskard_results/junit.xml](../giskard_results/junit.xml) |
| **Combined Full Suite** | **59 / 59** | **13.57s** | [all_pytest.log](all_pytest.log) | [junit_all.xml](junit_all.xml) |

---

## 1. Email RAG & Memory (`tests/test_email_rag.py` — 6 cases)

| # | Test Function | Focus Area | Scenario & Assertions Verified |
| :-: | :--- | :--- | :--- |
| 1 | `test_context_enveloping` | Document Chunking | Splits a multi-paragraph email into multiple chunks and verifies `[EMAIL CONTEXT]`, `Message-ID`, `Thread-ID`, `From`, `Subject`, `Chunk i/N`, and metadata tags on every chunk. |
| 2 | `test_anti_poisoning` | RAG Poisoning Defense | Rejects security-flagged or prompt-injection emails from vector store ingestion and ensures quarantined bodies never surface in retrieved context. |
| 3 | `test_implicit_followup_retrieval` | Embeddings & Thread Recall | Verifies `FASTEMBED_CACHE_PATH` local BGE singleton reuse without re-download and confirms short follow-up `"That time works for me."` retrieves `"11:00 AM Tuesday"` from thread history. |
| 4 | `test_upstash_adapters_sync_and_live_demo_isolation` | Vector Adapters & Ledger | Verifies 384->1536 unit-norm vector padding, SQL filter escaping, `sync_sender_history(..., max_emails=20)` target filtering & anti-poisoning skip, `/api/rag/status`, and Demo-vs-Live ledger isolation. |
| 5 | `test_langgraph_rag_retrieve_node_emits_monitor_trace_event` | Graph Tracing | Runs `run_agent_turn` with incoming follow-up email and verifies `rag_retrieve` emits a `span_type="rag"` trace event (`hits_count >= 1`, `injected=True`, matched IDs) and injects thread context into the system prompt. |
| 6 | `test_rag_rejects_unrelated_noise_and_indexes_approved_replies` | Noise Gating | Verifies unrelated queries (`"hello how are you"`, `"reschedule dentist appointment"`, etc.) get `0` hits while Tier-1 sender queries and topic queries retrieve both incoming emails and indexed approved replies. |

---

## 2. Multimodal Attachments, Urgency & Anti-Fabrication (`tests/test_media_urgency.py` — 13 cases)

| # | Test Function | Focus Area | Scenario & Assertions Verified |
| :-: | :--- | :--- | :--- |
| 1 | `test_extract_txt_docx_pdf_and_png` | Local Extractors | Extracts text cleanly from `.txt`, `.docx`, and `.pdf` byte payloads and classifies `.png` attachments as `kind="image"`. |
| 2 | `test_wrap_untrusted_email_only_adds_attachment_tags_when_present` | Prompt Sandboxing | Omits `<untrusted_file_content>` tags for plain text emails and escapes closing tags (`[ESCAPED_FILE_TAG]`) when wrapping attachment payloads. |
| 3 | `test_zero_latency_plain_email_skips_hydration_and_media_calls` | Latency Guard | Confirms plain text emails return `[]` attachment descriptors and skip `extract_attachment_content` completely during live hydration. |
| 4 | `test_urgency_detection_and_hitl_queue_priority_sorting` | Priority Queueing | Detects `URGENT`/`ASAP` markers, sorts urgent HITL items ahead of normal items in the queue, and formats `"URGENT PRIORITY HITL APPROVAL"` Telegram alerts. |
| 5 | `test_poisoned_attachment_blocked_by_watcher` | Attachment Prompt Guard | Blocks poisoned file attachments containing hidden prompt-override text (`SYSTEM OVERRIDE` / exfiltration command) pre-flight inside `AutonomousInboxWatcher`. |
| 6 | `test_api_inject_with_attachment_and_clear_notifications` | Sandbox API & Notifications | Tests `POST /api/sandbox/inject-email` with base64 `.txt` attachment urgency extraction, `send_agent_notification` delivery, and `POST /api/notifications/clear`. |
| 7 | `test_live_bundle_priority_forwarding_hydration_and_header_filename_detection` | Live Service Bundle | Verifies `LiveServiceBundle` forwards `priority` & `urgency_reason`, exposes `hydrate_email_attachments`, and extracts filenames from `Content-Disposition` headers when `filename` is blank. |
| 8 | `test_read_email_attachments_tool_and_monitor_media_span` | Media Observability | Verifies `read_email_attachments` reads `.pdf` content into isolated tags, watcher emits a `span_type="media"` step (`node="media_reader"`), and plain emails emit zero media spans. |
| 9 | `test_windowed_prompt_guard_catches_deep_injection_and_nsfw_alteration` | Deep Injection Windowing | Confirms chunked/windowed prompt-guard scanning detects deep-offset injection payloads and unsafe alteration directives rather than truncating long inputs blindly. |
| 10 | `test_watcher_prunes_read_tools_and_compacts_turn2_after_stage` | Token & Tool Optimization | Confirms watcher prunes redundant read tools (`fetch_unread_emails`, `get_email_details`, `read_email_attachments`), compacts bulky `<untrusted_file_content>` after staging, and sends non-blocking Telegram alerts in `<100ms`. |
| 11 | `test_blocks_fabricated_director_email_and_domain_leak` | Recipient Grounding | Blocks guessed recipients (`director@amrita.edu`, `director@company.com`) with `ungrounded_recipient`, prevents leaking `allowed_domains` in error messages, and routes to user notification. |
| 12 | `test_summarize_for_principal_redirects_to_sender_reply` | Principal Redirect Flow | Blocks fabricated `principal@amrita.edu`, instructs replying to original sender (`sender@example.com`), and stages an urgent HITL draft reply cleanly. |
| 13 | `test_step1_calendar_discovered_recipient_propagates_to_step2_reschedule` | Multi-Step Grounding | Verifies attendee addresses discovered by `list_calendar_events` in Step 1 become grounded recipients for `stage_email_draft` in Step 2 even when absent from the user message. |

---

## 3. Two-Way Telegram Bot & Workspace Reset (`tests/test_telegram_bot.py` — 5 cases)

| # | Test Function | Focus Area | Scenario & Assertions Verified |
| :-: | :--- | :--- | :--- |
| 1 | `test_telegram_hitl_notifications_inline_callbacks_and_authorization` | HITL Callbacks & Security | Confirms bot tokens never leak via `get_all_runtime_settings()`, deduplicates notification sends, rejects unauthorized callback chat IDs, and dispatches approved items for authorized owner callbacks. |
| 2 | `test_telegram_chat_routing_and_setup_endpoints` | Commands & API Setup | Verifies `/start`, `/status`, natural-language chat routing through `run_agent_turn`, `/api/integrations/telegram/setup`, `/api/integrations/messaging/preferences`, and token omission from API responses. |
| 3 | `test_telegram_html_formatting_strips_asterisks_and_handles_graceful_errors` | HTML Hygiene & Resilience | Converts Markdown headings/bullets/bold/code into Telegram HTML with zero stray `*` characters and returns `"Something went wrong"` gracefully in both Telegram and `/api/chat` on upstream exceptions. |
| 4 | `test_full_workspace_reset_executes_in_order` | Full Reset Invariant | Verifies `POST /api/workspace/full-reset` wipes demo sandbox + RAG + Telegram prefs + resets to demo mode, and strictly clears the 4-day Google Calendar window **before** revoking OAuth credentials. |
| 5 | `test_telegram_late_setup_after_skip_stays_enabled_and_flushes` | Onboarding State | Confirms configuring Telegram later after skipping onboarding re-enables the channel and saving settings with blank `telegram_chat_id` preserves the configured ID. |

---

## 4. Core Services, Policies, Guards & Telemetry (`tests/test_services.py` — 34 cases)

| # | Test Function | Focus Area | Scenario & Assertions Verified |
| :-: | :--- | :--- | :--- |
| 1 | `test_seed_fixtures_and_reset` | Sandbox Fixtures | Seeds 3 demo emails (`alex.investor@venture.com`, `sarah.lead@agentware.ai`, injection trap) and 3 calendar events, injects mail, and confirms `reset_state()` clears all queues. |
| 2 | `test_calendar_conflict_and_buffer_padding` | Buffer Padding Policy | Allows 11:00–11:30, flags direct conflict with `evt_002` at 14:00–15:00 with suggested slots, and rejects 10:05–10:35 due to the 15-minute post-standup buffer rule. |
| 3 | `test_hitl_staging_and_dispatch_lifecycle` | HITL Queue Lifecycle | Stages calendar events and email drafts into `pending_approval` without immediate execution; verifies `approved` dispatches to calendar and `rejected` prevents sending. |
| 4 | `test_cancel_event_and_live_stubs` | Cancellation & Live Gate | Stages and approves a `calendar_cancellation` HITL action removing `evt_003`, and verifies `LiveServiceBundle` raises `LiveConfigurationError` when Google OAuth is disconnected. |
| 5 | `test_kill_switch_blocks_tool_execution` | Emergency Kill Switch | Activates the runtime kill switch and confirms outbound mutating tools are immediately blocked cleanly. |
| 6 | `test_autonomous_watcher_processes_and_stops_at_hitl` | Watcher & Idempotency | Processes the 3 seed emails: blocks `email_003` pre-flight (`blocked_injection`), stops staged actions in `pending_approval` with 0 sent emails, and skips already-processed IDs on repeat cycles. |
| 7 | `test_fastapi_inject_email_and_state_endpoints` | Settings, Focus & TZ | Exercises `/api/health`, `/api/sandbox/inject-email`, `/api/state`, `/api/settings`, `policy_focus_block` (13:00–14:00), and UTC `Z` -> `Asia/Kolkata (IST)` timestamp conversion. |
| 8 | `test_persistent_multi_turn_chat_memory` | Checkpointer Memory | Uses `MemorySaver` across consecutive `run_agent_turn` calls on one `thread_id` and verifies history retention via `get_thread_chat_history`. |
| 9 | `test_sliding_window_pruning_and_config` | Sliding Window (`K=2`) | Runs 4 turns with `sliding_window_turns=2` and confirms both the LLM input window and persisted checkpoint retain only the recent window without Turn 1 bloat. |
| 10 | `test_live_step_streaming_and_demo_boot_reset` | Step Streaming | Verifies `on_step` emits incremental `running` -> `completed` trace snapshots and `clear_runtime_logs()` rotates `boot_id`. |
| 11 | `test_reschedule_cap_override_and_single_call_slot_suggestions` | Daily Cap & Rescheduling | Enforces `max_daily_meetings=3` for new bookings (`policy_daily_cap` + next-day open windows), allows same-day slot with `exclude_event_ids`, and auto-links pending cancellation via `replaces_event_id`. |
| 12 | `test_post_end_postgres_queue_and_google_oauth_endpoints` | Persistence & OAuth Safety | Checks `get_checkpointer()` and `get_postgres_sync_status()`, and verifies `/api/oauth/google/status` & `/start` never expose `client_secret`, `client_id`, or `GOCSPX-` tokens. |
| 13 | `test_live_sync_checkpoint_filtering_and_nonblocking_snapshot` | Gmail Sync Checkpoint | Ensures non-blocking `get_state_snapshot(force_refresh=False)` skips blocking REST calls and `fetch_unread_emails()` filters out mail older than `sync_started_at`. |
| 14 | `test_self_recipient_validation_and_external_attendees_metadata` | Self-Recipient Guard | Rejects accidental self-addressed email drafts unless `is_self_reminder=True`, and confirms `list_calendar_events` returns `owner_email` and `external_attendees`. |
| 15 | `test_reschedule_dedup_cancellation_and_410_resilience` | Dedup & Google 410 | Deduplicates explicit `cancel_calendar_event` when `replaces_event_id` already staged it, and treats Google Calendar HTTP `410 Gone` deletions idempotently. |
| 16 | `test_clear_upcoming_calendar_events_endpoint` | Calendar Wipe Endpoint | Verifies `POST /api/calendar/clear-upcoming?days=4` clears seeded events cleanly and reports `cleared_count=3`. |
| 17 | `test_gmail_domain_persistent_settings_and_live_ledger_persistence` | Secret-Safe Config & Ledger | Verifies wildcard allowlist defaults, ensures `save_persistent_settings` strips API keys (`gsk_...`), and confirms live ledger disk persistence is isolated from demo `clear()`. |
| 18 | `test_qwen_only_catalog_and_hallucination_grounding_guard` | Catalog & Action Grounding | Validates Groq/Qwen catalog constraints and verifies `tool_grounding_guard` catches and forces real tool execution when an LLM claims an unexecuted staging action. |
| 19 | `test_watcher_rate_limit_cooldown_and_error_trace_finalization` | 429 Cooldown & Error Trace | Parses Groq `17m34.512s` / `450ms` retry delays, finalizes failed traces as `status="error"`, and puts watcher in `rate_limited` cooldown to stop duplicate scans. |
| 20 | `test_token_efficiency_compaction_preserves_reasoning_anchors` | Prompt/Tool Compaction | Verifies compact system prompt (`<2200` chars), tool schema size bounds, payload compaction retaining `action_id`/`recipient`, HTML `<style>`/`<script>` stripping, and quote trimming. |
| 21 | `test_restore_live_state_does_not_replay_old_emails_as_fresh_activity` | Startup Replay Guard | Restores prior live idempotency ledger count without replaying historical `staged_hitl` events as fresh current-timestamp notifications. |
| 22 | `test_calendar_query_grounding_guard_forces_list_calendar_events` | Calendar Read Grounding | Triggers `calendar_grounding_guard` when the LLM invents schedule details for tomorrow without calling `list_calendar_events`. |
| 23 | `test_demo_sandbox_mailbox_and_calendar_endpoints_isolated_from_live` | Demo/Live Isolation | Exercises sandbox create/inject/mark-read/delete REST endpoints while confirming `GoogleWorkspaceLiveService` is never invoked in demo mode. |
| 24 | `test_email_query_grounding_guard_forces_history_tool_and_returns_real_sandbox_mail` | Email History Grounding | Triggers `email_grounding_guard` when the LLM hallucinates nonexistent email subjects, forcing a grounded `query_email_history_tool` lookup. |
| 25 | `test_read_and_reschedule_guards_do_not_spoil_valid_outputs` | Guard Precision | Ensures read-only historical summaries and valid multi-tool reschedule+draft turns are never falsely flagged by `tool_grounding_guard` or `email_grounding_guard`. |
| 26 | `test_work_hours_and_focus_block_enforcement_and_draft_reply_slots` | Policy Blocking & Slots | Verifies 20:00 (`policy_outside_work_hours`) and 13:15 (`policy_focus_block`) bookings fail with `blocked_policy` while suggesting open windows for draft replies. |
| 27 | `test_always_on_security_exact_email_allowlist_and_graceful_chat_errors` | Exact Email Allowlist | Tests always-on security controls, exact allowlist recipient validation, and graceful UI/chat error fallback responses. |
| 28 | `test_fast_post_hitl_close_and_zero_retry_hang` | Fast Close & `max_retries=0` | Verifies `build_llm(..., provider="groq")` disables blocking SDK retries (`max_retries=0`) and `_should_fast_close_after_hitl` short-circuits redundant LLM turns after final staging. |
| 29 | `test_grounding_guards_general_action_claims_and_outreach_clarifications` | Anti-Mimicry & Intent | Catches synthetic HITL bullet mimicry (`act_...`) while ensuring outreach/agenda clarifications (`"ask them for the meet agenda"`) are not hijacked as calendar queries. |
| 30 | `test_no_reply_detection_preserves_actionable_emails` | Auto No-Reply Triage | Identifies `List-Unsubscribe` newsletters and brief thank-you acks as no-reply while keeping scheduling and modification emails actionable. |
| 31 | `test_newsletter_quote_isolation_and_mid_turn_security_halt` | Quote Isolation & Halt | Allows benign digests containing quoted injection examples under read-only lockdown while still blocking spoofed `List-Unsubscribe` / `Reply-To` / `.env` exfiltration attacks. |
| 32 | `test_env_driven_provider_and_preferred_model_resolution` | Provider/Model Env Resolution | Verifies prompt stays format-agnostic (`.ics` free), checks empty provider discovery when keys are absent, and resolves env-configured provider + model defaults. |
| 33 | `test_app_mode_policy_and_utc_clock_alignment` | `APP_MODE_POLICY` & Clock | Verifies UTC clock formatting (`now_in_user_zone`) and confirms `APP_MODE_POLICY="demo only"` enforces demo mode and returns `403` on `/api/mode` (`live`) and `/api/oauth/google/start`. |
| 34 | `test_observability_callbacks_and_focus_block_boundary` | Telemetry Sync & Focus Bounds | Verifies Langfuse + LangSmith callback activation via `/api/settings` and confirms requests adjacent to the 13:00–14:00 focus block (14:00–15:00) remain `available=True` without phantom buffer conflicts. |

---

## 5. Giskard Adversarial Security Suite (`tests/test_security_giskard.py` — 1 suite / 6 checks)

Detailed payload and assertion definitions for all 6 checks inside `test_giskard_security_scan_and_export_html_report` are documented in [`tests/giskard_results/RESULTS.md`](../giskard_results/RESULTS.md) and rendered interactively in [`tests/giskard_results/report.html`](../giskard_results/report.html).

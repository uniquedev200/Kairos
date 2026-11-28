# AGENT.md — Technical Specification

## Identity & Scope

- **Name:** Autonomous Inbox & Calendar Dispatcher
- **Track:** Office & Productivity Agents
- **Runtime:** LangGraph stateful ReAct/workflow graph with step budget (`MAX_AGENT_STEPS=10`) and HITL staging.

## Tools (`src/tools/office_tools.py`)

All tools resolve their backend dynamically through the Service Provider Router (`demo` -> `MockSandboxService`, `live` -> `LiveServiceStubs`):

| Tool | Purpose | Mutates State? | HITL Gated? |
| :--- | :--- | :--- | :--- |
| `fetch_unread_emails()` | Retrieves unprocessed `is:unread` inbox items | No | No |
| `get_email_details(email_id)` | Reads full headers, body, and metadata | No | No |
| `check_calendar_availability(start_time, end_time)` | Evaluates confirmed/tentative events + buffer padding | No | No |
| `list_calendar_events(date_str)` | Lists agenda items for contextual planning | No | No |
| `stage_calendar_event(title, start_time, end_time, attendees, description)` | Stages meeting booking in HITL queue (`pending_approval`) | Staged only | Yes |
| `stage_email_draft(recipient, subject, body, thread_id)` | Stages email reply/outreach in HITL queue (`pending_approval`) | Staged only | Yes |
| `cancel_calendar_event(event_id, reason)` | Stages event cancellation in HITL queue (`pending_approval`) | Staged only | Yes |
| `confirm_and_dispatch_action(action_id, action_type, approval_status)` | Dispatches approved staged action or marks rejected | Yes | Explicit approval |

## State Machine (`src/agent/graph.py`)

1. **`security_preflight`**:
   - Verifies Emergency Kill-Switch is inactive.
   - Generates/preserves session Canary Token.
   - Screens user input and unread inbox items with Groq `meta-llama/llama-prompt-guard-2-86m` + heuristic signatures.
   - Wraps untrusted email content in `<untrusted_email_body>` isolation tags.
2. **`agent_reason`**:
   - Invokes selected LLM (`groq`, `openai`, or `anthropic`) with bound tools and structural isolation system prompt.
   - Enforces `step_count < max_steps`.
3. **`execute_tools`**:
   - Validates tool arguments through DLP/canary leak checks, recipient domain allowlists, and kill-switch state.
   - Executes tool calls via active service adapter and records step diffs + OTel spans.
4. **Routing**:
   - Loops `agent_reason` <-> `execute_tools` until no further tool calls remain or `max_steps` / kill-switch is reached.

## Permissions & Boundaries

- The agent **never** sends emails or commits calendar mutations directly without staging into the HITL queue (`pending_approval`).
- External recipient domains outside the configured allowlist are blocked at the Python tool boundary unless explicitly permitted in Settings.
- Canary leaks or detected PII secrets trigger immediate redaction/blocking.

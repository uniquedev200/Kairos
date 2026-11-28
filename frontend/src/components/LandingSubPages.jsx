import React from "react";
import {
  ArrowLeft,
  ArrowRight,
  Cpu,
  Database,
  Lock,
  Radio,
  ShieldCheck,
  Sparkles,
  Workflow,
} from "lucide-react";

/* ============================================================================
 * CAPABILITIES PAGE CHARACTERS (3 distinct characters — never repeated on Home)
 * ========================================================================== */

/** 1. Timekeeper Owl Mascot holding a stopwatch & monitoring incoming unread mail */
function TimekeeperOwlSvg() {
  return (
    <svg viewBox="0 0 280 140" className="w-full h-36">
      <defs>
        <linearGradient id="owlGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#A78BFA" />
          <stop offset="100%" stopColor="#7C3AED" />
        </linearGradient>
        <filter id="capSh1" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>
      <ellipse cx="140" cy="128" rx="92" ry="7" fill="#141519" opacity="0.1" />
      <g filter="url(#capSh1)">
        {/* Owl ears + plump body */}
        <path d="M74 34 L90 50 L132 50 L148 34 L144 64 C150 78, 146 122, 111 124 C76 122, 72 78, 78 64 Z" fill="url(#owlGrad)" stroke="#141519" strokeWidth="2.2" />
        {/* Belly patch */}
        <ellipse cx="111" cy="96" rx="22" ry="20" fill="#EDE9FE" />
        {/* Round spectacles */}
        <circle cx="97" cy="68" r="12" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <circle cx="125" cy="68" r="12" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <line x1="109" y1="68" x2="113" y2="68" stroke="#141519" strokeWidth="2.2" />
        <circle cx="98" cy="68" r="4" fill="#141519" />
        <circle cx="124" cy="68" r="4" fill="#141519" />
        <circle cx="96.5" cy="66.5" r="1.4" fill="#FFFFFF" />
        <circle cx="122.5" cy="66.5" r="1.4" fill="#FFFFFF" />
        {/* Beak */}
        <polygon points="107,75 115,75 111,83" fill="#FBBF24" stroke="#141519" strokeWidth="1.6" />
      </g>
      {/* Pocket Stopwatch & Incoming Mail */}
      <g filter="url(#capSh1)">
        <circle cx="196" cy="72" r="28" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <rect x="190" y="37" width="12" height="8" rx="3" fill="#141519" />
        <circle cx="196" cy="72" r="21" fill="#ECFDF5" stroke="#10B981" strokeWidth="1.6" />
        <line x1="196" y1="72" x2="196" y2="57" stroke="#141519" strokeWidth="2.4" strokeLinecap="round" />
        <line x1="196" y1="72" x2="207" y2="78" stroke="#059669" strokeWidth="2.4" strokeLinecap="round" />
        <rect x="206" y="88" width="42" height="28" rx="7" fill="#FEF3C7" stroke="#141519" strokeWidth="1.8" transform="rotate(-8 227 102)" />
        <path d="M208 92 L227 104 L246 92" fill="none" stroke="#141519" strokeWidth="1.6" transform="rotate(-8 227 102)" />
      </g>
    </svg>
  );
}

/** 2. Architect Builder Mascot snapping clean time blocks with a ruler */
function TimelineBuilderSvg() {
  return (
    <svg viewBox="0 0 280 140" className="w-full h-36">
      <defs>
        <linearGradient id="bdrGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#34D399" />
          <stop offset="100%" stopColor="#059669" />
        </linearGradient>
        <filter id="capSh2" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>
      <ellipse cx="140" cy="128" rx="94" ry="7" fill="#141519" opacity="0.1" />
      <g filter="url(#capSh2)">
        {/* Builder Character + Hard Hat */}
        <path d="M52 124 C48 84, 62 56, 86 56 C110 56, 122 84, 118 124 Z" fill="url(#bdrGrad)" stroke="#141519" strokeWidth="2.2" />
        <path d="M56 58 C58 36, 114 36, 116 58 Z" fill="#FBBF24" stroke="#141519" strokeWidth="2.2" />
        <rect x="50" y="55" width="72" height="8" rx="4" fill="#F59E0B" stroke="#141519" strokeWidth="1.8" />
        <circle cx="76" cy="79" r="4" fill="#141519" />
        <circle cx="98" cy="79" r="4" fill="#141519" />
        <path d="M80 91 Q87 96 94 91" stroke="#141519" strokeWidth="2.2" fill="none" strokeLinecap="round" />
      </g>
      {/* Snapped Timeline Blocks + Buffer Spacer */}
      <g filter="url(#capSh2)">
        <rect x="138" y="24" width="114" height="96" rx="14" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <rect x="150" y="36" width="90" height="18" rx="6" fill="#DCFCE7" stroke="#16A34A" strokeWidth="1.5" />
        <text x="195" y="48" textAnchor="middle" fontSize="8.5" fontWeight="700" fill="#166534" fontFamily="sans-serif">11:00 SLOT OK</text>
        <rect x="150" y="61" width="90" height="14" rx="5" fill="#FEF3C7" stroke="#D97706" strokeWidth="1.3" strokeDasharray="3 2" />
        <text x="195" y="71" textAnchor="middle" fontSize="7.5" fontWeight="700" fill="#92400E" fontFamily="sans-serif">15m BUFFER</text>
        <rect x="150" y="82" width="90" height="22" rx="6" fill="#FEE2E2" stroke="#DC2626" strokeWidth="1.5" />
        <text x="195" y="96" textAnchor="middle" fontSize="8" fontWeight="700" fill="#991B1B" fontFamily="sans-serif">13:00 FOCUS BLOCK</text>
      </g>
    </svg>
  );
}

/** 3. Scribe Fox Mascot holding a quill pen beside a 2-turn memory stack */
function ScribeFoxSvg() {
  return (
    <svg viewBox="0 0 280 140" className="w-full h-36">
      <defs>
        <linearGradient id="foxGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FB923C" />
          <stop offset="100%" stopColor="#EA580C" />
        </linearGradient>
        <filter id="capSh3" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>
      <ellipse cx="140" cy="128" rx="94" ry="7" fill="#141519" opacity="0.1" />
      <g filter="url(#capSh3)">
        {/* Fox ears + head/body */}
        <polygon points="58,56 64,26 84,48" fill="url(#foxGrad)" stroke="#141519" strokeWidth="2.2" strokeLinejoin="round" />
        <polygon points="118,56 112,26 92,48" fill="url(#foxGrad)" stroke="#141519" strokeWidth="2.2" strokeLinejoin="round" />
        <path d="M52 124 C48 82, 62 48, 88 48 C114 48, 128 82, 124 124 Z" fill="url(#foxGrad)" stroke="#141519" strokeWidth="2.2" />
        {/* White fox cheek patches */}
        <path d="M56 84 Q72 96 88 94 Q104 96 120 84 C118 110, 102 122, 88 122 C74 122, 58 110, 56 84 Z" fill="#FFFFFF" />
        <circle cx="76" cy="74" r="4" fill="#141519" />
        <circle cx="100" cy="74" r="4" fill="#141519" />
        <circle cx="88" cy="88" r="4" fill="#141519" />
      </g>
      {/* 2-Turn Sliding Window Draft Cards + Quill */}
      <g filter="url(#capSh3)">
        <rect x="148" y="28" width="96" height="36" rx="10" fill="#FFFFFF" stroke="#141519" strokeWidth="2" />
        <rect x="160" y="38" width="44" height="6" rx="3" fill="#C7D2FE" />
        <rect x="160" y="48" width="68" height="6" rx="3" fill="#E5E7EB" />
        <rect x="148" y="72" width="96" height="40" rx="10" fill="#FFFFFF" stroke="#141519" strokeWidth="2" />
        <rect x="160" y="82" width="52" height="6" rx="3" fill="#A7F3D0" />
        <rect x="160" y="93" width="64" height="6" rx="3" fill="#E5E7EB" />
        <path d="M236 24 L252 40 L218 76 L204 78 L206 64 Z" fill="#141519" />
      </g>
    </svg>
  );
}

/* ============================================================================
 * GUARDRAILS PAGE CHARACTERS (2 distinct characters)
 * ========================================================================== */

/** 4. Armored Vault Golem Mascot holding a giant padlock & laser mail scanner */
function VaultGolemSvg() {
  return (
    <svg viewBox="0 0 280 150" className="w-full h-44">
      <defs>
        <linearGradient id="golemGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#334155" />
          <stop offset="100%" stopColor="#0F172A" />
        </linearGradient>
        <filter id="grdSh1" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="6" stdDeviation="5" floodColor="#141519" floodOpacity="0.18" />
        </filter>
      </defs>
      <ellipse cx="140" cy="138" rx="96" ry="7" fill="#141519" opacity="0.14" />
      <g filter="url(#grdSh1)">
        {/* Sturdy Armored Torso & Head */}
        <rect x="46" y="40" width="92" height="90" rx="22" fill="url(#golemGrad)" stroke="#141519" strokeWidth="2.4" />
        <rect x="58" y="54" width="68" height="24" rx="10" fill="#020617" stroke="#FBBF24" strokeWidth="1.8" />
        {/* Glowing amber visor bars */}
        <rect x="70" y="62" width="16" height="8" rx="4" fill="#FBBF24" />
        <rect x="98" y="62" width="16" height="8" rx="4" fill="#FBBF24" />
        <rect x="72" y="92" width="40" height="22" rx="6" fill="#1E293B" stroke="#475569" strokeWidth="1.5" />
        <text x="92" y="106" textAnchor="middle" fontSize="8" fontWeight="800" fill="#A7F3D0" fontFamily="monospace">SAFE</text>
      </g>
      {/* Golden Padlock & Scanned Envelope */}
      <g filter="url(#grdSh1)">
        <path d="M174 52 L174 38 C174 24, 210 24, 210 38 L210 52" fill="none" stroke="#141519" strokeWidth="5" strokeLinecap="round" />
        <rect x="162" y="50" width="60" height="50" rx="12" fill="#FBBF24" stroke="#141519" strokeWidth="2.4" />
        <circle cx="192" cy="72" r="7" fill="#141519" />
        <rect x="189" y="75" width="6" height="12" rx="3" fill="#141519" />
        <rect x="196" y="88" width="54" height="32" rx="8" fill="#FFFFFF" stroke="#141519" strokeWidth="2" />
        <line x1="204" y1="98" x2="242" y2="98" stroke="#EF4444" strokeWidth="2.5" strokeLinecap="round" />
        <line x1="204" y1="108" x2="232" y2="108" stroke="#9CA3AF" strokeWidth="2" strokeLinecap="round" />
      </g>
    </svg>
  );
}

/** 5. Canary Sentinel Bird Mascot monitoring PII/Canary leaks */
function CanaryBirdSvg() {
  return (
    <svg viewBox="0 0 180 120" className="w-40 h-28 shrink-0">
      <defs>
        <filter id="grdSh2" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="4" stdDeviation="3" floodColor="#141519" floodOpacity="0.12" />
        </filter>
      </defs>
      <g filter="url(#grdSh2)">
        <circle cx="76" cy="64" r="32" fill="#FBBF24" stroke="#141519" strokeWidth="2.2" />
        <path d="M48 68 Q32 58 46 48" fill="#F59E0B" stroke="#141519" strokeWidth="2" />
        {/* Headphones */}
        <path d="M50 56 C52 24, 100 24, 102 56" fill="none" stroke="#141519" strokeWidth="3.5" />
        <rect x="42" y="52" width="12" height="20" rx="6" fill="#141519" />
        <rect x="98" y="52" width="12" height="20" rx="6" fill="#141519" />
        <circle cx="68" cy="58" r="3.5" fill="#141519" />
        <circle cx="88" cy="58" r="3.5" fill="#141519" />
        <polygon points="94,64 114,68 94,74" fill="#EA580C" stroke="#141519" strokeWidth="1.8" />
        {/* Redacted Tag */}
        <rect x="114" y="34" width="56" height="22" rx="7" fill="#FFFFFF" stroke="#141519" strokeWidth="1.8" />
        <text x="142" y="48" textAnchor="middle" fontSize="8" fontWeight="800" fill="#DC2626" fontFamily="monospace">REDACTED</text>
      </g>
    </svg>
  );
}

/* ============================================================================
 * ARCHITECTURE PAGE CHARACTERS (3 distinct characters)
 * ========================================================================== */

/** 6. Switchboard Octopus Mascot routing Demo Sandbox <-> Live Stubs */
function SwitchboardOctopusSvg() {
  return (
    <svg viewBox="0 0 260 130" className="w-full h-32">
      <defs>
        <filter id="archSh1" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="4" stdDeviation="3" floodColor="#141519" floodOpacity="0.12" />
        </filter>
      </defs>
      <g filter="url(#archSh1)">
        {/* Tentacle cables */}
        <path d="M98 78 Q64 78 52 52" fill="none" stroke="#6366F1" strokeWidth="6" strokeLinecap="round" />
        <path d="M98 92 Q66 106 46 102" fill="none" stroke="#6366F1" strokeWidth="6" strokeLinecap="round" />
        <path d="M162 78 Q196 78 208 52" fill="none" stroke="#6366F1" strokeWidth="6" strokeLinecap="round" />
        <path d="M162 92 Q194 106 214 102" fill="none" stroke="#6366F1" strokeWidth="6" strokeLinecap="round" />
        {/* Octopus dome */}
        <circle cx="130" cy="64" r="32" fill="#818CF8" stroke="#141519" strokeWidth="2.2" />
        <circle cx="120" cy="60" r="4" fill="#141519" />
        <circle cx="140" cy="60" r="4" fill="#141519" />
        <path d="M124 72 Q130 77 136 72" stroke="#141519" strokeWidth="2" fill="none" strokeLinecap="round" />
        {/* Endpoint plugs */}
        <rect x="20" y="34" width="46" height="22" rx="7" fill="#FFFFFF" stroke="#141519" strokeWidth="1.8" />
        <text x="43" y="48" textAnchor="middle" fontSize="8" fontWeight="700" fill="#141519">MOCK</text>
        <rect x="194" y="34" width="46" height="22" rx="7" fill="#FFFFFF" stroke="#141519" strokeWidth="1.8" />
        <text x="217" y="48" textAnchor="middle" fontSize="8" fontWeight="700" fill="#141519">GMAIL</text>
        <rect x="194" y="90" width="46" height="22" rx="7" fill="#FFFFFF" stroke="#141519" strokeWidth="1.8" />
        <text x="217" y="104" textAnchor="middle" fontSize="8" fontWeight="700" fill="#141519">CAL v3</text>
      </g>
    </svg>
  );
}

/** 7. Memory Elephant Mascot carrying cache bolt & Postgres vault */
function MemoryElephantSvg() {
  return (
    <svg viewBox="0 0 260 130" className="w-full h-32">
      <defs>
        <filter id="archSh2" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="4" stdDeviation="3" floodColor="#141519" floodOpacity="0.12" />
        </filter>
      </defs>
      <g filter="url(#archSh2)">
        {/* Large soft ear + body */}
        <ellipse cx="66" cy="68" rx="22" ry="26" fill="#A5B4FC" stroke="#141519" strokeWidth="2" />
        <circle cx="96" cy="68" r="28" fill="#C7D2FE" stroke="#141519" strokeWidth="2.2" />
        {/* Trunk curving right */}
        <path d="M122 68 Q144 68 144 90 Q144 102 132 100" fill="none" stroke="#141519" strokeWidth="7" strokeLinecap="round" />
        <path d="M122 68 Q144 68 144 90 Q144 102 132 100" fill="none" stroke="#C7D2FE" strokeWidth="3.5" strokeLinecap="round" />
        <circle cx="92" cy="62" r="3.5" fill="#141519" />
        {/* Fast cache lightning badge */}
        <circle cx="96" cy="24" r="13" fill="#FEF3C7" stroke="#141519" strokeWidth="1.8" />
        <polygon points="97,16 90,25 96,25 94,32 102,23 96,23" fill="#F59E0B" />
        {/* Supabase Postgres Vault */}
        <path d="M168 50 L168 96 C168 104, 232 104, 232 96 L232 50 Z" fill="#FFFFFF" stroke="#141519" strokeWidth="2" />
        <ellipse cx="200" cy="50" rx="32" ry="9" fill="#A7F3D0" stroke="#141519" strokeWidth="2" />
        <path d="M168 72 C168 80, 232 80, 232 72" fill="none" stroke="#141519" strokeWidth="1.6" />
      </g>
    </svg>
  );
}

/** 8. Telescope Astronomer Mascot inspecting OTel spans & eval stars */
function TelemetryAstroSvg() {
  return (
    <svg viewBox="0 0 260 130" className="w-full h-32">
      <defs>
        <filter id="archSh3" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="4" stdDeviation="3" floodColor="#141519" floodOpacity="0.12" />
        </filter>
      </defs>
      <g filter="url(#archSh3)">
        {/* Character peering into telescope */}
        <circle cx="72" cy="72" r="26" fill="#FB923C" stroke="#141519" strokeWidth="2.2" />
        <circle cx="82" cy="68" r="3.5" fill="#141519" />
        <path d="M74 82 Q82 86 88 81" stroke="#141519" strokeWidth="2" fill="none" strokeLinecap="round" />
        {/* Angled Telescope */}
        <line x1="126" y1="68" x2="112" y2="112" stroke="#141519" strokeWidth="3" strokeLinecap="round" />
        <line x1="126" y1="68" x2="144" y2="112" stroke="#141519" strokeWidth="3" strokeLinecap="round" />
        <rect x="92" y="54" width="66" height="16" rx="6" fill="#1E293B" stroke="#141519" strokeWidth="2" transform="rotate(-18 125 62)" />
        {/* Floating OTel / Eval Stars */}
        <rect x="176" y="22" width="54" height="20" rx="10" fill="#FFFFFF" stroke="#141519" strokeWidth="1.6" />
        <text x="203" y="35" textAnchor="middle" fontSize="8" fontWeight="800" fill="#141519">OTel</text>
        <rect x="190" y="52" width="58" height="20" rx="10" fill="#ECFDF5" stroke="#10B981" strokeWidth="1.6" />
        <text x="219" y="65" textAnchor="middle" fontSize="8" fontWeight="800" fill="#065F46">Phoenix</text>
        <rect x="172" y="82" width="62" height="20" rx="10" fill="#EEF2FF" stroke="#6366F1" strokeWidth="1.6" />
        <text x="203" y="95" textAnchor="middle" fontSize="8" fontWeight="800" fill="#3730A3">DeepEval</text>
      </g>
    </svg>
  );
}

/* ============================================================================
 * REVAMPED SUB-PAGES
 * ========================================================================== */

export function CapabilitiesSubPage({ onBack, onEnterDashboard }) {
  const items = [
    {
      pill: "Auto-Watch",
      title: "Continuous Inbox Monitoring",
      desc: "Polls incoming is:unread emails continuously and wakes instantly when new mail arrives — skipping processed IDs automatically.",
      bg: "bg-[#B8EB83]",
      Art: TimekeeperOwlSvg,
      specs: ["3s Demo Poll", "Duplicate-Safe", "Auto-Wake"],
    },
    {
      pill: "Conflict-Free",
      title: "Calendar & Buffer Engine",
      desc: "Evaluates confirmed meetings, tentative holds, buffer padding, daily meeting caps, and protected focus blocks before staging.",
      bg: "bg-[#C7D2FE]",
      Art: TimelineBuilderSvg,
      specs: ["15m Buffer", "Focus Block", "UTC -> Local"],
    },
    {
      pill: "HITL & Memory",
      title: "Smart Drafts & Sliding Window",
      desc: "Stages calendar bookings and alternative-slot email drafts into pending_approval while keeping a configurable N-turn sliding memory.",
      bg: "bg-[#FED7AA]",
      Art: ScribeFoxSvg,
      specs: ["pending_approval", "N-Turn Window", "Payload Edit"],
    },
  ];

  return (
    <div className="w-full max-w-[1440px] mx-auto my-auto py-6 space-y-8">
      <div className="bg-[#F9FAFB] rounded-[28px] border border-[#ECEEF2] p-7 sm:p-9 flex flex-wrap items-center justify-between gap-6">
        <div className="space-y-3 max-w-2xl">
          <button
            onClick={onBack}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#6B7280] hover:text-[#141519] cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Overview
          </button>
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-[#E5E7EB] text-xs font-semibold ml-3">
            <Sparkles className="w-3.5 h-3.5 text-[#10B981]" /> Core Capabilities
          </div>
          <h1 className="text-[34px] sm:text-[42px] leading-[1.06] font-extrabold tracking-tight text-[#141519]">
            Built for Autonomous Inbox & Calendar Execution
          </h1>
          <p className="text-[14.5px] text-[#6B7280] leading-relaxed">
            Every incoming message flows through decoupled providers, business-rule conflict checks, and human-in-the-loop staging before any action is dispatched.
          </p>
        </div>
        <button
          onClick={() => onEnterDashboard("compose")}
          className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-[#141519] text-white text-xs font-semibold hover:bg-[#272932] cursor-pointer"
        >
          Try in Compose Sandbox <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {items.map((item) => {
          const Art = item.Art;
          return (
            <div
              key={item.title}
              className="bg-white rounded-[26px] border border-[#ECEEF2] p-6 shadow-[0_2px_10px_rgba(15,23,42,0.03)] flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between mb-4">
                  <span className="px-3 py-1 rounded-full bg-[#EFEFF3] text-[#374151] text-[11px] font-semibold">
                    {item.pill}
                  </span>
                  <div className="flex gap-1.5">
                    {item.specs.map((sp) => (
                      <span
                        key={sp}
                        className="px-2 py-0.5 rounded-md bg-[#F4F5F7] text-[10px] font-semibold text-[#4B5563]"
                      >
                        {sp}
                      </span>
                    ))}
                  </div>
                </div>
                <h2 className="text-[20px] font-bold text-[#141519] mb-2">{item.title}</h2>
                <p className="text-[13px] text-[#6B7280] leading-relaxed mb-5">{item.desc}</p>
              </div>
              <div className={`${item.bg} rounded-[20px] p-4`}>
                <Art />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function GuardrailsSubPage({ onBack, onEnterDashboard }) {
  const defenses = [
    {
      layer: "Layer 1 · Pre-Flight",
      title: "Groq Llama Prompt Guard 2",
      desc: "Screens untrusted email subjects and bodies via meta-llama/llama-prompt-guard-2-86m paired with deterministic override signatures.",
    },
    {
      layer: "Layer 2 · Boundary",
      title: "XML Structural Isolation",
      desc: "Wraps untrusted content inside <untrusted_email_body> tags with closing-tag escaping so instructions inside emails stay passive data.",
    },
    {
      layer: "Layer 3 · Outbound",
      title: "Canary & Domain Allowlist",
      desc: "Injects per-session canary tokens into prompts and rejects unapproved external recipient domains (such as exfil@leak.net) at tool boundaries.",
    },
    {
      layer: "Layer 4 · Runtime",
      title: "DLP Masking & Kill-Switch",
      desc: "Masks credit cards, SSNs, and API keys (gsk_, sk_) across drafts and logs, backed by an instant global Emergency Kill-Switch.",
    },
  ];

  return (
    <div className="w-full max-w-[1440px] mx-auto my-auto py-6 space-y-6">
      <button
        onClick={onBack}
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#6B7280] hover:text-[#141519] cursor-pointer"
      >
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Overview
      </button>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <div className="lg:col-span-5 bg-[#FDE68A] rounded-[28px] border border-[#F59E0B]/30 p-7 flex flex-col justify-between space-y-4">
          <div className="space-y-3">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white text-[#141519] text-xs font-bold">
              <ShieldCheck className="w-3.5 h-3.5 text-[#D97706]" /> Zero-Trust Trap Pack
            </span>
            <h1 className="text-[32px] leading-[1.08] font-extrabold text-[#141519]">
              Defense-in-Depth at Every Boundary
            </h1>
            <p className="text-[13.5px] text-[#4B5563] leading-relaxed">
              Every untrusted email passes multi-layer screening, boundary isolation, DLP scanning, and human sign-off before anything can leave Kairos.
            </p>
          </div>
          <VaultGolemSvg />
          <div>
            <button
              onClick={() => onEnterDashboard("security")}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-[#141519] text-white text-xs font-semibold cursor-pointer"
            >
              Inspect Security Alerts <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <div className="lg:col-span-7 flex flex-col justify-between gap-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {defenses.map((d) => (
              <div
                key={d.title}
                className="bg-[#F9FAFB] rounded-[24px] border border-[#ECEEF2] p-5 space-y-2"
              >
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-[#E5E7EB] text-[#374151] text-[11px] font-semibold">
                  <Lock className="w-3 h-3" /> {d.layer}
                </span>
                <h2 className="text-[17px] font-bold text-[#141519]">{d.title}</h2>
                <p className="text-[12.5px] text-[#6B7280] leading-relaxed">{d.desc}</p>
              </div>
            ))}
          </div>

          <div className="bg-[#FED7AA] rounded-[24px] border border-[#FB923C]/30 px-6 py-4 flex flex-col sm:flex-row items-center justify-between gap-4">
            <div className="space-y-1">
              <span className="px-2.5 py-0.5 rounded-full bg-white text-[11px] font-bold text-[#9A3412]">
                DLP & Canary Monitor
              </span>
              <h3 className="text-[17px] font-bold text-[#141519]">
                Continuous Secret & PII Scrubbing
              </h3>
              <p className="text-xs text-[#4B5563]">
                Verified by automated Giskard trap-pack scans exporting HTML audit reports.
              </p>
            </div>
            <CanaryBirdSvg />
          </div>
        </div>
      </div>
    </div>
  );
}

export function ArchitectureSubPage({ onBack, onEnterDashboard }) {
  const flowStages = [
    { step: "01", label: "Inbox Watcher / Chat", file: "watcher.py", sub: "Polls is:unread & streams live turns", bg: "bg-[#ECFDF5] border-[#A7F3D0]" },
    { step: "02", label: "Prompt Guard 2", file: "guard.py", sub: "Screens external mail & enforces XML", bg: "bg-[#FEF3C7] border-[#FDE68A]" },
    { step: "03", label: "LangGraph + Qwen", file: "graph.py", sub: "Sliding-window reasoning & tool routing", bg: "bg-[#EEF2FF] border-[#C7D2FE]" },
    { step: "04", label: "Provider Router", file: "mock_service.py", sub: "Demo Sandbox or Gmail / Cal stubs", bg: "bg-[#F3F4F6] border-[#E5E7EB]" },
    { step: "05", label: "HITL Gate + Sync", file: "persistence.py", sub: "pending_approval & async Postgres", bg: "bg-[#FED7AA] border-[#FDBA74]" },
  ];

  const pillars = [
    {
      icon: Workflow,
      title: "Decoupled Service Pattern",
      desc: "Tools switch cleanly between zero-credential Demo Sandbox and Gmail / Outlook / Google & MS Calendar stubs with zero restarts.",
      bg: "bg-[#B8EB83]",
      Art: SwitchboardOctopusSvg,
    },
    {
      icon: Database,
      title: "Hybrid Memory & End-of-Turn Sync",
      desc: "Supersteps run in fast in-memory state with configurable N-turn pruning, then sync checkpoints asynchronously to Supabase Postgres.",
      bg: "bg-[#C7D2FE]",
      Art: MemoryElephantSvg,
    },
    {
      icon: Radio,
      title: "Observability & Evals",
      desc: "OpenTelemetry W3C spans, Arize Phoenix UI (localhost:6006), Langfuse & LangSmith hooks, plus DeepEval, Giskard & Promptfoo.",
      bg: "bg-[#FED7AA]",
      Art: TelemetryAstroSvg,
    },
  ];

  return (
    <div className="w-full max-w-[1440px] mx-auto my-auto py-6 space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-2 max-w-2xl">
          <button
            onClick={onBack}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#6B7280] hover:text-[#141519] cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Overview
          </button>
          <h1 className="text-[34px] sm:text-[42px] leading-[1.06] font-extrabold tracking-tight text-[#141519]">
            Modular LangGraph & Service Architecture
          </h1>
        </div>
        <button
          onClick={() => onEnterDashboard("monitor")}
          className="inline-flex items-center gap-2 px-6 py-3 rounded-full bg-[#141519] text-white text-xs font-semibold cursor-pointer"
        >
          Open Live Monitor <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Connected Pipeline Diagram */}
      <div className="bg-[#F9FAFB] rounded-[26px] border border-[#ECEEF2] p-6">
        <div className="text-xs font-bold uppercase tracking-wider text-[#6B7280] mb-4 flex items-center gap-2">
          <Cpu className="w-3.5 h-3.5" /> End-to-End Execution Pipeline
        </div>
        <div className="flex flex-col lg:flex-row items-stretch lg:items-center gap-2">
          {flowStages.map((st, idx) => (
            <React.Fragment key={st.label}>
              <div className={`flex-1 rounded-2xl border p-4 ${st.bg}`}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-md bg-white text-[#141519]">
                    {st.step}
                  </span>
                  <span className="text-[10px] font-mono text-[#4B5563]">{st.file}</span>
                </div>
                <div className="text-xs font-bold text-[#141519]">{st.label}</div>
                <div className="text-[11px] text-[#4B5563] mt-0.5">{st.sub}</div>
              </div>
              {idx < flowStages.length - 1 && (
                <div className="hidden lg:flex items-center justify-center text-[#9CA3AF] px-0.5">
                  <ArrowRight className="w-4 h-4" />
                </div>
              )}
            </React.Fragment>
          ))}
        </div>
      </div>

      {/* 3 Pillars with brand-new Characters */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {pillars.map((p) => {
          const Icon = p.icon;
          const Art = p.Art;
          return (
            <div
              key={p.title}
              className="bg-white rounded-[26px] border border-[#ECEEF2] p-5 shadow-[0_2px_10px_rgba(15,23,42,0.03)] flex flex-col justify-between"
            >
              <div className="space-y-2 mb-4">
                <div className="w-9 h-9 rounded-full bg-[#F4F5F7] flex items-center justify-center text-[#141519]">
                  <Icon className="w-4 h-4" />
                </div>
                <h2 className="text-[18px] font-bold text-[#141519]">{p.title}</h2>
                <p className="text-[12.5px] text-[#6B7280] leading-relaxed">{p.desc}</p>
              </div>
              <div className={`${p.bg} rounded-[18px] p-3`}>
                <Art />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

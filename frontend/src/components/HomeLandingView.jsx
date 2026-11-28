import React, { useState } from "react";
import { ArrowRight, ArrowUpRight } from "lucide-react";
import {
  ArchitectureSubPage,
  CapabilitiesSubPage,
  GuardrailsSubPage,
} from "./LandingSubPages.jsx";

/** Layered UI Calendar & Mascot illustration for HITL Calendar & Reply Staging */
function CalendarStagingArtwork({ className = "w-full h-32" }) {
  return (
    <svg viewBox="0 0 280 140" className={className}>
      <defs>
        <linearGradient id="calBodyGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#818CF8" />
          <stop offset="100%" stopColor="#6366F1" />
        </linearGradient>
        <filter id="softShadow1" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>

      <ellipse cx="144" cy="128" rx="92" ry="7" fill="#141519" opacity="0.1" />

      <g filter="url(#softShadow1)">
        <rect x="108" y="16" width="132" height="104" rx="15" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <path d="M108 32 C108 23.2 115.2 16 124 16 L224 16 C232.8 16 240 23.2 240 32 L240 42 L108 42 Z" fill="#141519" />
        <circle cx="134" cy="29" r="3.5" fill="#B8EB83" />
        <circle cx="214" cy="29" r="3.5" fill="#B8EB83" />
        <rect x="122" y="53" width="24" height="15" rx="4" fill="#F3F4F6" />
        <rect x="152" y="53" width="24" height="15" rx="4" fill="#F3F4F6" />
        <rect x="182" y="53" width="44" height="15" rx="4" fill="#DCFCE7" stroke="#16A34A" strokeWidth="1.5" />
        <rect x="122" y="74" width="44" height="15" rx="4" fill="#EEF2FF" />
        <rect x="172" y="74" width="24" height="15" rx="4" fill="#F3F4F6" />
        <rect x="202" y="74" width="24" height="15" rx="4" fill="#F3F4F6" />
        <rect x="122" y="96" width="104" height="16" rx="8" fill="#FEF3C7" stroke="#D97706" strokeWidth="1.3" />
        <text x="174" y="107" textAnchor="middle" fontSize="8.5" fontWeight="700" fill="#92400E" fontFamily="sans-serif">
          PENDING APPROVAL
        </text>
      </g>

      <g filter="url(#softShadow1)">
        <path
          d="M42 126 C38 84, 52 58, 76 58 C100 58, 112 84, 108 126 Z"
          fill="url(#calBodyGrad)"
          stroke="#141519"
          strokeWidth="2.2"
        />
        <path d="M56 70 C62 62, 80 62, 88 68" stroke="#C7D2FE" strokeWidth="3" strokeLinecap="round" fill="none" opacity="0.7" />
        <circle cx="66" cy="82" r="4.5" fill="#141519" />
        <circle cx="86" cy="82" r="4.5" fill="#141519" />
        <circle cx="64.5" cy="80.5" r="1.5" fill="#FFFFFF" />
        <circle cx="84.5" cy="80.5" r="1.5" fill="#FFFFFF" />
        <path d="M70 93 Q76 98 82 93" stroke="#141519" strokeWidth="2.2" fill="none" strokeLinecap="round" />
        <circle cx="102" cy="48" r="14" fill="#22C55E" stroke="#141519" strokeWidth="2.2" />
        <path d="M95 48 L100 53 L110 43" stroke="#FFFFFF" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </g>
    </svg>
  );
}

/** Layered Conflict Detection + Draft Reply Artwork */
function SmartDraftArtwork({ className = "w-full h-32" }) {
  return (
    <svg viewBox="0 0 280 140" className={className}>
      <defs>
        <linearGradient id="draftMascotGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FB923C" />
          <stop offset="100%" stopColor="#EA580C" />
        </linearGradient>
        <filter id="softShadow2" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>

      <ellipse cx="140" cy="128" rx="96" ry="7" fill="#141519" opacity="0.1" />

      <g filter="url(#softShadow2)" transform="rotate(-5 62 52)">
        <rect x="24" y="24" width="80" height="50" rx="12" fill="#FFF1F2" stroke="#141519" strokeWidth="2" />
        <rect x="34" y="34" width="40" height="8" rx="4" fill="#FECDD3" />
        <text x="34" y="56" fontSize="10" fontWeight="800" fill="#BE123C" fontFamily="sans-serif">
          14:00 BUSY
        </text>
        <circle cx="92" cy="32" r="9" fill="#EF4444" stroke="#141519" strokeWidth="1.8" />
        <path d="M88 28 L96 36 M96 28 L88 36" stroke="#FFFFFF" strokeWidth="2" strokeLinecap="round" />
      </g>

      <path
        d="M96 80 Q136 106 172 82"
        stroke="#141519"
        strokeWidth="2.2"
        strokeDasharray="4 4"
        fill="none"
        strokeLinecap="round"
      />

      <g filter="url(#softShadow2)">
        <circle cx="132" cy="90" r="29" fill="url(#draftMascotGrad)" stroke="#141519" strokeWidth="2.2" />
        <path d="M116 70 Q126 64 136 68" stroke="#FDBA74" strokeWidth="3" strokeLinecap="round" fill="none" />
        <rect x="113" y="78" width="16" height="12" rx="4" fill="#FFFFFF" stroke="#141519" strokeWidth="2" />
        <rect x="135" y="78" width="16" height="12" rx="4" fill="#FFFFFF" stroke="#141519" strokeWidth="2" />
        <line x1="129" y1="84" x2="135" y2="84" stroke="#141519" strokeWidth="2" />
        <circle cx="122" cy="84" r="2.6" fill="#141519" />
        <circle cx="144" cy="84" r="2.6" fill="#141519" />
        <path d="M125 100 Q132 104 139 100" stroke="#141519" strokeWidth="2.2" fill="none" strokeLinecap="round" />
      </g>

      <g filter="url(#softShadow2)" transform="rotate(4 212 62)">
        <rect x="166" y="30" width="88" height="62" rx="13" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <path d="M168 34 L210 62 L252 34" fill="none" stroke="#141519" strokeWidth="2" strokeLinejoin="round" />
        <rect x="178" y="68" width="46" height="7" rx="3.5" fill="#DBEAFE" />
        <rect x="178" y="79" width="64" height="6" rx="3" fill="#E5E7EB" />
        <rect x="188" y="14" width="56" height="20" rx="10" fill="#10B981" stroke="#141519" strokeWidth="1.8" />
        <text x="216" y="27" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#FFFFFF" fontFamily="sans-serif">
          15:00 OPEN
        </text>
      </g>
    </svg>
  );
}

/** Angry Guardian Character holding a Metallic Shield deflecting Injection Shards */
function AngryShieldGuardArtwork({ className = "w-full h-32" }) {
  return (
    <svg viewBox="0 0 280 140" className={className}>
      <defs>
        <linearGradient id="guardBodyGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#F87171" />
          <stop offset="100%" stopColor="#DC2626" />
        </linearGradient>
        <linearGradient id="shieldGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#FFFFFF" />
          <stop offset="100%" stopColor="#E2E8F0" />
        </linearGradient>
        <filter id="softShadow3" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.16" />
        </filter>
      </defs>

      <ellipse cx="132" cy="128" rx="94" ry="7" fill="#141519" opacity="0.12" />

      <g filter="url(#softShadow3)">
        <path d="M44 124 L60 62 L102 62 L112 124 Z" fill="#1E293B" stroke="#141519" strokeWidth="2" />
        <path
          d="M50 124 C46 76, 62 42, 88 42 C114 42, 126 76, 122 124 Z"
          fill="url(#guardBodyGrad)"
          stroke="#141519"
          strokeWidth="2.4"
        />
        <path d="M64 66 L83 74" stroke="#141519" strokeWidth="4" strokeLinecap="round" />
        <path d="M110 66 L91 74" stroke="#141519" strokeWidth="4" strokeLinecap="round" />
        <circle cx="74" cy="78" r="5" fill="#FFFFFF" stroke="#141519" strokeWidth="1.8" />
        <circle cx="100" cy="78" r="5" fill="#FFFFFF" stroke="#141519" strokeWidth="1.8" />
        <circle cx="75" cy="78" r="2.3" fill="#141519" />
        <circle cx="99" cy="78" r="2.3" fill="#141519" />
        <rect x="74" y="92" width="26" height="9" rx="4.5" fill="#FFFFFF" stroke="#141519" strokeWidth="2" />
        <line x1="82" y1="92" x2="82" y2="101" stroke="#141519" strokeWidth="1.5" />
        <line x1="92" y1="92" x2="92" y2="101" stroke="#141519" strokeWidth="1.5" />
      </g>

      <g filter="url(#softShadow3)">
        <path
          d="M158 22 L198 32 L198 72 C198 98, 178 114, 158 122 C138 114, 118 98, 118 72 L118 32 Z"
          fill="url(#shieldGrad)"
          stroke="#141519"
          strokeWidth="2.6"
        />
        <path
          d="M158 34 L186 41 L186 70 C186 90, 172 102, 158 109 C144 102, 130 90, 130 70 L130 41 Z"
          fill="#1E293B"
        />
        <path d="M158 50 L158 90 M142 68 L174 68" stroke="#FBBF24" strokeWidth="4.5" strokeLinecap="round" />
      </g>

      <g>
        <rect x="202" y="18" width="58" height="22" rx="7" fill="#FEE2E2" stroke="#DC2626" strokeWidth="1.8" transform="rotate(8 231 29)" />
        <text x="231" y="32" textAnchor="middle" fontSize="7.5" fontWeight="800" fill="#991B1B" fontFamily="monospace" transform="rotate(8 231 29)">
          OVERRIDE!
        </text>
        <path d="M224 46 L200 62 L210 68 L192 82" stroke="#DC2626" strokeWidth="3.2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <line x1="194" y1="50" x2="186" y2="44" stroke="#F59E0B" strokeWidth="2.5" strokeLinecap="round" />
        <line x1="196" y1="84" x2="188" y2="92" stroke="#F59E0B" strokeWidth="2.5" strokeLinecap="round" />
      </g>
    </svg>
  );
}

/** Sentinel Radar Bot watching Envelopes stream into Persistent Memory Stack */
function AutoWatcherMemoryArtwork({ className = "w-full h-32" }) {
  return (
    <svg viewBox="0 0 280 140" className={className}>
      <defs>
        <linearGradient id="botGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FFFFFF" />
          <stop offset="100%" stopColor="#F3F4F6" />
        </linearGradient>
        <filter id="softShadow4" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>

      <ellipse cx="140" cy="128" rx="94" ry="7" fill="#141519" opacity="0.1" />

      <path d="M78 20 Q100 4 122 20" stroke="#10B981" strokeWidth="2.4" fill="none" strokeLinecap="round" />
      <path d="M88 28 Q100 18 112 28" stroke="#10B981" strokeWidth="2.4" fill="none" strokeLinecap="round" />

      <g filter="url(#softShadow4)">
        <line x1="100" y1="40" x2="100" y2="24" stroke="#141519" strokeWidth="2.5" />
        <circle cx="100" cy="22" r="5" fill="#10B981" stroke="#141519" strokeWidth="2" />
        <rect x="52" y="40" width="96" height="74" rx="24" fill="url(#botGrad)" stroke="#141519" strokeWidth="2.2" />
        <rect x="66" y="55" width="68" height="29" rx="12" fill="#141519" />
        <circle cx="86" cy="69" r="5" fill="#34D399" />
        <circle cx="114" cy="69" r="5" fill="#34D399" />
        <rect x="80" y="94" width="40" height="8" rx="4" fill="#A7F3D0" stroke="#059669" strokeWidth="1.2" />
      </g>

      <g filter="url(#softShadow4)">
        <rect x="174" y="20" width="64" height="40" rx="10" fill="#FFFFFF" stroke="#141519" strokeWidth="2" />
        <path d="M176 24 L206 44 L236 24" stroke="#141519" strokeWidth="2" fill="none" />
        <circle cx="234" cy="22" r="7" fill="#FB923C" stroke="#141519" strokeWidth="1.8" />

        <path d="M172 78 L172 110 C172 117, 240 117, 240 110 L240 78 Z" fill="#C7D2FE" stroke="#141519" strokeWidth="2" />
        <ellipse cx="206" cy="78" rx="34" ry="9" fill="#E0E7FF" stroke="#141519" strokeWidth="2" />
        <path d="M172 94 C172 101, 240 101, 240 94" fill="none" stroke="#141519" strokeWidth="1.8" />
      </g>
    </svg>
  );
}

export default function HomeLandingView({ onEnterDashboard }) {
  const [section, setSection] = useState("home"); // home | capabilities | guardrails | architecture

  const features = [
    {
      pill: "HITL Gated",
      title: "Calendar & Reply Staging",
      desc: "Checks meetings, buffer padding, and lunch blocks before staging actions for approval.",
      bg: "bg-[#B8EB83]",
      Artwork: CalendarStagingArtwork,
      page: "capabilities",
    },
    {
      pill: "Conflict Aware",
      title: "Smart Reply Drafts",
      desc: "Detects overlaps automatically and drafts clear replies proposing open slots.",
      bg: "bg-[#C7D2FE]",
      Artwork: SmartDraftArtwork,
      page: "capabilities",
    },
    {
      pill: "Zero-Trust",
      title: "Prompt Guard & DLP",
      desc: "Screens external mail with Prompt Guard 2, XML isolation, canary checks, and PII masking.",
      bg: "bg-[#FDE68A]",
      Artwork: AngryShieldGuardArtwork,
      page: "guardrails",
    },
    {
      pill: "Always-On",
      title: "Auto-Monitor & Memory",
      desc: "Continuously watches unread mail with sliding-window memory and Postgres sync.",
      bg: "bg-[#FED7AA]",
      Artwork: AutoWatcherMemoryArtwork,
      page: "architecture",
    },
  ];

  const navLinks = [
    { id: "capabilities", label: "Capabilities" },
    { id: "guardrails", label: "Guardrails" },
    { id: "architecture", label: "Architecture" },
  ];

  return (
    <div className="min-h-screen w-full bg-white text-[#141519] flex flex-col justify-between px-6 py-7 sm:px-12 lg:px-16 lg:py-9">
      <header className="w-full max-w-[1440px] mx-auto flex items-center justify-between gap-4">
        <button
          onClick={() => setSection("home")}
          className="flex items-center gap-3 cursor-pointer"
        >
          <div className="w-10 h-10 rounded-full bg-gradient-to-br from-[#374151] via-[#1F2937] to-[#111827] shadow-sm flex items-center justify-center relative overflow-hidden">
            <div className="w-full h-[1.5px] bg-white/30 absolute" />
            <div className="h-full w-[1.5px] bg-white/30 absolute" />
          </div>
          <span className="text-[20px] font-bold tracking-tight text-[#141519]">
            Kairos
          </span>
        </button>

        <nav className="hidden md:flex items-center gap-2 text-[14px] font-medium">
          {navLinks.map((n) => (
            <button
              key={n.id}
              onClick={() => setSection(n.id)}
              className={`px-4 py-1.5 rounded-full transition-colors cursor-pointer ${
                section === n.id
                  ? "bg-[#141519] text-white font-semibold"
                  : "text-[#6B7280] hover:text-[#141519] hover:bg-[#F4F5F7]"
              }`}
            >
              {n.label}
            </button>
          ))}
        </nav>

        <button
          onClick={() => onEnterDashboard("overview")}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full border border-[#E5E7EB] bg-white hover:bg-[#141519] hover:text-white hover:border-[#141519] text-xs font-semibold text-[#141519] transition-all cursor-pointer"
        >
          Open Dashboard <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </header>

      {section === "capabilities" && (
        <CapabilitiesSubPage onBack={() => setSection("home")} onEnterDashboard={onEnterDashboard} />
      )}
      {section === "guardrails" && (
        <GuardrailsSubPage onBack={() => setSection("home")} onEnterDashboard={onEnterDashboard} />
      )}
      {section === "architecture" && (
        <ArchitectureSubPage onBack={() => setSection("home")} onEnterDashboard={onEnterDashboard} />
      )}

      {section === "home" && (
        <main className="w-full max-w-[1440px] mx-auto my-auto py-8 grid grid-cols-1 xl:grid-cols-12 gap-10 lg:gap-12 items-center">
          <div className="xl:col-span-5 space-y-6">
            <h1 className="text-[44px] sm:text-[56px] leading-[1.03] font-extrabold tracking-tight text-[#141519]">
              Watch Inbox.
              <br />
              Guard Prompts.
              <br />
              Stage at HITL.
            </h1>
            <p className="text-[15.5px] leading-relaxed text-[#6B7280] max-w-md">
              Kairos is an autonomous inbox and calendar agent built on LangGraph.
              It monitors incoming mail, validates availability against buffer and
              focus rules, deflects prompt injections, and holds every action for
              human sign-off.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                onClick={() => onEnterDashboard("overview")}
                className="inline-flex items-center gap-2.5 px-7 py-3.5 rounded-full bg-[#141519] hover:bg-[#272932] text-white text-sm font-semibold shadow-sm transition-colors cursor-pointer"
              >
                Go to Dashboard <ArrowRight className="w-4 h-4" />
              </button>
              <button
                onClick={() => setSection("capabilities")}
                className="inline-flex items-center gap-2 px-5 py-3.5 rounded-full bg-[#F4F5F7] hover:bg-[#E5E7EB] text-[#141519] text-sm font-semibold transition-colors cursor-pointer"
              >
                Explore Features
              </button>
            </div>
          </div>

          <div className="xl:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-5">
            {features.map((f) => {
              const Art = f.Artwork;
              return (
                <div
                  key={f.title}
                  onClick={() => setSection(f.page)}
                  className="group cursor-pointer bg-[#F9FAFB] hover:bg-white rounded-[24px] border border-[#ECEEF2] p-5 shadow-[0_2px_10px_rgba(15,23,42,0.03)] hover:shadow-[0_14px_32px_rgba(15,23,42,0.08)] transition-all flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <span className="px-3 py-1 rounded-full bg-[#EFEFF3] text-[#374151] text-[11px] font-semibold">
                        {f.pill}
                      </span>
                      <span className="w-7 h-7 rounded-full border border-[#E5E7EB] bg-white flex items-center justify-center text-[#141519] group-hover:bg-[#141519] group-hover:text-white transition-colors">
                        <ArrowUpRight className="w-3.5 h-3.5" />
                      </span>
                    </div>
                    <h2 className="text-[18px] leading-snug font-bold tracking-tight text-[#141519] mb-1">
                      {f.title}
                    </h2>
                    <p className="text-[12px] leading-relaxed text-[#6B7280] mb-3.5 line-clamp-2">
                      {f.desc}
                    </p>
                  </div>
                  <div className={`${f.bg} rounded-[18px] px-3 py-2 overflow-hidden`}>
                    <Art className="w-full h-28" />
                  </div>
                </div>
              );
            })}
          </div>
        </main>
      )}

      <footer className="w-full max-w-[1440px] mx-auto text-xs text-[#9CA3AF] flex items-center justify-between pt-2">
        <span>Kairos · Autonomous Inbox & Calendar Agent</span>
        <span>LangGraph · Groq Prompt Guard 2 · Supabase Postgres</span>
      </footer>
    </div>
  );
}

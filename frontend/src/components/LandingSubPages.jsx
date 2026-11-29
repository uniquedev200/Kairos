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
 * GUARDRAILS PAGE CHARACTERS (hand-drawn cartoon illustrations)
 * ========================================================================== */

/** 4. Hand-drawn Kairos Shield Defender blocking Prompt Injection, Jailbreak & Exfil attacks */
function VaultGolemSvg() {
  return (
    <svg viewBox="0 0 300 165" className="w-full h-44" aria-label="Cartoon Defender holding shield blocking prompt injection and jailbreak attacks">
      <ellipse cx="132" cy="148" rx="92" ry="7" fill="#141519" opacity="0.12" />

      {/* Cartoon Kairos Defender Character */}
      <g stroke="#141519" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
        {/* Cute legs */}
        <path d="M58 130 L55 144 M82 130 L85 144" strokeWidth="3.2" />
        <ellipse cx="52" cy="145" rx="7" ry="3.5" fill="#141519" />
        <ellipse cx="88" cy="145" rx="7" ry="3.5" fill="#141519" />
        {/* Plump cartoon dome body */}
        <path d="M36 132 C32 78, 48 48, 72 48 C96 48, 112 78, 108 132 Z" fill="#4ADE80" />
        {/* Little antenna */}
        <line x1="72" y1="48" x2="72" y2="33" />
        <circle cx="72" cy="29" r="4.5" fill="#B8EB83" />
        {/* Determined expressive eyes & smile */}
        <line x1="57" y1="73" x2="67" y2="76" strokeWidth="2.2" />
        <line x1="87" y1="73" x2="77" y2="76" strokeWidth="2.2" />
        <circle cx="62" cy="82" r="3.4" fill="#141519" stroke="none" />
        <circle cx="82" cy="82" r="3.4" fill="#141519" stroke="none" />
        <circle cx="61" cy="80.5" r="1.2" fill="#FFFFFF" stroke="none" />
        <circle cx="81" cy="80.5" r="1.2" fill="#FFFFFF" stroke="none" />
        <path d="M64 95 Q72 100 80 95" fill="none" />
        {/* Outstretched arm bracing the shield */}
        <path d="M98 92 Q115 92 126 88" fill="none" strokeWidth="4" />
      </g>

      {/* Big Heavy Cartoon Shield */}
      <g stroke="#141519" strokeWidth="2.5" strokeLinejoin="round">
        <path
          d="M122 44 L168 52 L164 102 C162 122, 144 134, 134 137 C124 132, 118 118, 118 96 Z"
          fill="#FFFFFF"
        />
        <path
          d="M128 53 L161 59 L158 99 C156 114, 144 124, 136 127 C129 123, 125 112, 125 94 Z"
          fill="#FEF3C7"
          strokeWidth="1.6"
        />
        {/* Checkmark emblem on shield */}
        <path d="M133 89 L140 96 L153 78" fill="none" stroke="#16A34A" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
      </g>

      {/* Deflected Attack Projectiles & Bounce Sparks */}
      <g>
        {/* Impact ripples */}
        <path d="M174 62 Q181 67 175 74" fill="none" stroke="#EF4444" strokeWidth="2" strokeLinecap="round" />
        <path d="M175 94 Q182 99 176 106" fill="none" stroke="#EF4444" strokeWidth="2" strokeLinecap="round" />
        {/* Prompt Injection envelope bouncing off */}
        <g transform="rotate(-12 232 34)">
          <rect x="190" y="20" width="96" height="24" rx="12" fill="#FEE2E2" stroke="#141519" strokeWidth="1.8" />
          <text x="238" y="35" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#991B1B" fontFamily="sans-serif">
            Prompt Injection
          </text>
        </g>
        <path d="M176 58 L193 42" stroke="#DC2626" strokeWidth="1.8" strokeDasharray="3 2" strokeLinecap="round" />

        {/* Jailbreak dart bouncing off */}
        <g transform="rotate(6 238 82)">
          <rect x="196" y="70" width="84" height="24" rx="12" fill="#FFEDD5" stroke="#141519" strokeWidth="1.8" />
          <text x="238" y="85" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#9A3412" fontFamily="sans-serif">
            Jailbreak
          </text>
        </g>
        <path d="M178 82 L195 82" stroke="#EA580C" strokeWidth="1.8" strokeDasharray="3 2" strokeLinecap="round" />

        {/* Exfil attempt bouncing down */}
        <g transform="rotate(14 234 128)">
          <rect x="192" y="116" width="86" height="24" rx="12" fill="#FCE7F3" stroke="#141519" strokeWidth="1.8" />
          <text x="235" y="131" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#9D174D" fontFamily="sans-serif">
            Exfil / PII
          </text>
        </g>
        <path d="M175 106 L195 119" stroke="#DB2777" strokeWidth="1.8" strokeDasharray="3 2" strokeLinecap="round" />
      </g>
    </svg>
  );
}

/** 5. Canary Sentinel Bird Mascot monitoring PII/Canary leaks */
function CanaryBirdSvg() {
  return (
    <svg viewBox="0 0 180 120" className="w-40 h-28 shrink-0" aria-label="Cartoon Canary Bird Mascot monitoring PII and Canary tokens">
      <g stroke="#141519" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
        {/* Little feet */}
        <path d="M68 94 L66 105 M82 94 L84 105" />
        {/* Plump canary body */}
        <circle cx="75" cy="64" r="30" fill="#FDE047" />
        {/* Wing */}
        <path d="M47 68 Q34 59 47 50 Q58 56 54 68 Z" fill="#FACC15" />
        {/* Headphones */}
        <path d="M49 56 C52 24, 98 24, 101 56" fill="none" strokeWidth="3.2" />
        <rect x="42" y="51" width="11" height="19" rx="5" fill="#141519" />
        <rect x="97" y="51" width="11" height="19" rx="5" fill="#141519" />
        {/* Eyes & beak */}
        <circle cx="67" cy="58" r="3.2" fill="#141519" stroke="none" />
        <circle cx="85" cy="58" r="3.2" fill="#141519" stroke="none" />
        <polygon points="90,63 110,67 90,73" fill="#FB923C" />
        {/* REDACTED Speech Badge */}
        <rect x="114" y="34" width="60" height="24" rx="8" fill="#FFFFFF" />
        <text x="144" y="49" textAnchor="middle" fontSize="8" fontWeight="800" fill="#DC2626" fontFamily="monospace" stroke="none">REDACTED</text>
      </g>
    </svg>
  );
}

/* ============================================================================
 * ARCHITECTURE PAGE CHARACTERS (clean hand-drawn cartoons)
 * ========================================================================== */

/** 6. Switchboard Octopus Mascot cleanly plugged into Mock and Live adapters */
function SwitchboardOctopusSvg() {
  return (
    <svg viewBox="0 0 280 136" className="w-full h-32" aria-label="Cartoon Switchboard Octopus connecting Mock and Live providers">
      {/* Every tentacle connects smoothly to a labeled endpoint card */}
      <g fill="none" stroke="#141519" strokeWidth="6.5" strokeLinecap="round">
        <path d="M112 62 C86 58, 78 38, 66 38" />
        <path d="M112 80 C86 84, 78 102, 66 102" />
        <path d="M168 62 C194 58, 202 38, 214 38" />
        <path d="M168 80 C194 84, 202 102, 214 102" />
      </g>
      <g fill="none" stroke="#818CF8" strokeWidth="3.2" strokeLinecap="round">
        <path d="M112 62 C86 58, 78 38, 66 38" />
        <path d="M112 80 C86 84, 78 102, 66 102" />
        <path d="M168 62 C194 58, 202 38, 214 38" />
        <path d="M168 80 C194 84, 202 102, 214 102" />
      </g>

      {/* Octopus Head */}
      <g stroke="#141519" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
        <ellipse cx="140" cy="68" rx="32" ry="30" fill="#A5B4FC" />
        <path d="M122 50 Q140 43 156 50" fill="none" stroke="#E0E7FF" strokeWidth="2.4" />
        <circle cx="129" cy="65" r="4" fill="#FFFFFF" />
        <circle cx="151" cy="65" r="4" fill="#FFFFFF" />
        <circle cx="130" cy="65" r="2.2" fill="#141519" stroke="none" />
        <circle cx="150" cy="65" r="2.2" fill="#141519" stroke="none" />
        <path d="M133 77 Q140 82 147 77" fill="none" />
      </g>

      {/* Left Endpoints: Mock Sandbox */}
      <g stroke="#141519" strokeWidth="1.8">
        <rect x="8" y="24" width="60" height="26" rx="8" fill="#FFFFFF" />
        <text x="38" y="40" textAnchor="middle" fontSize="8" fontWeight="800" fill="#141519" stroke="none">MOCK MAIL</text>
        <rect x="8" y="88" width="60" height="26" rx="8" fill="#FFFFFF" />
        <text x="38" y="104" textAnchor="middle" fontSize="8" fontWeight="800" fill="#141519" stroke="none">MOCK CAL</text>
      </g>

      {/* Right Endpoints: Live Google Workspace */}
      <g stroke="#141519" strokeWidth="1.8">
        <rect x="212" y="24" width="60" height="26" rx="8" fill="#ECFDF5" />
        <text x="242" y="40" textAnchor="middle" fontSize="8" fontWeight="800" fill="#065F46" stroke="none">GMAIL API</text>
        <rect x="212" y="88" width="60" height="26" rx="8" fill="#E8F0FE" />
        <text x="242" y="104" textAnchor="middle" fontSize="8" fontWeight="800" fill="#174EA6" stroke="none">GCAL v3</text>
      </g>
    </svg>
  );
}

/** 7. Drawn Cartoon Elephant carrying fast RAM cache to Postgres Vault */
function MemoryElephantSvg() {
  return (
    <svg viewBox="0 0 280 136" className="w-full h-32" aria-label="Cartoon Memory Elephant syncing fast memory to Postgres vault">
      <ellipse cx="105" cy="122" rx="68" ry="6" fill="#141519" opacity="0.1" />

      <g stroke="#141519" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round">
        {/* Little tail */}
        <path d="M40 82 Q28 84 26 94" fill="none" />
        {/* Back legs */}
        <rect x="48" y="96" width="16" height="22" rx="6" fill="#94A3B8" />
        <rect x="86" y="96" width="16" height="22" rx="6" fill="#94A3B8" />
        {/* Plump Elephant Body */}
        <ellipse cx="78" cy="78" rx="38" ry="28" fill="#CBD5E1" />
        {/* Front legs */}
        <rect x="56" y="98" width="16" height="22" rx="6" fill="#CBD5E1" />
        <rect x="94" y="98" width="16" height="22" rx="6" fill="#CBD5E1" />

        {/* Big Cartoon Elephant Head & Floppy Ear */}
        <circle cx="116" cy="60" r="24" fill="#CBD5E1" />
        {/* Big Floppy Ear */}
        <path d="M104 42 C82 36, 74 72, 92 84 C102 88, 110 74, 108 58 Z" fill="#A5B4FC" />
        {/* Curved Trunk curling up happily */}
        <path d="M137 60 C158 60, 162 84, 148 92 C140 96, 134 89, 139 83" fill="none" strokeWidth="9" />
        <path d="M137 60 C158 60, 162 84, 148 92 C140 96, 134 89, 139 83" fill="none" stroke="#CBD5E1" strokeWidth="4.6" />
        {/* Cute Ivory Tusk */}
        <path d="M130 74 Q142 78 145 70" fill="none" stroke="#FFFFFF" strokeWidth="3.5" />
        {/* Expressive Eye & Smile */}
        <circle cx="122" cy="54" r="3.2" fill="#141519" stroke="none" />
        <circle cx="121" cy="52.8" r="1" fill="#FFFFFF" stroke="none" />
        <path d="M122 68 Q128 72 133 67" fill="none" strokeWidth="1.8" />
      </g>

      {/* Fast RAM Lightning Chip */}
      <g stroke="#141519" strokeWidth="1.8">
        <rect x="134" y="14" width="44" height="24" rx="12" fill="#FEF3C7" />
        <text x="156" y="29" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#92400E" stroke="none">RAM ⚡</text>
      </g>

      {/* Dashed Sync Arrow -> Postgres Vault */}
      <path d="M168 68 L194 68" stroke="#141519" strokeWidth="2" strokeDasharray="4 3" strokeLinecap="round" />
      <polygon points="192,63 200,68 192,73" fill="#141519" />

      <g stroke="#141519" strokeWidth="2">
        <path d="M206 50 L206 102 C206 111, 266 111, 266 102 L266 50 Z" fill="#FFFFFF" />
        <ellipse cx="236" cy="50" rx="30" ry="9" fill="#A7F3D0" />
        <path d="M206 72 C206 80, 266 80, 266 72" fill="none" />
        <text x="236" y="94" textAnchor="middle" fontSize="7.5" fontWeight="800" fill="#065F46" stroke="none">POSTGRES</text>
      </g>
    </svg>
  );
}

/** 8. Drawn Cartoon Astronomer inspecting OTel spans, Phoenix & Giskard */
function TelemetryAstroSvg() {
  return (
    <svg viewBox="0 0 280 136" className="w-full h-32" aria-label="Cartoon Astronomer peering through telescope at OTel, Phoenix, and Giskard">
      <g stroke="#141519" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round">
        {/* Cute explorer character */}
        <path d="M40 122 C38 92, 50 78, 70 78 C90 78, 102 92, 100 122 Z" fill="#FDBA74" />
        <circle cx="70" cy="60" r="22" fill="#FB923C" />
        {/* Round visor & friendly eye */}
        <circle cx="77" cy="58" r="8" fill="#FFFFFF" />
        <circle cx="79" cy="58" r="2.8" fill="#141519" stroke="none" />
        <path d="M72 70 Q78 74 84 69" fill="none" strokeWidth="1.8" />
        {/* Tripod + Telescope */}
        <line x1="126" y1="68" x2="112" y2="116" strokeWidth="3" />
        <line x1="126" y1="68" x2="144" y2="116" strokeWidth="3" />
        <rect x="92" y="52" width="66" height="16" rx="6" fill="#334155" transform="rotate(-16 125 60)" />
      </g>
      {/* Floating Trace / Eval Badges */}
      <g stroke="#141519" strokeWidth="1.7">
        <rect x="184" y="20" width="64" height="22" rx="11" fill="#FFFFFF" />
        <text x="216" y="34" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#141519" stroke="none">OTel</text>
        <rect x="196" y="52" width="68" height="22" rx="11" fill="#ECFDF5" />
        <text x="230" y="66" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#065F46" stroke="none">Phoenix</text>
        <rect x="182" y="86" width="70" height="22" rx="11" fill="#EEF2FF" />
        <text x="217" y="100" textAnchor="middle" fontSize="8.5" fontWeight="800" fill="#3730A3" stroke="none">Giskard</text>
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
              <ShieldCheck className="w-3.5 h-3.5 text-[#D97706]" /> Zero-Trust Guardrails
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
                Verified by automated Giskard security scans exporting HTML audit reports.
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
    { step: "01", label: "Inbox Watcher / Chat", file: "watcher.py", sub: "Polls unread mail & streams live turns", bg: "bg-[#ECFDF5] border-[#A7F3D0]" },
    { step: "02", label: "Prompt Guard", file: "guard.py", sub: "Screens incoming mail & wraps XML tags", bg: "bg-[#FEF3C7] border-[#FDE68A]" },
    { step: "03", label: "Agent Loop", file: "graph.py", sub: "LLM → Tools → Evaluate outputs → repeat or END", bg: "bg-[#EEF2FF] border-[#C7D2FE]" },
    { step: "04", label: "HITL Gate", file: "hitl_queue", sub: "Holds staged writes for UI & Telegram sign-off", bg: "bg-[#FED7AA] border-[#FDBA74]" },
    { step: "05", label: "Dispatch & Sync", file: "services + db", sub: "Sends approved actions & syncs Postgres", bg: "bg-[#F3F4F6] border-[#E5E7EB]" },
  ];

  const readTools = [
    "fetch_unread_emails",
    "get_email_details",
    "query_email_history_tool",
    "list_calendar_events",
    "check_calendar_availability",
    "read_email_attachments",
  ];
  const writeTools = [
    "stage_calendar_event",
    "stage_email_draft",
    "cancel_calendar_event",
    "send_agent_notification",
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
      desc: "OpenTelemetry W3C spans, Arize Phoenix UI (localhost:6006), Langfuse & LangSmith hooks, plus Giskard & Promptfoo.",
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

      {/* Connected Pipeline + Agent Loop Diagram */}
      <div className="bg-[#F9FAFB] rounded-[26px] border border-[#ECEEF2] p-6 space-y-5">
        <div>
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

        {/* Agent Loop Sub-Diagram */}
        <div className="bg-white rounded-2xl border border-[#C7D2FE] p-4 sm:p-5 space-y-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-[#3730A3] uppercase tracking-wider">
              Inside Step 03 · How the Agent Loop Works
            </span>
            <span className="text-[11px] font-medium text-[#6B7280]">
              Loops only until all needed read &amp; staging steps complete
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <div className="px-3.5 py-2 rounded-xl bg-[#EEF2FF] border border-[#C7D2FE] font-bold text-[#1E1B4B]">
              1. LLM Reasons
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-[#9CA3AF]" />
            <div className="px-3.5 py-2 rounded-xl bg-[#ECFDF5] border border-[#A7F3D0] font-bold text-[#065F46]">
              2. Calls Tools
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-[#9CA3AF]" />
            <div className="px-3.5 py-2 rounded-xl bg-[#FEF3C7] border border-[#FDE68A] font-bold text-[#92400E]">
              3. Evaluates Tool Outputs
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-[#9CA3AF]" />
            <div className="px-3.5 py-2 rounded-xl bg-[#FFF1EE] border border-[#FDBA74] font-semibold text-[#9A3412]">
              4. More Tools Needed? ↺ Loop back to Step 1
            </div>
            <ArrowRight className="w-3.5 h-3.5 text-[#9CA3AF]" />
            <div className="px-3.5 py-2 rounded-xl bg-[#141519] text-white font-bold">
              5. Else → END (Reply + HITL)
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1 text-[11px]">
            <div className="p-3 rounded-xl bg-[#F8F9FB] border border-[#ECEEF2] space-y-1.5">
              <div className="font-bold text-[#374151]">Read &amp; Check Tools</div>
              <div className="flex flex-wrap gap-1.5">
                {readTools.map((t) => (
                  <code key={t} className="px-2 py-0.5 rounded-md bg-white border border-[#E5E7EB] text-[#141519]">
                    {t}
                  </code>
                ))}
              </div>
            </div>
            <div className="p-3 rounded-xl bg-[#F8F9FB] border border-[#ECEEF2] space-y-1.5">
              <div className="font-bold text-[#374151]">Write Tools (Stopped Safely at HITL)</div>
              <div className="flex flex-wrap gap-1.5">
                {writeTools.map((t) => (
                  <code key={t} className="px-2 py-0.5 rounded-md bg-white border border-[#E5E7EB] text-[#9A3412]">
                    {t}
                  </code>
                ))}
              </div>
            </div>
          </div>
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

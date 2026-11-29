import React from "react";

/** Hand-drawn SVG mascot matching the Kairos editorial line-art aesthetic. */
export default function KairosMascotLogo({ sizeClass = "w-9 h-9", alt = "Kairos Mascot" }) {
  return (
    <div
      role="img"
      aria-label={alt}
      className={`${sizeClass} rounded-full bg-[#ECFDF5] border-2 border-[#141519] shadow-xs flex items-center justify-center overflow-hidden shrink-0`}
    >
      <svg viewBox="0 0 64 64" className="w-full h-full">
        <defs>
          <linearGradient id="kairosCharGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#4ADE80" />
            <stop offset="100%" stopColor="#16A34A" />
          </linearGradient>
        </defs>
        {/* Subtle top antenna accent */}
        <path d="M32 10 L32 17" stroke="#141519" strokeWidth="2.4" strokeLinecap="round" />
        <circle cx="32" cy="8.5" r="3.2" fill="#B8EB83" stroke="#141519" strokeWidth="2" />
        {/* Rounded character body */}
        <path
          d="M15 54 C12 31, 20 17, 32 17 C44 17, 52 31, 49 54 Z"
          fill="url(#kairosCharGrad)"
          stroke="#141519"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />
        {/* Crisp highlight */}
        <path d="M22 25 C26 21, 35 21, 39 24" stroke="#DCFCE7" strokeWidth="2.4" strokeLinecap="round" fill="none" opacity="0.85" />
        {/* Expressive eyes */}
        <circle cx="26.5" cy="32" r="3.1" fill="#141519" />
        <circle cx="37.5" cy="32" r="3.1" fill="#141519" />
        <circle cx="25.5" cy="30.9" r="1.1" fill="#FFFFFF" />
        <circle cx="36.5" cy="30.9" r="1.1" fill="#FFFFFF" />
        {/* Friendly smile */}
        <path d="M27.5 39.5 Q32 43.5 36.5 39.5" stroke="#141519" strokeWidth="2.3" fill="none" strokeLinecap="round" />
      </svg>
    </div>
  );
}

/** Shared hand-drawn Telegram + Kairos Mascot vector scene (matching Home & Setup cards). */
export function TelegramMascotArtwork({ className = "w-full h-36" }) {
  return (
    <svg viewBox="0 0 300 150" className={className} aria-label="Kairos Telegram Notifications and HITL Illustration">
      <defs>
        <linearGradient id="tgCardMascotGrad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#4ADE80" />
          <stop offset="100%" stopColor="#16A34A" />
        </linearGradient>
        <filter id="tgSoftShadow" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="5" stdDeviation="4" floodColor="#141519" floodOpacity="0.14" />
        </filter>
      </defs>

      <ellipse cx="152" cy="137" rx="108" ry="7" fill="#141519" opacity="0.1" />

      {/* Telegram Chat Window Card on right */}
      <g filter="url(#tgSoftShadow)">
        <rect x="116" y="16" width="154" height="114" rx="16" fill="#FFFFFF" stroke="#141519" strokeWidth="2.2" />
        <path d="M116 32 C116 23.2 123.2 16 132 16 L254 16 C262.8 16 270 23.2 270 32 L270 42 L116 42 Z" fill="#141519" />
        <circle cx="132" cy="29" r="4.5" fill="#0EA5E9" />
        <text x="144" y="32" fontSize="8.5" fontWeight="700" fill="#FFFFFF" fontFamily="sans-serif">
          TELEGRAM · HITL &amp; ALERTS
        </text>

        {/* Agent Notification Bubble */}
        <rect x="128" y="51" width="130" height="28" rx="8" fill="#E0F2FE" stroke="#0284C7" strokeWidth="1.3" />
        <circle cx="140" cy="65" r="5" fill="#0EA5E9" />
        <path d="M138 65 L140 67 L143 63" stroke="#FFFFFF" strokeWidth="1.6" fill="none" strokeLinecap="round" />
        <rect x="150" y="58" width="66" height="5.5" rx="2.5" fill="#0369A1" opacity="0.8" />
        <rect x="150" y="67" width="96" height="4.5" rx="2" fill="#0369A1" opacity="0.4" />

        {/* Approve / Reject HITL Buttons */}
        <rect x="128" y="88" width="62" height="28" rx="9" fill="#DCFCE7" stroke="#16A34A" strokeWidth="1.5" />
        <text x="159" y="105" textAnchor="middle" fontSize="8.5" fontWeight="700" fill="#065F46" fontFamily="sans-serif">
          Approve
        </text>
        <rect x="196" y="88" width="62" height="28" rx="9" fill="#FEE2E2" stroke="#DC2626" strokeWidth="1.5" />
        <text x="227" y="105" textAnchor="middle" fontSize="8.5" fontWeight="700" fill="#991B1B" fontFamily="sans-serif">
          Reject
        </text>
      </g>

      {/* Hand-drawn Kairos Character Mascot holding Telegram paper plane */}
      <g filter="url(#tgSoftShadow)">
        <path d="M68 38 L68 48" stroke="#141519" strokeWidth="2.4" strokeLinecap="round" />
        <circle cx="68" cy="35" r="4" fill="#B8EB83" stroke="#141519" strokeWidth="2" />
        <path
          d="M34 132 C28 84, 44 48, 68 48 C92 48, 108 84, 102 132 Z"
          fill="url(#tgCardMascotGrad)"
          stroke="#141519"
          strokeWidth="2.3"
          strokeLinejoin="round"
        />
        <path d="M48 64 C56 56, 76 56, 84 62" stroke="#DCFCE7" strokeWidth="3" strokeLinecap="round" fill="none" opacity="0.8" />
        <circle cx="58" cy="80" r="4.3" fill="#141519" />
        <circle cx="78" cy="80" r="4.3" fill="#141519" />
        <circle cx="56.5" cy="78.5" r="1.5" fill="#FFFFFF" />
        <circle cx="76.5" cy="78.5" r="1.5" fill="#FFFFFF" />
        <path d="M61 93 Q68 99 75 93" stroke="#141519" strokeWidth="2.4" fill="none" strokeLinecap="round" />

        {/* Telegram Paper Plane Badge */}
        <circle cx="102" cy="54" r="16" fill="#0EA5E9" stroke="#141519" strokeWidth="2.2" />
        <path
          d="M94 54 L109 47 L105 62 L100 57 L94 54 Z"
          fill="#FFFFFF"
          stroke="#141519"
          strokeWidth="1.3"
          strokeLinejoin="round"
        />
      </g>
    </svg>
  );
}

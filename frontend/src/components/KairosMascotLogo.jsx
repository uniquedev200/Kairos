import React from "react";

export default function KairosMascotLogo({ sizeClass = "w-9 h-9", alt = "Kairos Slime Mascot" }) {
  return (
    <div
      className={`${sizeClass} rounded-full bg-white border-2 border-[#A7F3D0] shadow-sm flex items-center justify-center overflow-hidden shrink-0`}
    >
      <img
        src="/assets/kairos-mascot.jpg"
        alt={alt}
        className="w-full h-full object-cover scale-110"
      />
    </div>
  );
}

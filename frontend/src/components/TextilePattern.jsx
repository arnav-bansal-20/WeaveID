import React from 'react';

export function WeaveLogoIcon({ className = 'w-8 h-8' }) {
  return (
    <svg
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <rect
        x="2"
        y="2"
        width="36"
        height="36"
        rx="8"
        stroke="#B58A45"
        strokeWidth="1.75"
      />
      {/* Interlaced warp and weft threads */}
      <path
        d="M11 10V30M20 10V30M29 10V30"
        stroke="#B58A45"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <path
        d="M9 14H31M9 20H31M9 26H31"
        stroke="#F7F3E9"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <circle cx="20" cy="20" r="2.5" fill="#B58A45" />
    </svg>
  );
}

export function SubtleTextileMotif({ className = '' }) {
  return (
    <svg
      viewBox="0 0 240 240"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <g stroke="#B58A45" strokeOpacity="0.18" strokeWidth="1">
        <polygon points="120,20 220,120 120,220 20,120" />
        <polygon points="120,45 195,120 120,195 45,120" />
        <polygon points="120,70 170,120 120,170 70,120" />
        <line x1="120" y1="20" x2="120" y2="220" />
        <line x1="20" y1="120" x2="220" y2="120" />
        <circle cx="120" cy="120" r="14" />
      </g>
    </svg>
  );
}

export function ZariBorderStrip() {
  return (
    <div className="w-full overflow-hidden py-1" aria-hidden="true">
      <svg
        viewBox="0 0 1200 16"
        preserveAspectRatio="none"
        className="w-full h-3"
        fill="none"
      >
        <path
          d="M0 8 H1200"
          stroke="#B58A45"
          strokeOpacity="0.35"
          strokeWidth="1"
        />
        {Array.from({ length: 40 }).map((_, idx) => {
          const x = idx * 30 + 15;
          return (
            <polygon
              key={idx}
              points={`${x},3 ${x + 5},8 ${x},13 ${x - 5},8`}
              stroke="#B58A45"
              strokeOpacity="0.45"
              strokeWidth="1"
              fill="none"
            />
          );
        })}
      </svg>
    </div>
  );
}

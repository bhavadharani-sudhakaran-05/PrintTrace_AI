import React from 'react';

export default function HeroBanner() {
  return (
    <div className="bg-[#1D1B4B] rounded-2xl px-7 py-6 text-white relative overflow-hidden shadow-card flex items-center justify-between gap-6 min-h-[136px]">
      {/* Exact folded royal-blue / indigo / purple textile banner background */}
      <img
        src="/images/hero-banner.jpg"
        alt=""
        className="pointer-events-none absolute inset-0 w-full h-full object-cover object-center"
      />
      {/* Subtle left-side scrim ensuring crisp contrast without washing out the fabric folds */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            'linear-gradient(90deg, rgba(25,24,68,0.88) 0%, rgba(28,27,76,0.58) 38%, rgba(28,27,76,0.08) 70%, rgba(28,27,76,0.0) 100%)'
        }}
      />

      {/* Left Title & Two-Line Subtitle matching reference banner */}
      <div className="relative z-10 max-w-xl">
        <h1 className="text-2xl sm:text-[30px] font-bold tracking-tight leading-tight">
          Welcome to <span className="text-[#9265F8]">PrintTrace AI</span>
        </h1>
        <p className="text-[14px] sm:text-[15.5px] text-slate-100/95 mt-1.5 leading-snug font-normal">
          AI-Powered Root Cause Investigation
          <br />
          for Textile Printing Failures
        </p>
      </div>

      {/* Right T-shirt & Magnifying Glass Scanner Icon inside Corner Brackets */}
      <div className="relative z-10 hidden md:flex items-center justify-center shrink-0 pr-1">
        <div className="relative w-32 h-24 flex items-center justify-center">
          {/* Crisp rounded-corner viewfinder brackets */}
          <span className="absolute top-0 left-0 w-4 h-4 border-t-[2.5px] border-l-[2.5px] border-white/90 rounded-tl-md" />
          <span className="absolute top-0 right-0 w-4 h-4 border-t-[2.5px] border-r-[2.5px] border-white/90 rounded-tr-md" />
          <span className="absolute bottom-0 left-0 w-4 h-4 border-b-[2.5px] border-l-[2.5px] border-white/90 rounded-bl-md" />
          <span className="absolute bottom-0 right-0 w-4 h-4 border-b-[2.5px] border-r-[2.5px] border-white/90 rounded-br-md" />

          <svg width="86" height="72" viewBox="0 0 86 72" fill="none" xmlns="http://www.w3.org/2000/svg">
            {/* T-shirt outline with collar curve and sleeve fold */}
            <path
              d="M27 11L14 19L7 14L13 30H22V57H48"
              stroke="white"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <path
              d="M27 11C31 17 39 17 44 11L57 19L64 14L58 30H49"
              stroke="white"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <path
              d="M29.5 11.5C32.5 16.5 38.5 16.5 41.5 11.5"
              stroke="white"
              strokeWidth="2.4"
              strokeLinecap="round"
            />
            <path
              d="M36 33C38.5 30 42.5 28 47 28"
              stroke="white"
              strokeWidth="2.4"
              strokeLinecap="round"
            />
            {/* Magnifying glass */}
            <circle cx="52" cy="43" r="14" stroke="white" strokeWidth="3.2" fill="#23205C" fillOpacity="0.65" />
            <path d="M62 53L72 63" stroke="white" strokeWidth="4" strokeLinecap="round" />
          </svg>
        </div>
      </div>
    </div>
  );
}

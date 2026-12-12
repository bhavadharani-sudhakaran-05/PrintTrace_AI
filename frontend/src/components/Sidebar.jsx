import React from 'react';
import {
  Home,
  PlusSquare,
  FolderKanban,
  BarChart3,
  Settings,
  LogOut
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: Home },
  { id: 'new-analysis', label: 'New Analysis', icon: PlusSquare },
  { id: 'history', label: 'History', icon: FolderKanban },
  { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  { id: 'settings', label: 'Settings', icon: Settings }
];

export default function Sidebar({ activeTab, onSelectTab, onResetDemo }) {
  return (
    <aside className="bg-[#1B1941] w-64 shrink-0 text-white flex flex-col justify-between min-h-screen relative overflow-hidden select-none">
      {/* Photorealistic rolled textile fabrics background at bottom matching reference */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-[340px] z-0">
        <img
          src="/images/sidebar-fabrics.jpg"
          alt=""
          className="w-full h-full object-cover object-bottom opacity-95"
        />
        {/* Smooth vertical fade into solid #1B1941 above and subtle bottom scrim for footer readability */}
        <div
          className="absolute inset-0"
          style={{
            background:
              'linear-gradient(180deg, #1B1941 0%, rgba(27,25,65,0.85) 28%, rgba(27,25,65,0.18) 65%, rgba(15,13,38,0.68) 100%)'
          }}
        />
      </div>

      <div className="relative z-10 p-5">
        {/* Brand Logo matching mockup */}
        <div
          onClick={() => onSelectTab('dashboard')}
          className="flex flex-col items-center text-center pt-2 pb-7 cursor-pointer group"
        >
          <div className="mb-2.5 flex items-center justify-center">
            <svg width="52" height="46" viewBox="0 0 56 48" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path
                d="M17 7L10 13L5 10L9 21H14V40H35"
                stroke="#E2E8F0"
                strokeWidth="2.4"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M17 7C19.5 10.5 24 11.5 28 7L35 13L40 10L36 21H31"
                stroke="#E2E8F0"
                strokeWidth="2.4"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <circle cx="31" cy="27" r="9" stroke="#A78BFA" strokeWidth="2.5" fill="#1B1941" />
              <path d="M27.5 27H34.5M31 23.5V30.5" stroke="#C4B5FD" strokeWidth="1.6" strokeLinecap="round" />
              <path d="M37.5 33.5L45 41" stroke="#A78BFA" strokeWidth="3" strokeLinecap="round" />
            </svg>
          </div>
          <div className="text-xl font-bold tracking-tight leading-none">
            <span className="text-white">PrintTrace </span>
            <span className="text-[#9D7BFF]">AI</span>
          </div>
          <p className="text-[11px] text-slate-300/80 mt-1.5 tracking-wide">
            Detect • Investigate • Improve
          </p>
        </div>

        {/* Navigation Links */}
        <nav className="space-y-1.5 mt-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelectTab(item.id)}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-gradient-to-r from-[#6B3CE9] to-[#7D4DF3] text-white shadow-lg shadow-purple-900/40'
                    : 'text-slate-200 hover:bg-white/10 hover:text-white'
                }`}
              >
                <Icon className="w-[18px] h-[18px] shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}

          <button
            onClick={onResetDemo}
            className="w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium text-slate-200 hover:bg-white/10 hover:text-white transition-all mt-2"
            title="Switch session / return to Dashboard"
          >
            <LogOut className="w-[18px] h-[18px] shrink-0" />
            <span>Logout</span>
          </button>
        </nav>
      </div>

      {/* Footer over bottom fabric rolls */}
      <div className="relative z-10 px-5 pb-5 pt-4 text-[11px] text-slate-100/90 leading-relaxed drop-shadow">
        <div className="font-semibold text-white">© 2025 PrintTrace AI</div>
        <div className="text-slate-200/90">Smarter Quality. Better Prints.</div>
      </div>
    </aside>
  );
}

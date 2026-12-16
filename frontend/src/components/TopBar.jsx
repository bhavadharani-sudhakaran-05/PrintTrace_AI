import React, { useState } from 'react';
import { Search, Bell, ChevronDown, AlertTriangle, CheckCircle2 } from 'lucide-react';

export default function TopBar({
  searchQuery,
  onSearchChange,
  onSearchSubmit,
  notifications = [],
  operatorName = 'Bhavadharani',
  avatarUrl = '',
  onInspectNotification
}) {
  const [notifOpen, setNotifOpen] = useState(false);

  const initial = (operatorName || 'B').trim().charAt(0).toUpperCase();

  return (
    <header className="h-16 bg-white/90 backdrop-blur border-b border-slate-200/80 px-6 flex items-center justify-between sticky top-0 z-30">
      {/* Search input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onSearchSubmit?.();
        }}
        className="relative w-full max-w-md"
      >
        <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search records..."
          className="w-full pl-10 pr-4 py-2 text-sm bg-[#F5F6FB] border border-slate-200/80 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30 focus:border-purple-400 transition"
        />
      </form>

      {/* Right utilities */}
      <div className="flex items-center gap-5">
        {/* Notifications */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setNotifOpen((prev) => !prev)}
            className="relative p-2 rounded-xl hover:bg-slate-100 text-slate-600 transition"
            aria-label="Notifications"
          >
            <Bell className="w-5 h-5" />
            {notifications.length > 0 && (
              <span className="absolute top-1 right-1 min-w-[17px] h-[17px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center">
                {notifications.length}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="absolute right-0 mt-2 w-80 bg-white rounded-2xl shadow-xl border border-slate-200 p-3 z-50">
              <div className="flex items-center justify-between px-2 pb-2 border-b border-slate-100">
                <span className="text-xs font-semibold text-slate-700">Open Defect Alerts</span>
                <span className="text-[11px] text-purple-600 font-medium">
                  {notifications.length} active
                </span>
              </div>
              <div className="max-h-64 overflow-y-auto divide-y divide-slate-100 mt-1">
                {notifications.length === 0 ? (
                  <div className="py-6 text-center text-xs text-slate-400 flex flex-col items-center gap-1.5">
                    <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                    All defects resolved
                  </div>
                ) : (
                  notifications.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        onInspectNotification?.(item.id);
                      }}
                      className="w-full text-left px-2 py-2.5 hover:bg-slate-50 rounded-lg flex items-start gap-2.5 transition"
                    >
                      <AlertTriangle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
                      <div>
                        <div className="text-xs font-semibold text-slate-800">
                          {item.defect_type} — {item.batch_code}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          Severity: {item.severity} • Click to inspect RCA
                        </div>
                      </div>
                    </button>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* User profile */}
        <div className="flex items-center gap-2.5 cursor-pointer pl-1">
          {avatarUrl ? (
            <img
              src={avatarUrl}
              alt={operatorName}
              className="w-8 h-8 rounded-full object-cover shadow-sm border border-purple-200"
            />
          ) : (
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-[#7344EC] to-[#5A32D6] text-white text-sm font-semibold flex items-center justify-center shadow-sm">
              {initial}
            </div>
          )}
          <span className="text-sm font-medium text-slate-700 hidden sm:inline">
            {operatorName}
          </span>
          <ChevronDown className="w-4 h-4 text-slate-400 hidden sm:inline" />
        </div>
      </div>
    </header>
  );
}

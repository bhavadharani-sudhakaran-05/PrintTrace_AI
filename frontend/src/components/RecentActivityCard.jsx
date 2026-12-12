import React from 'react';
import { Zap, CheckCircle2, Info, ArrowRight } from 'lucide-react';

function timeAgo(iso) {
  if (!iso) return 'just now';
  const diffSec = Math.max(1, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
  if (diffSec < 60) return 'just now';
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins} ${mins === 1 ? 'min' : 'mins'} ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs} ${hrs === 1 ? 'hr' : 'hrs'} ago`;
  const days = Math.floor(hrs / 24);
  return `${days}d ago`;
}

export default function RecentActivityCard({ activities = [], onViewAll }) {
  return (
    <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-purple-50 text-brand-purple flex items-center justify-center">
            <Zap className="w-4 h-4" />
          </div>
          <h2 className="text-[15px] font-semibold text-slate-800">Recent Activity</h2>
        </div>

        <button
          type="button"
          onClick={onViewAll}
          className="text-xs font-semibold text-brand-purple hover:text-brand-indigo flex items-center gap-1 transition"
        >
          <span>View All</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="space-y-2.5">
        {activities.slice(0, 3).map((item) => {
          const isRootCause = item.event_type === 'root_cause';
          return (
            <div key={item.id} className="flex items-center justify-between gap-3 text-xs">
              <div className="flex items-center gap-2 min-w-0">
                {isRootCause ? (
                  <Info className="w-4 h-4 text-sky-500 shrink-0" />
                ) : (
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                )}
                <span className="text-slate-700 truncate font-medium">{item.message}</span>
              </div>
              <span className="text-[11px] text-slate-400 shrink-0">{timeAgo(item.created_at)}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

import React from 'react';
import { History, Shirt, AlertTriangle, CheckCircle2, ArrowDown } from 'lucide-react';

export default function HistoricalInsightsCard({ kpis }) {
  const totalBatches = kpis?.totalBatches ?? 120;
  const defectRate = kpis?.defectRate ?? 8.3;
  const qualityScore = kpis?.qualityScore ?? 91.7;

  return (
    <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5">
      <div className="flex items-center gap-2.5 mb-3.5">
        <div className="w-7 h-7 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
          <History className="w-4 h-4" />
        </div>
        <h2 className="text-[15px] font-semibold text-slate-800">Historical Insights</h2>
      </div>

      <div className="grid grid-cols-3 divide-x divide-slate-100 text-center">
        {/* Total Batches */}
        <div className="px-2 flex flex-col items-center">
          <div className="w-8 h-8 rounded-xl bg-purple-50 text-[#7344EC] flex items-center justify-center mb-1.5">
            <Shirt className="w-4 h-4" />
          </div>
          <div className="text-[11px] text-slate-500 font-medium">Total Batches</div>
          <div className="text-xl font-bold text-slate-800 mt-0.5">{totalBatches}</div>
        </div>

        {/* Defect Rate */}
        <div className="px-2 flex flex-col items-center">
          <div className="w-8 h-8 rounded-xl bg-rose-50 text-[#D9303E] flex items-center justify-center mb-1.5">
            <AlertTriangle className="w-4 h-4" />
          </div>
          <div className="text-[11px] text-slate-500 font-medium">Defect Rate</div>
          <div className="text-xl font-bold text-slate-800 mt-0.5 flex items-center gap-0.5">
            <span>{defectRate}%</span>
            <ArrowDown className="w-3.5 h-3.5 text-emerald-600" />
          </div>
        </div>

        {/* Quality Score */}
        <div className="px-2 flex flex-col items-center">
          <div className="w-8 h-8 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center mb-1.5">
            <CheckCircle2 className="w-4 h-4" />
          </div>
          <div className="text-[11px] text-slate-500 font-medium">Quality Score</div>
          <div className="text-xl font-bold text-slate-800 mt-0.5">{qualityScore}%</div>
        </div>
      </div>
    </div>
  );
}

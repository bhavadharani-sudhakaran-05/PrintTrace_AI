import React from 'react';
import {
  Database,
  Droplet,
  Grid,
  Thermometer,
  Clock,
  Gauge,
  ArrowRight
} from 'lucide-react';

export default function ProductionDetailsCard({ inspection, onViewDetails }) {
  const details = [
    {
      icon: Droplet,
      color: 'text-indigo-600',
      label: 'Ink Type',
      value: inspection?.ink_type || 'Reactive Ink'
    },
    {
      icon: Grid,
      color: 'text-purple-600',
      label: 'Fabric Type',
      value: inspection?.fabric_type || 'Cotton'
    },
    {
      icon: Thermometer,
      color: 'text-rose-500',
      label: 'Temperature',
      value: `${inspection?.temperature_c ?? 160} °C`
    },
    {
      icon: Clock,
      color: 'text-sky-600',
      label: 'Curing Time',
      value: `${inspection?.curing_time_sec ?? 60} sec`
    },
    {
      icon: Gauge,
      color: 'text-slate-600',
      label: 'Printing Pressure',
      value: `${inspection?.printing_pressure_bar ?? 2.5} bar`
    }
  ];

  return (
    <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5 flex flex-col justify-between">
      <div>
        <div className="flex items-center gap-2.5 mb-4">
          <div className="w-7 h-7 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
            <Database className="w-4 h-4" />
          </div>
          <h2 className="text-[15px] font-semibold text-slate-800">Production Details</h2>
        </div>

        <div className="divide-y divide-slate-100">
          {details.map((row) => {
            const Icon = row.icon;
            return (
              <div key={row.label} className="py-2.5 flex items-center justify-between text-xs">
                <div className="flex items-center gap-2.5 text-slate-600">
                  <Icon className={`w-4 h-4 ${row.color}`} />
                  <span>{row.label}</span>
                </div>
                <span className="font-semibold text-slate-800">{row.value}</span>
              </div>
            );
          })}
        </div>
      </div>

      <button
        type="button"
        onClick={() => inspection && onViewDetails(inspection)}
        className="mt-4 w-full py-2 px-4 rounded-xl border border-slate-200 hover:border-purple-300 hover:bg-purple-50/40 text-xs font-semibold text-brand-purple flex items-center justify-center gap-1.5 transition"
      >
        <span>View Details</span>
        <ArrowRight className="w-3.5 h-3.5" />
      </button>
    </div>
  );
}

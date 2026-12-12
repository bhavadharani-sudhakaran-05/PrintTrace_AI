import React, { useEffect, useState } from 'react';
import {
  Chart as ChartJS,
  ArcElement,
  BarElement,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Legend
} from 'chart.js';
import { Doughnut, Bar, Line } from 'react-chartjs-2';
import { api } from '../api/client';
import { Repeat, TrendingUp, PieChart, Layers } from 'lucide-react';

ChartJS.register(
  ArcElement,
  BarElement,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Legend
);

export default function AnalyticsPage() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.getAnalytics().then(setData).catch(console.error);
  }, []);

  if (!data) {
    return <div className="py-16 text-center text-sm text-slate-400">Loading quality analytics...</div>;
  }

  const distChart = {
    labels: data.defectDistribution.map((d) => d.type),
    datasets: [
      {
        data: data.defectDistribution.map((d) => d.count),
        backgroundColor: ['#7344EC', '#EC4899', '#F59E0B', '#0EA5E9', '#10B981'],
        borderWidth: 0
      }
    ]
  };

  const causeChart = {
    labels: data.rootCauseFrequency.map((r) => r.cause),
    datasets: [
      {
        label: 'Defect Occurrences',
        data: data.rootCauseFrequency.map((r) => r.count),
        backgroundColor: '#7344EC',
        borderRadius: 6
      }
    ]
  };

  const inkChart = {
    labels: data.inkPerformance.map((i) => i.label),
    datasets: [
      {
        label: 'Total Batches',
        data: data.inkPerformance.map((i) => i.total),
        backgroundColor: '#CBD5E1',
        borderRadius: 6
      },
      {
        label: 'Defective Batches',
        data: data.inkPerformance.map((i) => i.defects),
        backgroundColor: '#EF4444',
        borderRadius: 6
      }
    ]
  };

  const trendChart = {
    labels: data.weeklyQualityTrend.map((w) => w.day),
    datasets: [
      {
        label: 'Quality %',
        data: data.weeklyQualityTrend.map((w) => w.qualityPct),
        borderColor: '#22A06B',
        backgroundColor: 'rgba(34, 160, 107, 0.15)',
        tension: 0.35,
        fill: true
      },
      {
        label: 'Defects',
        data: data.weeklyQualityTrend.map((w) => w.defects),
        borderColor: '#7344EC',
        tension: 0.35
      }
    ]
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-800">Quality Intelligence Dashboard</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Defect breakdown, root cause correlations, ink &amp; substrate performance, and recurring failure patterns
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-800 mb-3">
            <PieChart className="w-4 h-4 text-brand-purple" />
            Defect Distribution by Type
          </div>
          <div className="h-64 flex items-center justify-center">
            <Doughnut
              data={distChart}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'right' } }
              }}
            />
          </div>
        </div>

        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-800 mb-3">
            <TrendingUp className="w-4 h-4 text-emerald-600" />
            7-Day Quality &amp; Defect Trend
          </div>
          <div className="h-64">
            <Line
              data={trendChart}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { min: 0, max: 100 } }
              }}
            />
          </div>
        </div>

        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-800 mb-3">
            <Layers className="w-4 h-4 text-amber-600" />
            Top Identified Root Causes
          </div>
          <div className="h-64">
            <Bar
              data={causeChart}
              options={{
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } }
              }}
            />
          </div>
        </div>

        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-800 mb-3">
            <Layers className="w-4 h-4 text-indigo-600" />
            Batches vs Defects by Ink Type
          </div>
          <div className="h-64">
            <Bar
              data={inkChart}
              options={{
                responsive: true,
                maintainAspectRatio: false
              }}
            />
          </div>
        </div>
      </div>

      {/* Recurring Failure Patterns */}
      <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-800 mb-3">
          <Repeat className="w-4 h-4 text-rose-600" />
          Recurring Production Failure Patterns
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-100 text-[11px] text-slate-500 uppercase">
                <th className="py-2.5 px-3">Defect</th>
                <th className="py-2.5 px-3">Ink Type</th>
                <th className="py-2.5 px-3">Fabric Type</th>
                <th className="py-2.5 px-3">Occurrences</th>
                <th className="py-2.5 px-3">Avg Temp / Curing / Pressure</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.recurringPatterns.map((p, idx) => (
                <tr key={idx}>
                  <td className="py-2.5 px-3 font-semibold text-rose-700">{p.defect_type}</td>
                  <td className="py-2.5 px-3 text-slate-700">{p.ink_type}</td>
                  <td className="py-2.5 px-3 text-slate-700">{p.fabric_type}</td>
                  <td className="py-2.5 px-3 font-bold text-slate-800">{p.occurrences}</td>
                  <td className="py-2.5 px-3 text-slate-600">
                    {p.avg_temp_c} °C • {p.avg_curing_sec} sec • {p.avg_pressure_bar} bar
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

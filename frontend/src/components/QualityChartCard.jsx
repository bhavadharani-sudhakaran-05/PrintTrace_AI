import React from 'react';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
} from 'chart.js';
import { Line } from 'react-chartjs-2';
import { TrendingUp } from 'lucide-react';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

export default function QualityChartCard({ weeklyTrend = [] }) {
  const labels = weeklyTrend.length
    ? weeklyTrend.map((d) => d.day)
    : ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

  const defectsData = weeklyTrend.length
    ? weeklyTrend.map((d) => d.defects)
    : [1, 2, 2, 1, 1, 2, 1];

  const qualityData = weeklyTrend.length
    ? weeklyTrend.map((d) => d.qualityPct)
    : [88, 86, 89, 85, 87, 89, 91];

  const data = {
    labels,
    datasets: [
      {
        label: 'Defects',
        data: defectsData,
        borderColor: '#7344EC',
        backgroundColor: 'rgba(115, 68, 236, 0.12)',
        tension: 0.35,
        pointRadius: 3.5,
        pointBackgroundColor: '#7344EC',
        borderWidth: 2.2
      },
      {
        label: 'Quality %',
        data: qualityData,
        borderColor: '#22A06B',
        backgroundColor: 'rgba(34, 160, 107, 0.10)',
        tension: 0.35,
        pointRadius: 3.5,
        pointBackgroundColor: '#22A06B',
        borderWidth: 2.2
      }
    ]
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: {
      mode: 'index',
      intersect: false
    },
    plugins: {
      legend: {
        position: 'top',
        align: 'center',
        labels: {
          usePointStyle: true,
          pointStyle: 'circle',
          boxWidth: 7,
          boxHeight: 7,
          padding: 16,
          font: { size: 11, weight: '500', family: 'Inter' }
        }
      },
      tooltip: {
        backgroundColor: '#1B193F',
        titleFont: { size: 12, family: 'Inter' },
        bodyFont: { size: 11, family: 'Inter' },
        padding: 10,
        cornerRadius: 8
      }
    },
    scales: {
      x: {
        grid: { color: 'rgba(148, 163, 184, 0.14)' },
        ticks: { font: { size: 11 }, color: '#64748B' }
      },
      y: {
        min: 0,
        max: 100,
        grid: { color: 'rgba(148, 163, 184, 0.18)' },
        ticks: { stepSize: 20, font: { size: 11 }, color: '#64748B' }
      }
    }
  };

  return (
    <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5 flex flex-col">
      <div className="flex items-center gap-2.5 mb-2">
        <div className="w-7 h-7 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
          <TrendingUp className="w-4 h-4" />
        </div>
        <h2 className="text-[15px] font-semibold text-slate-800">Quality Dashboard</h2>
      </div>

      <div className="flex-1 min-h-[210px] mt-1">
        <Line data={data} options={options} />
      </div>
    </div>
  );
}

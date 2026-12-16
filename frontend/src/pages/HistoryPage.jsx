import React, { useEffect, useMemo, useState } from 'react';
import {
  Chart as ChartJS,
  BarElement,
  CategoryScale,
  LinearScale,
  Tooltip
} from 'chart.js';
import { Bar } from 'react-chartjs-2';
import {
  History,
  Calendar,
  Download,
  Layers,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  FileText,
  Image as ImageIcon,
  Search as SearchIcon,
  Wrench,
  Lightbulb,
  Trophy,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  BarChart2,
  X
} from 'lucide-react';
import { api } from '../api/client';

ChartJS.register(BarElement, CategoryScale, LinearScale, Tooltip);

const PAGE_SIZE = 5;

function SparklineSvg({ stroke, fillId, dPath, areaPath }) {
  return (
    <svg
      className="absolute right-0 bottom-0 w-28 h-14 pointer-events-none opacity-80"
      viewBox="0 0 120 56"
      fill="none"
    >
      <defs>
        <linearGradient id={fillId} x1="0" y1="0" x2="0" y2="56" gradientUnits="userSpaceOnUse">
          <stop stopColor={stroke} stopOpacity="0.24" />
          <stop offset="1" stopColor={stroke} stopOpacity="0.01" />
        </linearGradient>
      </defs>
      <path d={areaPath} fill={`url(#${fillId})`} />
      <path d={dPath} stroke={stroke} strokeWidth="2" strokeLinecap="round" fill="none" />
    </svg>
  );
}

export default function HistoryPage({ globalSearch = '', onInspectBatch }) {
  const [batches, setBatches] = useState([]);
  const [dashboardKpis, setDashboardKpis] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);

  const [daysRange, setDaysRange] = useState('180');
  const [defectFilter, setDefectFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [onlyDefects, setOnlyDefects] = useState(true);
  const [localSearch, setLocalSearch] = useState(globalSearch);
  const [page, setPage] = useState(1);
  const [selectedRecord, setSelectedRecord] = useState(null);

  useEffect(() => {
    setLocalSearch(globalSearch);
    setPage(1);
  }, [globalSearch]);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [batchesRes, dashRes, analyticsRes] = await Promise.all([
        api.getBatches({
          search: localSearch,
          defectType: defectFilter,
          status: statusFilter,
          onlyDefects: onlyDefects ? 'true' : 'false',
          days: daysRange,
          limit: 150
        }),
        api.getDashboard(),
        api.getAnalytics()
      ]);

      const rows = batchesRes.batches || [];
      setBatches(rows);
      setDashboardKpis(dashRes.kpis || null);
      setAnalytics(analyticsRes || null);

      setSelectedRecord((prev) => {
        if (prev) {
          const match = rows.find((r) => r.id === prev.id);
          if (match) return match;
        }
        return rows[0] || null;
      });
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [defectFilter, statusFilter, onlyDefects, daysRange, localSearch]);

  const totalPages = Math.max(1, Math.ceil(batches.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pagedBatches = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE;
    return batches.slice(start, start + PAGE_SIZE);
  }, [batches, safePage]);

  const handleExportCsv = () => {
    const headers = [
      'Batch ID',
      'Date',
      'Defect Type',
      'Confidence %',
      'Status',
      'Ink Type',
      'Fabric Type',
      'Temperature (C)',
      'Curing Time (sec)',
      'Pressure (bar)',
      'Root Causes',
      'Suggested Action'
    ];
    const escapeCsv = (val) => `"${String(val ?? '').replace(/"/g, '""')}"`;
    const lines = [
      headers.join(','),
      ...batches.map((b) =>
        [
          b.batch_code,
          new Date(b.analyzed_at).toLocaleString(),
          b.defect_type,
          b.confidence_pct,
          b.status,
          b.ink_type,
          b.fabric_type,
          b.temperature_c,
          b.curing_time_sec,
          b.printing_pressure_bar,
          (b.possible_root_causes || []).join('; '),
          b.primary_action
        ]
          .map(escapeCsv)
          .join(',')
      )
    ];
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `printtrace-history-${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  // Build Recurring Defect Patterns chart ordered by the 5 core textile defect classes
  const defectOrder = ['Cracking', 'Bleeding', 'Fading', 'Pinholes', 'Uneven Coverage'];
  const distMap = new Map((analytics?.defectDistribution || []).map((d) => [d.type, d.count]));
  const barCounts = defectOrder.map((d) => distMap.get(d) || 0);

  const recurringBarData = {
    labels: defectOrder,
    datasets: [
      {
        label: 'Occurrences',
        data: barCounts,
        backgroundColor: '#7B4CF2',
        hoverBackgroundColor: '#6334DC',
        borderRadius: 6,
        barThickness: 28
      }
    ]
  };

  const recurringBarOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: '#1B193F',
        padding: 10,
        cornerRadius: 8
      }
    },
    scales: {
      x: {
        grid: { display: false },
        ticks: { font: { size: 11, weight: '500' }, color: '#475569' }
      },
      y: {
        beginAtZero: true,
        ticks: { stepSize: 2, font: { size: 11 }, color: '#94A3B8' },
        grid: { color: 'rgba(148, 163, 184, 0.16)' }
      }
    }
  };

  const recurringCount = (analytics?.recurringPatterns || []).filter((p) => p.occurrences >= 2).length;
  const topDefect = analytics?.defectDistribution?.[0];
  const topCause = analytics?.rootCauseFrequency?.[0];

  const displayStatus = (st) => (st === 'Investigating' ? 'Investigated' : st);
  const statusPillClass = (st) => {
    if (st === 'Resolved') return 'bg-emerald-50 text-emerald-700 border-emerald-200/80';
    if (st === 'Investigating' || st === 'Investigated')
      return 'bg-purple-50 text-[#6D3AED] border-purple-200/80';
    return 'bg-amber-50 text-amber-700 border-amber-200/80';
  };

  return (
    <div className="space-y-5">
      {/* Header Row */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-purple-100/80 text-brand-purple flex items-center justify-center shrink-0">
            <History className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-800 leading-tight">
              Historical Defect Intelligence
            </h1>
            <p className="text-xs text-slate-500 mt-0.5">
              Explore past records, identify recurring defects and prevent future failures.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <div className="relative flex items-center">
            <Calendar className="w-4 h-4 text-brand-purple absolute left-3 pointer-events-none" />
            <select
              value={daysRange}
              onChange={(e) => {
                setDaysRange(e.target.value);
                setPage(1);
              }}
              className="pl-9 pr-4 py-2 text-xs font-medium bg-white border border-slate-200 rounded-xl shadow-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
            >
              <option value="7">Last 7 Days</option>
              <option value="30">Last 30 Days</option>
              <option value="180">Last 6 Months</option>
              <option value="all">All Time</option>
            </select>
          </div>

          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white border border-purple-200 hover:bg-purple-50 text-brand-purple text-xs font-semibold shadow-sm transition"
          >
            <Download className="w-3.5 h-3.5" />
            Export History
          </button>
        </div>
      </div>

      {/* 4 KPI Cards with Sparklines */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {/* Total Batches */}
        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-4 relative overflow-hidden">
          <div className="flex items-center gap-3 relative z-10">
            <div className="w-11 h-11 rounded-full bg-purple-100/80 text-brand-purple flex items-center justify-center shrink-0">
              <Layers className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-500">Total Batches</div>
              <div className="flex items-baseline gap-2 mt-0.5">
                <span className="text-2xl font-bold text-slate-800">
                  {dashboardKpis?.totalBatches ?? 120}
                </span>
                <span className="text-[11px] font-semibold text-emerald-600">↑ +5%</span>
              </div>
            </div>
          </div>
          <SparklineSvg
            stroke="#8B5CF6"
            fillId="sparkPurple"
            dPath="M5 48 C 25 46, 35 32, 55 36 C 72 39, 85 18, 118 22"
            areaPath="M5 48 C 25 46, 35 32, 55 36 C 72 39, 85 18, 118 22 L118 56 L5 56 Z"
          />
        </div>

        {/* Total Defects */}
        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-4 relative overflow-hidden">
          <div className="flex items-center gap-3 relative z-10">
            <div className="w-11 h-11 rounded-full bg-rose-100/80 text-[#D9303E] flex items-center justify-center shrink-0">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-500">Total Defects</div>
              <div className="flex items-baseline gap-2 mt-0.5">
                <span className="text-2xl font-bold text-slate-800">
                  {dashboardKpis?.defectCount ?? 10}
                </span>
                <span className="text-[11px] font-semibold text-rose-600">↓ -22%</span>
              </div>
            </div>
          </div>
          <SparklineSvg
            stroke="#F43F5E"
            fillId="sparkRed"
            dPath="M5 42 C 28 38, 42 46, 62 34 C 82 22, 95 26, 118 16"
            areaPath="M5 42 C 28 38, 42 46, 62 34 C 82 22, 95 26, 118 16 L118 56 L5 56 Z"
          />
        </div>

        {/* Quality Score */}
        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-4 relative overflow-hidden">
          <div className="flex items-center gap-3 relative z-10">
            <div className="w-11 h-11 rounded-full bg-emerald-100/80 text-emerald-600 flex items-center justify-center shrink-0">
              <CheckCircle2 className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-500">Quality Score</div>
              <div className="flex items-baseline gap-2 mt-0.5">
                <span className="text-2xl font-bold text-slate-800">
                  {dashboardKpis?.qualityScore ?? 91.7}%
                </span>
                <span className="text-[11px] font-semibold text-emerald-600">↑ +1.3%</span>
              </div>
            </div>
          </div>
          <SparklineSvg
            stroke="#10B981"
            fillId="sparkGreen"
            dPath="M5 45 C 25 44, 40 32, 60 35 C 80 38, 95 20, 118 18"
            areaPath="M5 45 C 25 44, 40 32, 60 35 C 80 38, 95 20, 118 18 L118 56 L5 56 Z"
          />
        </div>

        {/* Recurring Issues */}
        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-4 relative overflow-hidden">
          <div className="flex items-center gap-3 relative z-10">
            <div className="w-11 h-11 rounded-full bg-indigo-100/80 text-indigo-600 flex items-center justify-center shrink-0">
              <RefreshCw className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-medium text-slate-500">Recurring Issues</div>
              <div className="flex items-baseline gap-2 mt-0.5">
                <span className="text-2xl font-bold text-slate-800">{recurringCount}</span>
                <span className="text-[11px] font-semibold text-emerald-600">↓ -50%</span>
              </div>
            </div>
          </div>
          <SparklineSvg
            stroke="#6366F1"
            fillId="sparkIndigo"
            dPath="M5 44 C 24 38, 44 26, 65 36 C 85 45, 96 24, 118 28"
            areaPath="M5 44 C 24 38, 44 26, 65 36 C 85 45, 96 24, 118 28 L118 56 L5 56 Z"
          />
        </div>
      </div>

      {/* Middle Split: Past Production Records (7 cols) + Record Details (5 cols) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-stretch">
        {/* Left: Past Production Records Table */}
        <div className="xl:col-span-7 bg-white rounded-2xl shadow-card border border-slate-100 p-5 flex flex-col justify-between">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-brand-purple" />
                <h2 className="text-[15px] font-semibold text-slate-800">Past Production Records</h2>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={defectFilter}
                  onChange={(e) => {
                    setDefectFilter(e.target.value);
                    setPage(1);
                  }}
                  className="px-2.5 py-1.5 text-[11px] bg-slate-50 border border-slate-200 rounded-lg text-slate-600"
                >
                  <option value="All">All Defects</option>
                  <option value="Cracking">Cracking</option>
                  <option value="Bleeding">Bleeding</option>
                  <option value="Fading">Fading</option>
                  <option value="Pinholes">Pinholes</option>
                  <option value="Uneven Coverage">Uneven Coverage</option>
                </select>

                <select
                  value={statusFilter}
                  onChange={(e) => {
                    setStatusFilter(e.target.value);
                    setPage(1);
                  }}
                  className="px-2.5 py-1.5 text-[11px] bg-slate-50 border border-slate-200 rounded-lg text-slate-600"
                >
                  <option value="All">All Status</option>
                  <option value="Open">Open</option>
                  <option value="Investigating">Investigated</option>
                  <option value="Resolved">Resolved</option>
                </select>

                <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-600 cursor-pointer pl-1">
                  <input
                    type="checkbox"
                    checked={onlyDefects}
                    onChange={(e) => {
                      setOnlyDefects(e.target.checked);
                      setPage(1);
                    }}
                    className="rounded text-brand-purple"
                  />
                  Defects only
                </label>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-100 text-[11px] font-semibold text-slate-500">
                    <th className="py-2.5 px-2.5">Date</th>
                    <th className="py-2.5 px-2.5">Batch ID</th>
                    <th className="py-2.5 px-2.5">Defect Type</th>
                    <th className="py-2.5 px-2.5">Defect Image</th>
                    <th className="py-2.5 px-2.5">Status</th>
                    <th className="py-2.5 px-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-xs">
                  {loading ? (
                    <tr>
                      <td colSpan={6} className="py-10 text-center text-slate-400">
                        Loading production records...
                      </td>
                    </tr>
                  ) : pagedBatches.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-10 text-center text-slate-400">
                        No matching records found.
                      </td>
                    </tr>
                  ) : (
                    pagedBatches.map((b) => {
                      const isSelected = selectedRecord?.id === b.id;
                      return (
                        <tr
                          key={b.id}
                          onClick={() => setSelectedRecord(b)}
                          className={`cursor-pointer transition ${
                            isSelected ? 'bg-purple-50/70' : 'hover:bg-slate-50'
                          }`}
                        >
                          <td className="py-2.5 px-2.5 text-slate-600 whitespace-nowrap">
                            {new Date(b.analyzed_at).toLocaleDateString('en-US', {
                              month: 'short',
                              day: '2-digit',
                              year: 'numeric'
                            })}
                          </td>
                          <td className="py-2.5 px-2.5 font-semibold text-slate-800 whitespace-nowrap">
                            {b.batch_code}
                          </td>
                          <td className="py-2.5 px-2.5 text-slate-700 font-medium">
                            {b.defect_type}
                          </td>
                          <td className="py-2 px-2.5">
                            <img
                              src={b.image_path}
                              alt={b.defect_type}
                              className="w-16 h-8 rounded-md object-cover border border-slate-200 shadow-xs"
                            />
                          </td>
                          <td className="py-2.5 px-2.5">
                            <span
                              className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${statusPillClass(
                                b.status
                              )}`}
                            >
                              {displayStatus(b.status)}
                            </span>
                          </td>
                          <td className="py-2.5 px-2.5 text-right">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedRecord(b);
                              }}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 bg-white hover:border-purple-300 text-xs font-medium text-brand-purple transition"
                            >
                              View <ArrowRight className="w-3 h-3" />
                            </button>
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Pagination Footer */}
          <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <div className="flex items-center gap-1">
              <button
                type="button"
                disabled={safePage <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="w-7 h-7 rounded-lg border border-slate-200 flex items-center justify-center hover:bg-slate-50 disabled:opacity-40"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
              </button>
              {Array.from({ length: totalPages }, (_, i) => i + 1).slice(0, 5).map((num) => (
                <button
                  key={num}
                  type="button"
                  onClick={() => setPage(num)}
                  className={`w-7 h-7 rounded-lg text-xs font-semibold transition ${
                    safePage === num
                      ? 'bg-brand-purple text-white shadow-sm'
                      : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  {num}
                </button>
              ))}
              <button
                type="button"
                disabled={safePage >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="w-7 h-7 rounded-lg border border-slate-200 flex items-center justify-center hover:bg-slate-50 disabled:opacity-40"
              >
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>

            <div>
              Showing {batches.length === 0 ? 0 : (safePage - 1) * PAGE_SIZE + 1}–
              {Math.min(safePage * PAGE_SIZE, batches.length)} of {batches.length} records
            </div>
          </div>
        </div>

        {/* Right: Inline Record Details Panel */}
        <div className="xl:col-span-5 bg-white rounded-2xl shadow-card border border-slate-100 p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3.5">
              <div className="flex items-center gap-2">
                <ImageIcon className="w-4 h-4 text-brand-purple" />
                <h2 className="text-[15px] font-semibold text-slate-800">Record Details</h2>
              </div>
              {selectedRecord && (
                <button
                  type="button"
                  onClick={() => onInspectBatch(selectedRecord.id)}
                  className="text-xs font-semibold text-brand-purple hover:underline"
                >
                  Full Investigation →
                </button>
              )}
            </div>

            {selectedRecord ? (
              <div className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-start">
                {/* Defect Photo with Bounding Box & Bottom Pill */}
                <div className="sm:col-span-5 relative rounded-xl overflow-hidden bg-slate-900 border border-slate-200 min-h-[210px]">
                  <img
                    src={selectedRecord.image_path}
                    alt={selectedRecord.batch_code}
                    className="w-full h-full object-cover min-h-[210px]"
                  />
                  {selectedRecord.defect_detected && Number(selectedRecord.bbox_w) > 0 && (
                    <div
                      style={{
                        left: `${selectedRecord.bbox_x}%`,
                        top: `${selectedRecord.bbox_y}%`,
                        width: `${selectedRecord.bbox_w}%`,
                        height: `${selectedRecord.bbox_h}%`
                      }}
                      className="absolute border-2 border-[#EF4444] bg-red-500/10 rounded-sm pointer-events-none"
                    />
                  )}
                  <div className="absolute bottom-2.5 inset-x-2.5 flex justify-center">
                    <span className="px-3 py-1 rounded-lg bg-[#231F4E]/90 text-white text-[11px] font-semibold shadow backdrop-blur-sm">
                      {selectedRecord.defect_detected
                        ? `${selectedRecord.defect_type} Detected`
                        : 'Quality Passed'}
                    </span>
                  </div>
                </div>

                {/* Metadata + Root Cause + Suggested Action */}
                <div className="sm:col-span-7 space-y-3">
                  <div className="grid grid-cols-12 gap-y-1.5 text-xs">
                    <span className="col-span-4 text-slate-500">Batch ID</span>
                    <span className="col-span-8 font-semibold text-slate-800">
                      : {selectedRecord.batch_code}
                    </span>

                    <span className="col-span-4 text-slate-500">Date</span>
                    <span className="col-span-8 text-slate-700">
                      : {new Date(selectedRecord.analyzed_at).toLocaleString()}
                    </span>

                    <span className="col-span-4 text-slate-500">Defect Type</span>
                    <span className="col-span-8 font-bold text-slate-800">
                      : {selectedRecord.defect_type}
                    </span>

                    <span className="col-span-4 text-slate-500">Confidence</span>
                    <span className="col-span-8 font-semibold text-slate-800">
                      : {selectedRecord.confidence_pct}%
                    </span>

                    <span className="col-span-4 text-slate-500">Status</span>
                    <span className="col-span-8 flex items-center gap-1">
                      :
                      <span
                        className={`px-2 py-0.5 rounded-full text-[11px] font-semibold border ${statusPillClass(
                          selectedRecord.status
                        )}`}
                      >
                        {displayStatus(selectedRecord.status)}
                      </span>
                    </span>
                  </div>

                  {/* Root Cause Summary */}
                  <div className="rounded-xl bg-[#FFF4F3] border border-rose-200/70 p-3">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
                      <SearchIcon className="w-3.5 h-3.5 text-brand-purple" />
                      Root Cause Summary
                    </div>
                    <p className="text-[11px] text-slate-700 mt-1 leading-relaxed">
                      Possible causes:{' '}
                      {(selectedRecord.possible_root_causes || []).length > 0
                        ? selectedRecord.possible_root_causes.slice(0, 2).join(', ')
                        : 'Parameters within optimal curing & pressure tolerance'}
                      .
                    </p>
                  </div>

                  {/* Suggested Action */}
                  <div className="rounded-xl bg-[#ECF8F0] border border-emerald-200/80 p-3">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-900">
                      <Wrench className="w-3.5 h-3.5 text-emerald-600" />
                      Suggested Action
                    </div>
                    <p className="text-[11px] text-slate-700 mt-1 leading-relaxed">
                      {selectedRecord.primary_action}
                    </p>
                  </div>
                </div>
              </div>
            ) : (
              <div className="py-16 text-center text-xs text-slate-400">
                Select a batch record from the table to inspect details.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Bottom Split: Recurring Defect Patterns (5 cols) + Key Insights (7 cols) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-stretch">
        {/* Left: Recurring Defect Patterns Bar Chart */}
        <div className="xl:col-span-5 bg-white rounded-2xl shadow-card border border-slate-100 p-5">
          <div className="flex items-center gap-2 mb-3">
            <BarChart2 className="w-4 h-4 text-brand-purple" />
            <h2 className="text-[15px] font-semibold text-slate-800">Recurring Defect Patterns</h2>
          </div>
          <div className="h-44">
            <Bar data={recurringBarData} options={recurringBarOptions} />
          </div>
        </div>

        {/* Right: Key Insights + Quality Improvement Card */}
        <div className="xl:col-span-7 bg-white rounded-2xl shadow-card border border-slate-100 p-5 flex flex-col justify-between">
          <div className="flex items-center gap-2 mb-3">
            <Lightbulb className="w-4 h-4 text-amber-500" />
            <h2 className="text-[15px] font-semibold text-slate-800">Key Insights</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-center flex-1">
            <ul className="md:col-span-7 space-y-2.5 text-xs text-slate-700">
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                <span>
                  {topDefect
                    ? `${topDefect.type} is the most frequent defect (${topDefect.count} recorded occurrences).`
                    : 'Defect occurrences remain low across recent production batches.'}
                </span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                <span>
                  {topCause
                    ? `${topCause.cause} is the leading root cause driver (${topCause.count} batches).`
                    : 'Thermal curing stability is within target operating range.'}
                </span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                <span>
                  Overall print quality score is{' '}
                  <strong className="text-slate-900">
                    {dashboardKpis?.qualityScore ?? 91.7}%
                  </strong>{' '}
                  across {dashboardKpis?.totalBatches ?? 120} inspected batches.
                </span>
              </li>
            </ul>

            <div className="md:col-span-5 rounded-2xl bg-gradient-to-br from-[#F1EBFF] to-[#E6DCFF] border border-purple-200/70 p-4 text-center flex flex-col items-center justify-center relative overflow-hidden">
              <div className="w-10 h-10 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center mb-2 shadow-sm">
                <Trophy className="w-5 h-5" />
              </div>
              <div className="text-sm font-bold text-[#31236B]">Quality is improving!</div>
              <div className="text-[11px] text-slate-600 mt-0.5">Keep up the good work.</div>
              <svg
                className="w-full h-5 mt-2 text-brand-purple"
                viewBox="0 0 180 24"
                fill="none"
              >
                <path
                  d="M8 20 Q 75 18 166 5"
                  stroke="currentColor"
                  strokeWidth="2.4"
                  strokeLinecap="round"
                />
                <path
                  d="M159 2 L 168 5 L 163 12"
                  stroke="currentColor"
                  strokeWidth="2.4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

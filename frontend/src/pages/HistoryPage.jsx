import React, { useEffect, useState } from 'react';
import { Search, Filter, Eye, Trash2, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { api } from '../api/client';

export default function HistoryPage({ globalSearch = '', onInspectBatch }) {
  const [batches, setBatches] = useState([]);
  const [loading, setLoading] = useState(true);
  const [defectFilter, setDefectFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');
  const [onlyDefects, setOnlyDefects] = useState(true);
  const [localSearch, setLocalSearch] = useState(globalSearch);

  useEffect(() => {
    setLocalSearch(globalSearch);
  }, [globalSearch]);

  const loadBatches = async () => {
    setLoading(true);
    try {
      const res = await api.getBatches({
        search: localSearch,
        defectType: defectFilter,
        status: statusFilter,
        onlyDefects: onlyDefects ? 'true' : 'false',
        limit: 100
      });
      setBatches(res.batches || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBatches();
  }, [defectFilter, statusFilter, onlyDefects, localSearch]);

  const handleDelete = async (id) => {
    if (!confirm('Delete this batch inspection record?')) return;
    await api.deleteBatch(id);
    loadBatches();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-800">Historical Defect Intelligence</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Compare production batches, trace recurring defects, and track corrective action resolution
          </p>
        </div>

        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 bg-white px-3.5 py-2 rounded-xl border border-slate-200 cursor-pointer shadow-sm">
          <input
            type="checkbox"
            checked={onlyDefects}
            onChange={(e) => setOnlyDefects(e.target.checked)}
            className="rounded text-brand-purple focus:ring-purple-500"
          />
          Show defective batches only
        </label>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={localSearch}
            onChange={(e) => setLocalSearch(e.target.value)}
            placeholder="Filter by batch code, ink, fabric, defect..."
            className="w-full pl-9 pr-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500/30"
          />
        </div>

        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4 text-slate-400" />
          <select
            value={defectFilter}
            onChange={(e) => setDefectFilter(e.target.value)}
            className="px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:outline-none"
          >
            <option value="All">All Defect Types</option>
            <option value="Cracking">Cracking</option>
            <option value="Bleeding">Bleeding</option>
            <option value="Fading">Fading</option>
            <option value="Pinholes">Pinholes</option>
            <option value="Uneven Coverage">Uneven Coverage</option>
            <option value="No Defect">No Defect</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:outline-none"
          >
            <option value="All">All Statuses</option>
            <option value="Open">Open</option>
            <option value="Investigating">Investigating</option>
            <option value="Resolved">Resolved</option>
          </select>
        </div>
      </div>

      {/* Records Table */}
      <div className="bg-white rounded-2xl shadow-card border border-slate-100 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50/80 border-b border-slate-100 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                <th className="py-3.5 px-4">Batch</th>
                <th className="py-3.5 px-4">Fabric &amp; Ink</th>
                <th className="py-3.5 px-4">Curing &amp; Pressure</th>
                <th className="py-3.5 px-4">Defect</th>
                <th className="py-3.5 px-4">Primary Corrective Action</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-slate-400">
                    Loading production records...
                  </td>
                </tr>
              ) : batches.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-slate-400">
                    No matching batch records found.
                  </td>
                </tr>
              ) : (
                batches.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-50/70 transition">
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2.5">
                        <img
                          src={b.image_path}
                          alt={b.batch_code}
                          className="w-10 h-10 rounded-lg object-cover border border-slate-200 shrink-0"
                        />
                        <div>
                          <div className="font-bold text-slate-800">{b.batch_code}</div>
                          <div className="text-[11px] text-slate-400">
                            {new Date(b.analyzed_at).toLocaleDateString()}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-800">{b.ink_type}</div>
                      <div className="text-[11px] text-slate-500">{b.fabric_type}</div>
                    </td>
                    <td className="py-3 px-4 text-slate-600">
                      {b.temperature_c} °C • {b.curing_time_sec}s • {b.printing_pressure_bar} bar
                    </td>
                    <td className="py-3 px-4">
                      {b.defect_detected ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-rose-50 text-rose-700 font-semibold text-[11px]">
                          <AlertTriangle className="w-3 h-3" />
                          {b.defect_type} ({b.confidence_pct}%)
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 font-semibold text-[11px]">
                          <CheckCircle2 className="w-3 h-3" />
                          No Defect
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 max-w-xs truncate text-slate-600" title={b.primary_action}>
                      {b.primary_action}
                    </td>
                    <td className="py-3 px-4">
                      <span
                        className={`px-2.5 py-1 rounded-full text-[11px] font-semibold ${
                          b.status === 'Resolved'
                            ? 'bg-emerald-100 text-emerald-700'
                            : b.status === 'Investigating'
                            ? 'bg-amber-100 text-amber-700'
                            : 'bg-rose-100 text-rose-700'
                        }`}
                      >
                        {b.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => onInspectBatch(b.id)}
                          className="p-1.5 rounded-lg bg-purple-50 text-brand-purple hover:bg-purple-100 transition"
                          title="Inspect Root Cause"
                        >
                          <Eye className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(b.id)}
                          className="p-1.5 rounded-lg bg-slate-100 text-slate-500 hover:bg-rose-50 hover:text-rose-600 transition"
                          title="Delete Record"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

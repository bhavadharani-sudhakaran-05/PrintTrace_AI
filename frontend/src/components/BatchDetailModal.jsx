import React, { useState } from 'react';
import {
  X,
  AlertCircle,
  CheckCircle2,
  Lightbulb,
  History,
  Cpu,
  Save
} from 'lucide-react';
import { api } from '../api/client';

export default function BatchDetailModal({ batch, onClose, onUpdated }) {
  const [status, setStatus] = useState(batch?.status || 'Open');
  const [notes, setNotes] = useState(batch?.engineer_notes || '');
  const [saving, setSaving] = useState(false);

  if (!batch) return null;

  const isDefect = Boolean(batch.defect_detected);
  const isUncertain = !isDefect && batch.defect_type === 'Uncertain';
  const factors = batch.root_cause_factors || [];
  const actions = batch.suggested_actions || [];
  const similar = batch.historical?.similarBatches || [];
  const cv = batch.cv_metrics || {};
  const secondaryDefects = Array.isArray(cv.secondaryDefects) ? cv.secondaryDefects : [];

  const handleSave = async () => {
    setSaving(true);
    try {
      await api.updateBatch(batch.id, { status, engineer_notes: notes });
      onUpdated?.();
      onClose();
    } catch (err) {
      alert(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/55 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 max-w-4xl w-full max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="sticky top-0 bg-white/95 backdrop-blur border-b border-slate-100 px-6 py-4 flex items-center justify-between z-10">
          <div>
            <div className="flex items-center gap-2.5">
              <h3 className="text-lg font-bold text-slate-800">
                Root Cause Investigation — {batch.batch_code}
              </h3>
              <span
                className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                  isDefect ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'
                }`}
              >
                {batch.defect_type} ({batch.confidence_pct}%)
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Operator: {batch.operator_name} • {new Date(batch.analyzed_at).toLocaleString()}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-xl hover:bg-slate-100 text-slate-500"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-6">
          {/* Image + Production Parameters */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
            <div className="md:col-span-5 relative rounded-xl overflow-hidden bg-slate-900 border border-slate-200 min-h-[210px]">
              <img src={batch.image_path} alt={batch.batch_code} className="w-full h-full object-cover" />
              {(isDefect || isUncertain) && Number(batch.bbox_w) > 0 && (
                <div
                  style={{
                    left: `${batch.bbox_x}%`,
                    top: `${batch.bbox_y}%`,
                    width: `${batch.bbox_w}%`,
                    height: `${batch.bbox_h}%`
                  }}
                  className={`absolute border-2 ${isUncertain ? 'border-amber-400 bg-amber-400/10' : 'border-red-500 bg-red-500/10'} rounded-sm`}
                />
              )}
              {isDefect &&
                secondaryDefects.map((sd, idx) =>
                  sd?.bbox?.w > 0 ? (
                    <div
                      key={`modal-sec-${idx}`}
                      style={{ left: `${sd.bbox.x}%`, top: `${sd.bbox.y}%`, width: `${sd.bbox.w}%`, height: `${sd.bbox.h}%` }}
                      className="absolute border-2 border-dashed border-amber-400 bg-amber-400/10 rounded-sm"
                    />
                  ) : null
                )}
              <span
                className={`absolute top-2.5 right-2.5 px-2.5 py-1 rounded text-xs font-semibold ${
                  isDefect ? 'bg-rose-600 text-white' : isUncertain ? 'bg-amber-500 text-white' : 'bg-emerald-600 text-white'
                }`}
              >
                {isDefect ? `${batch.severity} Severity` : isUncertain ? 'Manual Review' : 'Quality Passed'}
              </span>
            </div>

            <div className="md:col-span-7 grid grid-cols-2 sm:grid-cols-3 gap-2.5">
              {[
                ['Ink Type', batch.ink_type],
                ['Ink Viscosity', batch.ink_viscosity],
                ['Fabric Type', batch.fabric_type],
                ['Fabric GSM', `${batch.fabric_gsm} GSM`],
                ['Temperature', `${batch.temperature_c} °C`],
                ['Curing Time', `${batch.curing_time_sec} sec`],
                ['Printing Pressure', `${batch.printing_pressure_bar} bar`],
                ['Screen Mesh', `${batch.mesh_count} mesh`],
                ['Ambient Humidity', `${batch.ambient_humidity_pct}% RH`]
              ].map(([k, v]) => (
                <div key={k} className="bg-slate-50 rounded-xl p-3 border border-slate-100">
                  <div className="text-[11px] text-slate-500">{k}</div>
                  <div className="text-xs font-semibold text-slate-800 mt-0.5">{v}</div>
                </div>
              ))}
            </div>
          </div>

          {/* CV Vision Breakdown */}
          {Object.keys(cv).length > 0 && (
            <div className="bg-slate-50 rounded-xl p-4 border border-slate-200/70">
              <div className="flex items-center justify-between gap-2 text-xs font-semibold text-slate-700 mb-3 flex-wrap">
                <div className="flex items-center gap-2">
                  <Cpu className="w-4 h-4 text-brand-purple" />
                  <span>Non-ML Computer Vision Evidence Scores</span>
                </div>
                <span className="text-[11px] font-normal text-slate-500">
                  {cv.fallbackUsed
                    ? `Fallback Mode: ${cv.fallbackReason || 'FastAPI offline'}`
                    : 'Algorithmic signal scores (0–100), not calibrated ML probabilities'}
                </span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                {[
                  ['Cracking', cv.crackScore],
                  ['Bleeding', cv.bleedScore],
                  ['Fading', cv.fadeScore],
                  ['Pinholes', cv.pinholeScore],
                  ['Uneven', cv.unevenScore]
                ].map(([label, score]) => (
                  <div key={label} className="bg-white rounded-lg p-2.5 border border-slate-100">
                    <div className="flex justify-between text-[11px] font-medium text-slate-600">
                      <span>{label}</span>
                      <span className="font-bold text-slate-800">{score ?? 0}%</span>
                    </div>
                    <div className="h-1.5 bg-slate-100 rounded-full mt-1.5 overflow-hidden">
                      <div
                        className="h-full bg-brand-purple rounded-full"
                        style={{ width: `${Math.min(100, Number(score || 0))}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-3 pt-2.5 border-t border-slate-200/60 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-600">
                {cv.printedAreaPct !== null && cv.printedAreaPct !== undefined && (
                  <span>Printed ROI: <strong>{cv.printedAreaPct}%</strong></span>
                )}
                {cv.defectAreaPct !== null && cv.defectAreaPct !== undefined && (
                  <span>Defect Area: <strong>{cv.defectAreaPct}%</strong></span>
                )}
                {cv.printSubstrateDeltaE !== undefined && (
                  <span>Print–Cloth ΔE: <strong>{cv.printSubstrateDeltaE}</strong></span>
                )}
                {cv.signalMargin !== undefined && (
                  <span>Margin: <strong>{cv.signalMargin}</strong></span>
                )}
                {secondaryDefects.length > 0 && (
                  <span className="text-amber-700 font-medium">
                    Secondary Defects: {secondaryDefects.map((s) => `${s.defectType} (${s.score}%)`).join(', ')}
                  </span>
                )}
                {cv.uncertainReason && (
                  <span className="text-amber-700">{cv.uncertainReason}</span>
                )}
              </div>
            </div>
          )}

          {/* Root Cause Investigation + Corrective Actions */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="bg-amber-50/60 border border-amber-200/80 rounded-xl p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-800 mb-3">
                <Lightbulb className="w-4 h-4 text-amber-600" />
                <span>Root Cause Factor Analysis</span>
              </div>
              {factors.length > 0 ? (
                <div className="space-y-3">
                  {factors.map((f, idx) => (
                    <div key={idx} className="bg-white/90 rounded-lg p-3 border border-amber-100">
                      <div className="flex items-center justify-between text-xs font-semibold">
                        <span className="text-slate-800">{f.factor}</span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] ${
                            f.status === 'Critical'
                              ? 'bg-rose-100 text-rose-700'
                              : f.status === 'Optimal'
                              ? 'bg-emerald-100 text-emerald-700'
                              : 'bg-amber-100 text-amber-700'
                          }`}
                        >
                          {f.impact}% impact • {f.status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 mt-1">{f.detail}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-600">No root cause anomalies detected.</p>
              )}
            </div>

            <div className="bg-emerald-50/60 border border-emerald-200/80 rounded-xl p-4">
              <div className="flex items-center gap-2 text-sm font-semibold text-emerald-900 mb-3">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                <span>Intelligent Corrective Actions</span>
              </div>
              <ul className="space-y-2.5">
                {actions.map((act, idx) => (
                  <li key={idx} className="flex items-start gap-2.5 bg-white/90 rounded-lg p-3 border border-emerald-100 text-xs text-slate-700">
                    <span className="w-5 h-5 rounded-full bg-emerald-600 text-white text-[11px] font-bold flex items-center justify-center shrink-0">
                      {idx + 1}
                    </span>
                    <span>{act}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Historical Defect Intelligence */}
          {batch.historical && (
            <div className="bg-indigo-50/50 border border-indigo-200/70 rounded-xl p-4">
              <div className="flex items-center justify-between mb-2.5">
                <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                  <History className="w-4 h-4 text-indigo-600" />
                  <span>Historical Defect Intelligence</span>
                </div>
                <span className="text-xs font-medium text-indigo-700">
                  {batch.historical.recurringCount} prior {batch.defect_type} matches
                </span>
              </div>
              <p className="text-xs text-slate-700 mb-3">{batch.historical.recurringAlert}</p>

              {similar.length > 0 && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {similar.map((m) => (
                    <div key={m.inspection_id} className="bg-white rounded-lg p-3 border border-indigo-100 text-xs">
                      <div className="flex items-center justify-between font-semibold text-slate-800">
                        <span>{m.batch_code} • {m.ink_type}</span>
                        <span className="text-brand-purple">{m.similarityPct}% match</span>
                      </div>
                      <div className="text-slate-500 mt-0.5">
                        {m.fabric_type} • {m.temperature_c}°C • {m.curing_time_sec}s • {m.printing_pressure_bar} bar
                      </div>
                      <div className="text-emerald-700 mt-1 font-medium">Fix: {m.primary_action}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Engineer Verification & Status Update */}
          <div className="border-t border-slate-200 pt-4 grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
            <div className="md:col-span-3">
              <label className="block text-xs font-semibold text-slate-600 mb-1">Resolution Status</label>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              >
                <option value="Open">Open</option>
                <option value="Investigating">Investigating</option>
                <option value="Resolved">Resolved</option>
              </select>
            </div>
            <div className="md:col-span-6">
              <label className="block text-xs font-semibold text-slate-600 mb-1">Engineer Notes</label>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="e.g., Adjusted conveyor dryer belt speed & verified wash fastness..."
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              />
            </div>
            <div className="md:col-span-3 flex justify-end">
              <button
                type="button"
                disabled={saving}
                onClick={handleSave}
                className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-brand-purple hover:bg-brand-indigo text-white text-xs font-semibold shadow-sm transition disabled:opacity-60"
              >
                <Save className="w-3.5 h-3.5" />
                {saving ? 'Saving...' : 'Save Status'}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

import React, { useRef, useState } from 'react';
import {
  Sliders,
  UploadCloud,
  Sparkles,
  Loader2,
  CheckCircle2,
  AlertCircle,
  Lightbulb,
  History
} from 'lucide-react';
import { api, SAMPLE_FABRIC_IMAGES } from '../api/client';

const DEFAULT_PARAMS = {
  batch_code: '',
  ink_type: 'Reactive Ink',
  ink_viscosity: 'Medium (480 cP)',
  fabric_type: 'Cotton',
  fabric_gsm: 180,
  temperature_c: 160,
  curing_time_sec: 60,
  printing_pressure_bar: 2.5,
  mesh_count: 120,
  ambient_humidity_pct: 55,
  print_speed_m_min: 12
};

export default function NewAnalysisPage({ operatorName, onAnalysisComplete }) {
  const [params, setParams] = useState(DEFAULT_PARAMS);
  const [selectedFile, setSelectedFile] = useState(null);
  const [selectedSample, setSelectedSample] = useState(SAMPLE_FABRIC_IMAGES[0]);
  const [previewUrl, setPreviewUrl] = useState(SAMPLE_FABRIC_IMAGES[0].url);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const fileInputRef = useRef(null);

  const handleField = (key, val) => {
    setParams((prev) => ({ ...prev, [key]: val }));
  };

  const handleFilePick = (file) => {
    if (!file) return;
    setSelectedFile(file);
    setSelectedSample(null);
    setPreviewUrl(URL.createObjectURL(file));
    setError('');
  };

  const handleSamplePick = (sample) => {
    setSelectedFile(null);
    setSelectedSample(sample);
    setPreviewUrl(sample.url);
    if (sample.preset) {
      setParams((prev) => ({ ...prev, ...sample.preset }));
    }
    setError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const formData = new FormData();
      if (selectedFile) {
        formData.append('image', selectedFile);
      } else if (selectedSample) {
        formData.append('sampleImage', selectedSample.id);
      } else {
        throw new Error('Please upload a fabric image or select a sample.');
      }

      Object.entries({ ...params, operator_name: operatorName }).forEach(([k, v]) => {
        if (v !== '' && v !== null && v !== undefined) {
          formData.append(k, String(v));
        }
      });

      const res = await api.analyzeInspection(formData);
      setResult(res.inspection);
      onAnalysisComplete?.(res.inspection);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-800">New Root Cause Analysis</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Step 1: Enter production batch &amp; material parameters • Step 2: Upload printed fabric image • Step 3–5: Run AI detection &amp; root cause investigation
        </p>
      </div>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Step 1: Production Batch & Material Profiling */}
        <div className="lg:col-span-7 bg-white rounded-2xl shadow-card border border-slate-100 p-6">
          <div className="flex items-center gap-2.5 mb-4">
            <div className="w-8 h-8 rounded-xl bg-purple-50 text-brand-purple flex items-center justify-center">
              <Sliders className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-800">1. Production Batch &amp; Material Profiling</h2>
              <p className="text-[11px] text-slate-500">Ink, fabric, thermal curing &amp; mechanical print parameters</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Batch Code (optional)</label>
              <input
                type="text"
                value={params.batch_code}
                onChange={(e) => handleField('batch_code', e.target.value)}
                placeholder="Auto-generated (e.g. PT-1125)"
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Ink Type</label>
              <select
                value={params.ink_type}
                onChange={(e) => handleField('ink_type', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              >
                <option>Reactive Ink</option>
                <option>Plastisol Ink</option>
                <option>Water-Based Ink</option>
                <option>Discharge Ink</option>
                <option>Silicone Ink</option>
                <option>Pigment Ink</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Ink Viscosity</label>
              <select
                value={params.ink_viscosity}
                onChange={(e) => handleField('ink_viscosity', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              >
                <option>Low (210 cP)</option>
                <option>Medium (480 cP)</option>
                <option>High (780 cP)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Fabric Type</label>
              <select
                value={params.fabric_type}
                onChange={(e) => handleField('fabric_type', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              >
                <option>Cotton</option>
                <option>Polyester</option>
                <option>Polyester-Cotton Blend</option>
                <option>Organic Cotton</option>
                <option>Linen Blend</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Printing / Curing Temp (°C)</label>
              <input
                type="number"
                step="1"
                value={params.temperature_c}
                onChange={(e) => handleField('temperature_c', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Curing Time (sec)</label>
              <input
                type="number"
                step="1"
                value={params.curing_time_sec}
                onChange={(e) => handleField('curing_time_sec', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Printing Pressure (bar)</label>
              <input
                type="number"
                step="0.1"
                value={params.printing_pressure_bar}
                onChange={(e) => handleField('printing_pressure_bar', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Fabric GSM</label>
              <input
                type="number"
                step="5"
                value={params.fabric_gsm}
                onChange={(e) => handleField('fabric_gsm', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Screen Mesh Count</label>
              <input
                type="number"
                step="10"
                value={params.mesh_count}
                onChange={(e) => handleField('mesh_count', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">Ambient Humidity (% RH)</label>
              <input
                type="number"
                step="1"
                value={params.ambient_humidity_pct}
                onChange={(e) => handleField('ambient_humidity_pct', e.target.value)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-purple-500/30"
              />
            </div>
          </div>
        </div>

        {/* Step 2: Upload Image */}
        <div className="lg:col-span-5 bg-white rounded-2xl shadow-card border border-slate-100 p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2.5 mb-4">
              <div className="w-8 h-8 rounded-xl bg-purple-50 text-brand-purple flex items-center justify-center">
                <UploadCloud className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-slate-800">2. Upload Printed Fabric Image</h2>
                <p className="text-[11px] text-slate-500">Upload photo or select a sample defect preset</p>
              </div>
            </div>

            <div
              onClick={() => fileInputRef.current?.click()}
              className="relative rounded-xl overflow-hidden border-2 border-dashed border-slate-200 hover:border-purple-400 cursor-pointer bg-slate-900 h-48 flex items-center justify-center group"
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => handleFilePick(e.target.files?.[0])}
              />
              {previewUrl && (
                <img src={previewUrl} alt="Fabric preview" className="w-full h-full object-cover opacity-90 group-hover:opacity-75 transition" />
              )}
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-900/35 text-white text-xs font-medium opacity-0 group-hover:opacity-100 transition">
                <UploadCloud className="w-6 h-6 mb-1" />
                Click to upload custom fabric image
              </div>
            </div>

            <div className="mt-3">
              <div className="text-[11px] font-semibold text-slate-500 mb-1.5 flex items-center gap-1">
                <Sparkles className="w-3.5 h-3.5 text-brand-purple" />
                <span>Or load a fabric defect sample (auto-fills matching batch parameters):</span>
              </div>
              <div className="grid grid-cols-3 gap-1.5">
                {SAMPLE_FABRIC_IMAGES.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => handleSamplePick(s)}
                    className={`px-2 py-1.5 rounded-lg text-[11px] font-medium border transition ${
                      selectedSample?.id === s.id
                        ? 'bg-purple-50 border-brand-purple text-brand-purple'
                        : 'bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100'
                    }`}
                  >
                    {s.defect}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-5">
            {error && <p className="text-xs text-rose-600 mb-2">{error}</p>}
            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3 px-4 rounded-xl bg-gradient-to-r from-[#6D3AED] to-[#7D4DF3] hover:from-[#5D2CE0] hover:to-[#6D3AED] text-white text-sm font-semibold shadow-md shadow-purple-500/25 flex items-center justify-center gap-2 transition disabled:opacity-60"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Running AI Defect &amp; Root Cause Investigation...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  Run AI Investigation
                </>
              )}
            </button>
          </div>
        </div>
      </form>

      {/* Investigation Output */}
      {result && (
        <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h2 className="text-base font-bold text-slate-800">
                Investigation Complete — Batch {result.batch_code}
              </h2>
              <p className="text-xs text-slate-500">
                Engine: {result.engine} • Confidence: {result.confidence_pct}% • Severity: {result.severity}
              </p>
            </div>
            <span
              className={`px-3 py-1 rounded-full text-xs font-bold ${
                result.defect_detected ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'
              }`}
            >
              {result.defect_type}
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <div className="lg:col-span-4 relative rounded-xl overflow-hidden bg-slate-900 min-h-[220px]">
              <img src={result.image_path} alt={result.batch_code} className="w-full h-full object-cover" />
              {result.defect_detected && Number(result.bbox_w) > 0 && (
                <div
                  style={{
                    left: `${result.bbox_x}%`,
                    top: `${result.bbox_y}%`,
                    width: `${result.bbox_w}%`,
                    height: `${result.bbox_h}%`
                  }}
                  className="absolute border-2 border-red-500 bg-red-500/10"
                />
              )}
            </div>

            <div className="lg:col-span-4 bg-amber-50/70 border border-amber-200 rounded-xl p-4 space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-bold text-slate-800">
                <Lightbulb className="w-4 h-4 text-amber-600" />
                Root Cause Breakdown
              </div>
              {(result.root_cause_factors || []).map((f, i) => (
                <div key={i} className="bg-white rounded-lg p-2.5 border border-amber-100 text-xs">
                  <div className="flex justify-between font-semibold text-slate-800">
                    <span>{f.factor}</span>
                    <span className="text-amber-700">{f.impact}%</span>
                  </div>
                  <p className="text-slate-600 mt-0.5 text-[11px]">{f.detail}</p>
                </div>
              ))}
            </div>

            <div className="lg:col-span-4 bg-emerald-50/70 border border-emerald-200 rounded-xl p-4 space-y-2.5">
              <div className="flex items-center gap-2 text-xs font-bold text-emerald-900">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                Corrective Action Plan
              </div>
              <ul className="space-y-2">
                {(result.suggested_actions || []).map((act, i) => (
                  <li key={i} className="bg-white rounded-lg p-2.5 border border-emerald-100 text-xs text-slate-700 flex gap-2">
                    <span className="font-bold text-emerald-700">{i + 1}.</span>
                    <span>{act}</span>
                  </li>
                ))}
              </ul>
              {result.historical && (
                <div className="bg-white rounded-lg p-2.5 border border-indigo-100 text-[11px] text-indigo-800 flex items-start gap-1.5">
                  <History className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  <span>{result.historical.recurringAlert}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

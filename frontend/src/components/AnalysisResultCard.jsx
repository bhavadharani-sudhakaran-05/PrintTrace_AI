import React from 'react';
import { BarChart2, AlertCircle, Lightbulb, CheckCircle2, ShieldCheck } from 'lucide-react';

export default function AnalysisResultCard({ inspection, onViewDetails }) {
  if (!inspection) {
    return (
      <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-6 flex items-center justify-center text-slate-400 text-sm">
        Upload a fabric image to run AI defect detection and root cause investigation.
      </div>
    );
  }

  const isDefect = Boolean(inspection.defect_detected);
  const isUncertain = !isDefect && inspection.defect_type === 'Uncertain';
  const cv = inspection.cv_metrics || {};
  const secondaryBoxes = Array.isArray(cv.secondaryDefectBoxes) ? cv.secondaryDefectBoxes.slice(1, 3) : [];
  const secondaryDefects = Array.isArray(cv.secondaryDefects) ? cv.secondaryDefects : (inspection.secondaryDefects || []);
  const causes = inspection.possible_root_causes || [];
  const bboxX = Number(inspection.bbox_x ?? 25);
  const bboxY = Number(inspection.bbox_y ?? 22);
  const bboxW = Number(inspection.bbox_w ?? 46);
  const bboxH = Number(inspection.bbox_h ?? 50);

  return (
    <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5">
      <div className="flex items-center justify-between mb-3.5">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
            <BarChart2 className="w-4 h-4" />
          </div>
          <h2 className="text-[15px] font-semibold text-slate-800">Analysis Results</h2>
        </div>

        <div className="flex items-center gap-2 text-xs flex-wrap justify-end">
          {cv.fallbackUsed && (
            <span
              className="px-2 py-1 rounded-full bg-amber-50 text-amber-700 border border-amber-200 font-medium"
              title={cv.fallbackReason || 'FastAPI OpenCV service unavailable'}
            >
              Sharp Fallback
            </span>
          )}
          <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-600 font-medium">
            Batch {inspection.batch_code}
          </span>
          <span
            className="px-2.5 py-1 rounded-full bg-purple-50 text-brand-purple font-semibold"
            title={cv.calibrationNote || 'Algorithmic CV evidence score (0-100), not a calibrated ML probability.'}
          >
            {inspection.confidence_pct}% CV signal
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-stretch">
        {/* Fabric image with red bounding box + badge */}
        <div className="md:col-span-6 relative rounded-xl overflow-hidden bg-slate-900 min-h-[225px] flex items-center justify-center border border-slate-200">
          <img
            src={inspection.image_path}
            alt={`Analyzed fabric ${inspection.batch_code}`}
            className="w-full h-full object-cover max-h-[250px]"
          />

          {/* Top-right status pill */}
          <span
            className={`absolute top-2.5 right-2.5 px-3 py-1 rounded-md text-xs font-semibold shadow-sm ${
              isDefect
                ? 'bg-[#D9303E] text-white'
                : isUncertain
                ? 'bg-amber-500 text-white'
                : 'bg-emerald-600 text-white'
            }`}
          >
            {isDefect ? 'Defect Detected' : isUncertain ? 'Manual Review' : 'Quality Passed'}
          </span>

          {/* Primary bounding box around defect region */}
          {(isDefect || isUncertain) && bboxW > 0 && (
            <div
              style={{
                left: `${bboxX}%`,
                top: `${bboxY}%`,
                width: `${bboxW}%`,
                height: `${bboxH}%`
              }}
              className={`absolute border-2 ${
                isUncertain ? 'border-amber-400 bg-amber-400/10' : 'border-[#EF4444] bg-red-500/10'
              } rounded-sm pointer-events-none shadow-[0_0_0_1px_rgba(255,255,255,0.35)]`}
            />
          )}

          {/* Secondary defect & sub-cluster visual boxes */}
          {isDefect &&
            secondaryBoxes.map((sb, idx) => (
              <div
                key={`sub-${idx}`}
                style={{ left: `${sb.x}%`, top: `${sb.y}%`, width: `${sb.w}%`, height: `${sb.h}%` }}
                className="absolute border border-dashed border-amber-300 bg-amber-400/5 rounded-sm pointer-events-none"
              />
            ))}
          {isDefect &&
            secondaryDefects.map((sd, idx) =>
              sd?.bbox?.w > 0 ? (
                <div
                  key={`sec-${idx}`}
                  style={{ left: `${sd.bbox.x}%`, top: `${sd.bbox.y}%`, width: `${sd.bbox.w}%`, height: `${sd.bbox.h}%` }}
                  className="absolute border-2 border-dashed border-amber-400 bg-amber-400/10 rounded-sm pointer-events-none"
                >
                  <span className="absolute -top-4 left-0 px-1 py-0.2 bg-amber-500 text-white text-[9px] font-semibold rounded">
                    {sd.defectType} ({sd.score})
                  </span>
                </div>
              ) : null
            )}
        </div>

        {/* Right investigation stack: Defect Type, Possible Root Causes, Suggested Action */}
        <div className="md:col-span-6 flex flex-col justify-between gap-2.5">
          {/* Defect Type box */}
          <div
            className={`rounded-xl px-4 py-3 border flex items-start gap-3 ${
              isDefect
                ? 'bg-[#FDF1F2] border-rose-200/80'
                : isUncertain
                ? 'bg-amber-50 border-amber-200/80'
                : 'bg-emerald-50 border-emerald-200/80'
            }`}
          >
            <div
              className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 mt-0.5 ${
                isDefect ? 'bg-[#D9303E] text-white' : isUncertain ? 'bg-amber-500 text-white' : 'bg-emerald-600 text-white'
              }`}
            >
              {isDefect || isUncertain ? <AlertCircle className="w-4 h-4" /> : <ShieldCheck className="w-4 h-4" />}
            </div>
            <div>
              <div
                className={`text-xs font-semibold ${
                  isDefect ? 'text-rose-800' : isUncertain ? 'text-amber-800' : 'text-emerald-800'
                }`}
              >
                Defect Type
              </div>
              <div
                className={`text-xl font-bold leading-tight mt-0.5 ${
                  isDefect ? 'text-[#B91C2C]' : isUncertain ? 'text-amber-800' : 'text-emerald-700'
                }`}
              >
                {inspection.defect_type}
              </div>
              {secondaryDefects.length > 0 && (
                <div className="text-[11px] font-medium text-amber-700 mt-0.5">
                  Secondary: {secondaryDefects.map((s) => `${s.defectType} (${s.severity})`).join(', ')}
                </div>
              )}
              {(cv.printedAreaPct !== null && cv.printedAreaPct !== undefined) && (
                <div className="text-[11px] text-slate-500 mt-0.5">
                  Print ROI: {cv.printedAreaPct}% • Defect area: {cv.defectAreaPct ?? 0}%
                </div>
              )}
            </div>
          </div>

          {/* Possible Root Causes box */}
          <div className="rounded-xl px-4 py-3 bg-[#FFF8EE] border border-amber-200/80 flex items-start gap-3">
            <div className="w-7 h-7 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center shrink-0 mt-0.5">
              <Lightbulb className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-xs font-semibold text-slate-800">Possible Root Causes</div>
              {causes.length > 0 ? (
                <ul className="mt-1 space-y-0.5 text-xs text-slate-700 list-disc pl-4">
                  {causes.slice(0, 3).map((cause, idx) => (
                    <li key={idx}>{cause}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1 text-xs text-slate-600">
                  No thermal, pressure, or ink anomalies detected.
                </p>
              )}
            </div>
          </div>

          {/* Suggested Action box */}
          <div
            onClick={() => onViewDetails?.(inspection)}
            className="rounded-xl px-4 py-3 bg-[#ECF8F0] border border-emerald-200/80 flex items-start gap-3 cursor-pointer hover:bg-[#e2f5e8] transition"
            title="Click to open full investigation & action plan"
          >
            <div className="w-7 h-7 rounded-full bg-emerald-600 text-white flex items-center justify-center shrink-0 mt-0.5">
              <CheckCircle2 className="w-4 h-4" />
            </div>
            <div>
              <div className="text-xs font-semibold text-emerald-900">Suggested Action</div>
              <p className="text-xs text-slate-700 mt-0.5 leading-snug">
                {inspection.primary_action}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

import React, { useRef, useState } from 'react';
import { UploadCloud, Image as ImageIcon, Loader2, Sparkles } from 'lucide-react';
import { SAMPLE_FABRIC_IMAGES } from '../api/client';

export default function UploadCard({ onAnalyzeFile, onAnalyzeSample, isAnalyzing }) {
  const inputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);

  const handleFiles = (files) => {
    const file = files?.[0];
    if (!file) return;
    onAnalyzeFile(file);
  };

  return (
    <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5 flex flex-col justify-between">
      <div>
        <div className="flex items-center justify-between mb-3.5">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-purple-50 text-brand-purple flex items-center justify-center">
              <UploadCloud className="w-4 h-4" />
            </div>
            <h2 className="text-[15px] font-semibold text-slate-800">Upload Fabric Image</h2>
          </div>
          {isAnalyzing && (
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-purple">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              Analysing...
            </span>
          )}
        </div>

        {/* Dashed Dropzone matching mockup */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            handleFiles(e.dataTransfer.files);
          }}
          onClick={() => !isAnalyzing && inputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl px-4 py-7 text-center cursor-pointer transition-all ${
            dragOver
              ? 'border-brand-purple bg-purple-50/70'
              : 'border-slate-200 bg-[#FAFBFD] hover:border-purple-300 hover:bg-purple-50/30'
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
          />

          <div className="w-12 h-12 rounded-full bg-purple-100/80 text-brand-purple flex items-center justify-center mx-auto mb-3">
            <UploadCloud className="w-6 h-6" />
          </div>

          <p className="text-sm font-medium text-slate-700">Drag &amp; drop your image here</p>
          <p className="text-xs text-slate-400 my-1.5">or</p>

          <button
            type="button"
            disabled={isAnalyzing}
            onClick={(e) => {
              e.stopPropagation();
              inputRef.current?.click();
            }}
            className="inline-flex items-center gap-2 px-5 py-2 rounded-lg bg-gradient-to-r from-[#6D3AED] to-[#7D4DF3] hover:from-[#5D2CE0] hover:to-[#6D3AED] text-white text-xs font-semibold shadow-sm shadow-purple-500/25 transition disabled:opacity-60"
          >
            <ImageIcon className="w-4 h-4" />
            Choose File
          </button>

          <p className="text-[11px] text-slate-400 mt-3">Supports: JPG, PNG, WEBP</p>
        </div>
      </div>

      {/* Quick sample triggers so user can test all 5 defect types in 1 click */}
      <div className="mt-3.5 pt-3 border-t border-slate-100">
        <div className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500 mb-2">
          <Sparkles className="w-3.5 h-3.5 text-brand-purple" />
          <span>Quick Test Sample Prints:</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {SAMPLE_FABRIC_IMAGES.slice(0, 5).map((sample) => (
            <button
              key={sample.id}
              type="button"
              disabled={isAnalyzing}
              onClick={() => onAnalyzeSample(sample)}
              className="px-2.5 py-1 rounded-md text-[11px] font-medium bg-slate-100 hover:bg-purple-100 hover:text-brand-purple text-slate-600 transition disabled:opacity-50"
            >
              {sample.defect}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

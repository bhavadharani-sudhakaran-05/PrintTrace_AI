import React, { useEffect, useState } from 'react';
import { Save, Server, CheckCircle2 } from 'lucide-react';
import { api } from '../api/client';

export default function SettingsPage({ onSettingsSaved }) {
  const [form, setForm] = useState({
    operatorName: 'Bhavadharani',
    plantName: 'Tiruppur Textile Unit A',
    confidenceThreshold: '75',
    autoAlertDefectRate: '10',
    curingTempMinC: '165',
    curingTimeMinSec: '90',
    preferredAiEngine: 'hybrid'
  });
  const [savedMsg, setSavedMsg] = useState('');

  useEffect(() => {
    api.getSettings().then((res) => {
      if (res.settings) setForm((prev) => ({ ...prev, ...res.settings }));
    });
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    const res = await api.updateSettings(form);
    onSettingsSaved?.(res.settings);
    setSavedMsg('Settings saved successfully');
    setTimeout(() => setSavedMsg(''), 3000);
  };

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-800">System Settings</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Configure operator profile, AI detection thresholds, and curing parameter alerts
        </p>
      </div>

      <form onSubmit={handleSave} className="bg-white rounded-2xl shadow-card border border-slate-100 p-6 space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Operator Name</label>
            <input
              type="text"
              value={form.operatorName}
              onChange={(e) => setForm({ ...form, operatorName: e.target.value })}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Factory / Plant Name</label>
            <input
              type="text"
              value={form.plantName}
              onChange={(e) => setForm({ ...form, plantName: e.target.value })}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">AI Confidence Threshold (%)</label>
            <input
              type="number"
              value={form.confidenceThreshold}
              onChange={(e) => setForm({ ...form, confidenceThreshold: e.target.value })}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Defect Rate Alert Threshold (%)</label>
            <input
              type="number"
              value={form.autoAlertDefectRate}
              onChange={(e) => setForm({ ...form, autoAlertDefectRate: e.target.value })}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Min Curing Temp Alert (°C)</label>
            <input
              type="number"
              value={form.curingTempMinC}
              onChange={(e) => setForm({ ...form, curingTempMinC: e.target.value })}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Min Curing Time Alert (sec)</label>
            <input
              type="number"
              value={form.curingTimeMinSec}
              onChange={(e) => setForm({ ...form, curingTimeMinSec: e.target.value })}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50"
            />
          </div>
        </div>

        <div className="flex items-center justify-between pt-2">
          <div className="text-xs text-emerald-600 font-medium flex items-center gap-1.5">
            {savedMsg && (
              <>
                <CheckCircle2 className="w-4 h-4" />
                {savedMsg}
              </>
            )}
          </div>
          <button
            type="submit"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-purple hover:bg-brand-indigo text-white text-xs font-semibold shadow-sm transition"
          >
            <Save className="w-4 h-4" />
            Save Preferences
          </button>
        </div>
      </form>

      <div className="bg-white rounded-2xl shadow-card border border-slate-100 p-5 flex items-center gap-3 text-xs text-slate-600">
        <Server className="w-5 h-5 text-brand-purple shrink-0" />
        <div>
          <div className="font-semibold text-slate-800">Architecture &amp; AI Pipeline</div>
          <div>
            React + Tailwind + Chart.js Frontend → Node.js + Express REST API → SQLite / PostgreSQL Schema + Sharp CV &amp; Python FastAPI OpenCV Inference
          </div>
        </div>
      </div>
    </div>
  );
}

import React from 'react';
import { Eye, Layers, Sliders } from 'lucide-react';

export default function RadiologyWindowControls({
  activePreset,
  setActivePreset,
  contours,
  setContours
}) {
  const presets = [
    { id: 'brain', label: 'Brain / Soft Tissue', wl: '40', ww: '80' },
    { id: 'bone', label: 'Bone Window', wl: '400', ww: '1800' },
    { id: 'lung', label: 'Lung Window', wl: '-600', ww: '1500' },
    { id: 'vascular', label: 'Vascular / Angio', wl: '300', ww: '600' }
  ];

  const toggleContour = (key) => {
    setContours(prev => ({
      ...prev,
      [key]: !prev[key]
    }));
  };

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 text-xs space-y-4">
      {/* Windowing W/L Presets */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-slate-300 font-semibold">
          <span className="flex items-center gap-1.5 text-blue-400">
            <Sliders className="w-3.5 h-3.5" /> Window / Level (W/L) Presets
          </span>
          <span className="text-[10px] text-slate-400 font-mono">
            Active: {presets.find(p => p.id === activePreset)?.wl} / {presets.find(p => p.id === activePreset)?.ww} HU
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
          {presets.map((p) => (
            <button
              key={p.id}
              onClick={() => setActivePreset(p.id)}
              className={`px-3 py-2 rounded-lg font-semibold text-center transition-all ${
                activePreset === p.id
                  ? 'bg-blue-600 text-white shadow-xs ring-2 ring-blue-400/30'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700 hover:text-white border border-slate-700'
              }`}
            >
              <div>{p.label}</div>
              <div className="text-[10px] font-mono opacity-70">W:{p.ww} L:{p.wl}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Target Volume Contours & Layers */}
      <div className="space-y-2 pt-2 border-t border-slate-800">
        <div className="text-slate-300 font-semibold flex items-center gap-1.5 text-emerald-400">
          <Layers className="w-3.5 h-3.5" /> Radiation Contour Layers & AI Overlays
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            onClick={() => toggleContour('gtv')}
            className={`px-3 py-1.5 rounded-lg border font-semibold flex items-center gap-2 transition-all ${
              contours.gtv
                ? 'bg-red-950/80 border-red-500 text-red-200'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:bg-slate-750'
            }`}
          >
            <span className="w-2.5 h-2.5 rounded-full bg-red-500"></span>
            <span>GTV (Gross Tumor)</span>
          </button>

          <button
            onClick={() => toggleContour('ctv')}
            className={`px-3 py-1.5 rounded-lg border font-semibold flex items-center gap-2 transition-all ${
              contours.ctv
                ? 'bg-blue-950/80 border-blue-500 text-blue-200'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:bg-slate-750'
            }`}
          >
            <span className="w-2.5 h-2.5 rounded-full bg-blue-500"></span>
            <span>CTV (Clinical Target)</span>
          </button>

          <button
            onClick={() => toggleContour('ptv')}
            className={`px-3 py-1.5 rounded-lg border font-semibold flex items-center gap-2 transition-all ${
              contours.ptv
                ? 'bg-emerald-950/80 border-emerald-500 text-emerald-200'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:bg-slate-750'
            }`}
          >
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-400"></span>
            <span>PTV (Planning Target)</span>
          </button>

          <button
            onClick={() => toggleContour('ai_mask')}
            className={`px-3 py-1.5 rounded-lg border font-semibold flex items-center gap-2 transition-all ${
              contours.ai_mask
                ? 'bg-cyan-950/80 border-cyan-400 text-cyan-200'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:bg-slate-750'
            }`}
          >
            <span className="w-2.5 h-2.5 rounded-full bg-cyan-400"></span>
            <span>AI Heatmap Overlay</span>
          </button>

          <button
            onClick={() => toggleContour('oars')}
            className={`px-3 py-1.5 rounded-lg border font-semibold flex items-center gap-2 transition-all ${
              contours.oars
                ? 'bg-amber-950/80 border-amber-400 text-amber-200'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:bg-slate-750'
            }`}
          >
            <span className="w-2.5 h-2.5 rounded-full bg-amber-400"></span>
            <span>OAR Constraints</span>
          </button>
        </div>
      </div>
    </div>
  );
}

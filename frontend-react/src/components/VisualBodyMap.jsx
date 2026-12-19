import React from 'react';
import { Target, AlertCircle } from 'lucide-react';

export default function VisualBodyMap({ selectedArea, setSelectedArea, onSelectSymptom }) {
  const bodyRegions = [
    { id: 'Head', name: 'Head & Neck', symptom: 'Headache', desc: 'Focal headache, dizziness, pressure' },
    { id: 'Chest', name: 'Chest & Lungs', symptom: 'Shortness of Breath', desc: 'Cough, chest pressure, skin sensitivity' },
    { id: 'Abdomen', name: 'Stomach & Abdomen', symptom: 'Nausea', desc: 'Nausea, loss of appetite, cramps' },
    { id: 'Spine', name: 'Spine & Back', symptom: 'Pain', desc: 'Back pain, spinal ache, stiffness' },
    { id: 'Limbs', name: 'Arms & Legs', symptom: 'Fatigue', desc: 'Lethargy, muscle weakness, tingling' }
  ];

  const handleSelect = (region) => {
    setSelectedArea(region.id);
    if (onSelectSymptom) {
      onSelectSymptom(region.symptom);
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs space-y-4">
      <div className="flex items-center justify-between border-b border-slate-200 pb-2">
        <h4 className="text-xs font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5 font-heading">
          <Target className="w-4 h-4 text-emerald-600" /> Click Affected Body Region
        </h4>
        <span className="text-[11px] text-slate-500">Interactive 2D Body Map</span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-center">
        {/* SVG Human Silhouette with Interactive Hotspots */}
        <div className="bg-slate-50 border border-slate-200 rounded-xl p-4 flex justify-center items-center relative min-h-[220px]">
          <svg viewBox="0 0 100 200" className="h-48 w-28 drop-shadow-xs">
            {/* Head */}
            <circle
              cx="50" cy="22" r="16"
              onClick={() => handleSelect(bodyRegions[0])}
              className={`cursor-pointer transition-all ${
                selectedArea === 'Head' ? 'fill-red-500 stroke-red-600 stroke-2 animate-pulse' : 'fill-slate-300 hover:fill-emerald-400'
              }`}
            />
            {/* Neck */}
            <rect x="46" y="38" width="8" height="10" fill="#94A3B8" />

            {/* Torso / Chest */}
            <rect
              x="30" y="48" width="40" height="40" rx="6"
              onClick={() => handleSelect(bodyRegions[1])}
              className={`cursor-pointer transition-all ${
                selectedArea === 'Chest' ? 'fill-red-500 stroke-red-600 stroke-2 animate-pulse' : 'fill-slate-300 hover:fill-emerald-400'
              }`}
            />

            {/* Abdomen */}
            <rect
              x="32" y="90" width="36" height="36" rx="4"
              onClick={() => handleSelect(bodyRegions[2])}
              className={`cursor-pointer transition-all ${
                selectedArea === 'Abdomen' ? 'fill-red-500 stroke-red-600 stroke-2 animate-pulse' : 'fill-slate-300 hover:fill-emerald-400'
              }`}
            />

            {/* Arms */}
            <rect
              x="14" y="48" width="14" height="60" rx="6"
              onClick={() => handleSelect(bodyRegions[4])}
              className={`cursor-pointer transition-all ${
                selectedArea === 'Limbs' ? 'fill-red-500 stroke-red-600 stroke-2 animate-pulse' : 'fill-slate-300 hover:fill-emerald-400'
              }`}
            />
            <rect
              x="72" y="48" width="14" height="60" rx="6"
              onClick={() => handleSelect(bodyRegions[4])}
              className={`cursor-pointer transition-all ${
                selectedArea === 'Limbs' ? 'fill-red-500 stroke-red-600 stroke-2 animate-pulse' : 'fill-slate-300 hover:fill-emerald-400'
              }`}
            />

            {/* Legs */}
            <rect
              x="34" y="128" width="14" height="64" rx="6"
              onClick={() => handleSelect(bodyRegions[4])}
              className={`cursor-pointer transition-all ${
                selectedArea === 'Limbs' ? 'fill-red-500 stroke-red-600 stroke-2 animate-pulse' : 'fill-slate-300 hover:fill-emerald-400'
              }`}
            />
            <rect
              x="52" y="128" width="14" height="64" rx="6"
              onClick={() => handleSelect(bodyRegions[4])}
              className={`cursor-pointer transition-all ${
                selectedArea === 'Limbs' ? 'fill-red-500 stroke-red-600 stroke-2 animate-pulse' : 'fill-slate-300 hover:fill-emerald-400'
              }`}
            />
          </svg>
        </div>

        {/* Region List Selector */}
        <div className="space-y-2 text-xs">
          {bodyRegions.map((region) => (
            <div
              key={region.id}
              onClick={() => handleSelect(region)}
              className={`p-2.5 rounded-lg border cursor-pointer transition-all ${
                selectedArea === region.id
                  ? 'bg-red-50 border-red-300 text-red-900 font-bold ring-1 ring-red-400/30'
                  : 'bg-slate-50 border-slate-200 text-slate-700 hover:bg-slate-100 font-medium'
              }`}
            >
              <div className="flex items-center justify-between">
                <span>{region.name}</span>
                <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-white text-slate-600 border border-slate-200">
                  {region.symptom}
                </span>
              </div>
              <p className="text-[11px] opacity-75 font-normal mt-0.5">{region.desc}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

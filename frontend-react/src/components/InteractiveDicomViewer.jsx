import React, { useState, useRef, useEffect, useCallback } from 'react';
import { ZoomIn, RefreshCw, Target, Crosshair } from 'lucide-react';

export default function InteractiveDicomViewer({
  activeScan,
  activePreset,
  contours
}) {
  const containerRef = useRef(null);
  const [currentSlice, setCurrentSlice] = useState(15);
  const [zoomLevel, setZoomLevel] = useState(1.0);
  const [customBrightness, setCustomBrightness] = useState(100);
  const [customContrast, setCustomContrast] = useState(100);
  const [targetPos, setTargetPos] = useState({ cx: 200, cy: 180, isCustom: false });
  const [showClickHint, setShowClickHint] = useState(true);

  const getAutoCenter = useCallback(() => {
    if (activeScan?.lesion_center) {
      return { cx: activeScan.lesion_center.cx, cy: activeScan.lesion_center.cy };
    }
    const name = (activeScan?.file_name || '').toLowerCase();
    const diag = (activeScan?.diagnosis || activeScan?.scan_type || '').toLowerCase();
    if (diag.includes('lung') || name.includes('lung')) return { cx: 155, cy: 210 };
    if (diag.includes('breast') || name.includes('breast')) return { cx: 270, cy: 200 };
    if (diag.includes('prostate') || name.includes('prostate')) return { cx: 200, cy: 260 };
    return { cx: 210, cy: 175 };
  }, [activeScan]);

  useEffect(() => {
    const auto = getAutoCenter();
    setTargetPos({ cx: auto.cx, cy: auto.cy, isCustom: false });
    setShowClickHint(true);
  }, [activeScan, getAutoCenter]);

  const handleCanvasClick = (e) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const svgX = Math.round(((e.clientX - rect.left) / rect.width) * 400);
    const svgY = Math.round(((e.clientY - rect.top) / rect.height) * 400);
    setTargetPos({ cx: svgX, cy: svgY, isCustom: true });
    setShowClickHint(false);
  };

  const handleReset = () => {
    const auto = getAutoCenter();
    setTargetPos({ cx: auto.cx, cy: auto.cy, isCustom: false });
    setShowClickHint(true);
  };

  const getFilterStyle = () => {
    let b = customBrightness;
    let c = customContrast;
    switch (activePreset) {
      case 'bone':     b = Math.round(b * 0.65); c = Math.round(c * 2.3);  break;
      case 'lung':     b = Math.round(b * 1.35); c = Math.round(c * 1.8);  break;
      case 'vascular': b = Math.round(b * 1.15); c = Math.round(c * 2.6);  break;
      default:         b = Math.round(b * 1.0);  c = Math.round(c * 1.25); break;
    }
    return {
      filter: `grayscale(1) brightness(${b}%) contrast(${c}%)`,
      transform: `scale(${zoomLevel})`,
      transition: 'all 0.3s ease-out'
    };
  };

  const getPresetLabel = () => {
    switch (activePreset) {
      case 'bone':     return 'Bone (W: 1800, L: 400 HU)';
      case 'lung':     return 'Lung (W: 1500, L: -600 HU)';
      case 'vascular': return 'Vascular (W: 600, L: 300 HU)';
      default:         return 'Brain / Soft Tissue (W: 80, L: 40 HU)';
    }
  };

  const getOarMeta = () => {
    const name = (activeScan?.file_name || '').toLowerCase();
    const diag = (activeScan?.diagnosis || activeScan?.scan_type || '').toLowerCase();
    if (diag.includes('lung') || name.includes('lung')) return { oar1: 'Heart (<2Gy)', oar2: 'Spinal Cord' };
    if (diag.includes('breast') || name.includes('breast')) return { oar1: 'Ipsilat. Lung', oar2: 'Heart Mean' };
    return { oar1: 'Brainstem (<54Gy)', oar2: 'Optic Chiasm' };
  };

  const sliceDistance = Math.abs(currentSlice - 15);
  const sizeMult = Math.max(0.35, 1 - sliceDistance * 0.04);
  const rx = Math.round(40 * sizeMult);
  const ry = Math.round(32 * sizeMult);
  const gtvVolume = (24.2 * sizeMult).toFixed(1);
  const { cx, cy } = targetPos;
  const oar1 = { cx: cx - 72, cy: cy + 65, r: Math.round(22 * sizeMult) };
  const oar2 = { cx: cx + 58, cy: cy - 55, r: Math.round(16 * sizeMult) };
  const { oar1: oar1Name, oar2: oar2Name } = getOarMeta();
  const wValue = activePreset === 'bone' ? 1800 : activePreset === 'lung' ? 1500 : activePreset === 'vascular' ? 600 : 80;
  const lValue = activePreset === 'bone' ? 400  : activePreset === 'lung' ? -600 : activePreset === 'vascular' ? 300 : 40;

  return (
    <div className="bg-slate-950 border border-slate-800 rounded-2xl p-5 text-white shadow-xl space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-slate-800 pb-3 gap-3">
        <div>
          <div className="flex items-center space-x-2">
            <span className="bg-blue-500/20 text-blue-400 border border-blue-500/30 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider">Interactive DICOM Radiologist Canvas</span>
            <span className="text-xs text-slate-400 font-mono">Slice: {currentSlice} / 30</span>
          </div>
          <h3 className="text-base font-bold text-white mt-1">
            {activeScan?.file_name || 'Brain_CT_Volume.dcm'}&nbsp;
            <span className="text-slate-400 text-sm font-normal">({activeScan?.scan_type || 'Axial Brain Protocol'})</span>
          </h3>
        </div>
        <div className="flex items-center space-x-2">
          {targetPos.isCustom && (
            <button onClick={handleReset} className="flex items-center space-x-1 px-3 py-1.5 bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-400 rounded-lg text-[11px] font-semibold transition-colors" title="Reset to AI auto-detected center">
              <Target className="w-3.5 h-3.5" /><span>Reset Target</span>
            </button>
          )}
          <div className="bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg text-[11px] font-mono">
            <span className="text-blue-400 font-semibold">{getPresetLabel()}</span>
          </div>
          <button onClick={() => setZoomLevel(z => z === 1.0 ? 1.4 : 1.0)} className="p-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 rounded-lg text-slate-300 hover:text-white transition-colors" title="Toggle Zoom">
            <ZoomIn className="w-4 h-4" />
          </button>
        </div>
      </div>

      {showClickHint && (
        <div className="flex items-center space-x-2 bg-blue-500/10 border border-blue-500/30 rounded-lg px-3 py-2 text-[11px] text-blue-300">
          <Crosshair className="w-4 h-4 text-blue-400 shrink-0" />
          <span><b className="text-blue-200">Click directly on the lesion</b> in the scan below — all radiation contours (GTV/CTV/PTV) and OAR rings will snap to that exact point instantly.</span>
        </div>
      )}

      <div ref={containerRef} onClick={handleCanvasClick} className="relative bg-black rounded-xl overflow-hidden min-h-[380px] flex items-center justify-center border border-slate-800 shadow-inner cursor-crosshair select-none" title="Click on lesion to align contours">
        {activeScan?.highlight_b64 ? (
          <img src={`data:image/png;base64,${activeScan.highlight_b64}`} alt="DICOM Scan Slice" style={getFilterStyle()} className="max-h-[360px] object-contain mx-auto pointer-events-none" />
        ) : activeScan?.segmentation_mask_b64 ? (
          <img src={`data:image/png;base64,${activeScan.segmentation_mask_b64}`} alt="DICOM Scan Slice" style={getFilterStyle()} className="max-h-[360px] object-contain mx-auto pointer-events-none" />
        ) : (
          <div className="text-slate-500 text-xs py-24 text-center px-6">
            <Crosshair className="w-10 h-10 mx-auto mb-3 text-slate-700" />
            Upload a DICOM / CT scan image above to begin interactive W/L windowing and contour targeting.
          </div>
        )}

        <svg className="absolute inset-0 w-full h-full pointer-events-none" viewBox="0 0 400 400" preserveAspectRatio="none">
          {contours.ai_mask && (
            <ellipse cx={cx} cy={cy} rx={rx * 1.55} ry={ry * 1.55} fill="#06B6D4" fillOpacity="0.22" stroke="#06B6D4" strokeWidth="1.5" strokeDasharray="5 3" className="animate-pulse" />
          )}
          {contours.ptv && (
            <g>
              <ellipse cx={cx} cy={cy} rx={rx * 1.65} ry={ry * 1.65} fill="none" stroke="#10B981" strokeWidth="2.5" />
              <rect x={cx + rx * 1.65 - 2} y={cy - ry * 1.65 - 18} width={96} height={18} rx={4} fill="#10B981" fillOpacity="0.9" />
              <text x={cx + rx * 1.65 + 46} y={cy - ry * 1.65 - 5} fill="#fff" fontSize="9" fontWeight="bold" textAnchor="middle">PTV 60.0 Gy</text>
            </g>
          )}
          {contours.ctv && (
            <ellipse cx={cx} cy={cy} rx={rx * 1.3} ry={ry * 1.3} fill="none" stroke="#3B82F6" strokeWidth="2" strokeDasharray="4 3" />
          )}
          {contours.gtv && (
            <g>
              <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill="#EF4444" fillOpacity="0.28" stroke="#EF4444" strokeWidth="2.5" />
              <text x={cx} y={cy + 4} fill="#fff" fontSize="10" fontWeight="bold" textAnchor="middle">GTV {gtvVolume} cm³</text>
            </g>
          )}
          {contours.oars && (
            <g>
              <circle cx={oar1.cx} cy={oar1.cy} r={oar1.r} fill="#F59E0B" fillOpacity="0.2" stroke="#F59E0B" strokeWidth="2" />
              <text x={oar1.cx} y={oar1.cy + 4} fill="#FDE68A" fontSize="8" fontWeight="bold" textAnchor="middle">{oar1Name}</text>
              <circle cx={oar2.cx} cy={oar2.cy} r={oar2.r} fill="#F59E0B" fillOpacity="0.2" stroke="#F59E0B" strokeWidth="2" />
              <text x={oar2.cx} y={oar2.cy + 4} fill="#FDE68A" fontSize="8" fontWeight="bold" textAnchor="middle">{oar2Name}</text>
              <line x1={oar1.cx} y1={oar1.cy} x2={cx} y2={cy} stroke="#F59E0B" strokeWidth="1" strokeDasharray="3 3" strokeOpacity="0.5" />
              <line x1={oar2.cx} y1={oar2.cy} x2={cx} y2={cy} stroke="#F59E0B" strokeWidth="1" strokeDasharray="3 3" strokeOpacity="0.5" />
            </g>
          )}
          <g opacity="0.85">
            <line x1={cx - 18} y1={cy} x2={cx - 6} y2={cy} stroke="#60A5FA" strokeWidth="1.5" />
            <line x1={cx + 6}  y1={cy} x2={cx + 18} y2={cy} stroke="#60A5FA" strokeWidth="1.5" />
            <line x1={cx} y1={cy - 18} x2={cx} y2={cy - 6} stroke="#60A5FA" strokeWidth="1.5" />
            <line x1={cx} y1={cy + 6}  x2={cx} y2={cy + 18} stroke="#60A5FA" strokeWidth="1.5" />
            <circle cx={cx} cy={cy} r="3" fill="#60A5FA" fillOpacity="0.9" />
          </g>
          {targetPos.isCustom && (
            <text x={cx + 14} y={cy - 8} fill="#FCD34D" fontSize="9" fontWeight="bold">Custom Target</text>
          )}
        </svg>

        <div className="absolute top-3 left-3 bg-slate-900/85 backdrop-blur-md border border-slate-800 p-2.5 rounded-lg text-[10px] font-mono space-y-0.5 text-slate-300 pointer-events-none">
          <div>PATIENT: <b className="text-white">{activeScan?.patient_id || 'PT-9981'}</b></div>
          <div>DIAGNOSIS: <b className="text-blue-400">{activeScan?.diagnosis || 'Glioblastoma'}</b></div>
          <div>SLICE: <b className="text-white">{currentSlice} / 30</b></div>
          <div>GTV VOL: <b className="text-red-400">{gtvVolume} cm³</b></div>
          <div>TARGET: <b className={targetPos.isCustom ? 'text-amber-400' : 'text-emerald-400'}>{targetPos.isCustom ? `Manual (${cx}, ${cy})` : `AI Auto (${cx}, ${cy})`}</b></div>
        </div>

        <div className="absolute bottom-3 right-3 bg-slate-900/85 backdrop-blur-md border border-slate-800 p-2.5 rounded-lg text-[10px] font-mono text-slate-300 flex items-center space-x-3 pointer-events-none">
          <div>W: <b className="text-blue-400">{wValue}</b></div>
          <div>L: <b className="text-blue-400">{lValue}</b></div>
          <div>ZOOM: <b className="text-emerald-400">{Math.round(zoomLevel * 100)}%</b></div>
        </div>

        <div className="absolute bottom-3 left-1/2 -translate-x-1/2 bg-slate-900/75 border border-slate-700 rounded-lg px-3 py-1 text-[10px] text-slate-400 pointer-events-none">
          🎯 Click on lesion to align contours
        </div>
      </div>

      <div className="bg-slate-900 border border-slate-800 p-3 rounded-xl flex flex-col sm:flex-row items-center justify-between gap-4 text-xs">
        <div className="flex items-center space-x-3 w-full sm:w-auto">
          <span className="text-slate-400 font-semibold whitespace-nowrap">Slice Navigation:</span>
          <input type="range" min="1" max="30" value={currentSlice} onChange={(e) => setCurrentSlice(parseInt(e.target.value))} className="w-full sm:w-48 h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500" />
          <span className="font-mono text-blue-400 font-bold">{currentSlice} / 30</span>
        </div>
        <div className="flex items-center space-x-4 w-full sm:w-auto justify-end">
          <div className="flex items-center space-x-2">
            <span className="text-slate-400 font-semibold text-[11px]">Brightness:</span>
            <input type="range" min="50" max="150" value={customBrightness} onChange={(e) => setCustomBrightness(parseInt(e.target.value))} className="w-20 h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500" />
            <span className="text-slate-400 text-[10px]">{customBrightness}%</span>
          </div>
          <div className="flex items-center space-x-2">
            <span className="text-slate-400 font-semibold text-[11px]">Contrast:</span>
            <input type="range" min="50" max="200" value={customContrast} onChange={(e) => setCustomContrast(parseInt(e.target.value))} className="w-20 h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500" />
            <span className="text-slate-400 text-[10px]">{customContrast}%</span>
          </div>
          <button onClick={() => { setCustomBrightness(100); setCustomContrast(100); setZoomLevel(1.0); }} className="p-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-md transition-colors" title="Reset all filters">
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}

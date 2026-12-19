import React, { useRef, useState, useEffect, useCallback } from "react";
import { Move, Ruler, RotateCcw, Target, Info } from "lucide-react";

const TOOL_PAN    = "pan";
const TOOL_RULER  = "ruler";
const TOOL_TARGET = "target";

function getPresetWL(preset) {
  switch (preset) {
    case "bone":     return { ww: 1800, wl: 400  };
    case "lung":     return { ww: 1500, wl: -600 };
    case "vascular": return { ww: 600,  wl: 300  };
    default:         return { ww: 80,   wl: 40   };
  }
}

function getAutoCenter(activeScan) {
  if (activeScan?.lesion_center) return activeScan.lesion_center;
  const name = (activeScan?.file_name || "").toLowerCase();
  const diag = (activeScan?.diagnosis || "").toLowerCase();
  if (diag.includes("lung") || name.includes("lung"))      return { rx: 0.39, ry: 0.53 };
  if (diag.includes("breast") || name.includes("breast"))  return { rx: 0.68, ry: 0.50 };
  if (diag.includes("prostate"))                           return { rx: 0.50, ry: 0.65 };
  return { rx: 0.53, ry: 0.44 };
}

function getOarLabels(activeScan) {
  const name = (activeScan?.file_name || "").toLowerCase();
  const diag = (activeScan?.diagnosis || "").toLowerCase();
  if (diag.includes("lung") || name.includes("lung"))      return ["Heart (<2Gy)", "Spinal Cord"];
  if (diag.includes("breast") || name.includes("breast"))  return ["Ipsilat. Lung", "Heart Mean"];
  return ["Brainstem (<54Gy)", "Optic Chiasm"];
}

export default function CornerstoneViewer({ activeScan, activePreset, contours }) {
  const canvasRef    = useRef(null);
  const containerRef = useRef(null);
  const imgRef       = useRef(null);
  const stateRef     = useRef({ pan:{x:0,y:0}, zoom:1.0, ww:80, wl:40, dragging:false, dragStart:{x:0,y:0}, panStart:{x:0,y:0}, wwStart:80, wlStart:40, rightDrag:false });

  const [activeTool,    setActiveTool]    = useState(TOOL_TARGET);
  const [zoom,          setZoom]          = useState(1.0);
  const [wwDisplay,     setWwDisplay]     = useState(80);
  const [wlDisplay,     setWlDisplay]     = useState(40);
  const [currentSlice,  setCurrentSlice]  = useState(15);
  const [targetPos,     setTargetPos]     = useState(null);
  const [isCustom,      setIsCustom]      = useState(false);
  const [ruler,         setRuler]         = useState(null);
  const [rulerStep,     setRulerStep]     = useState(0);
  const [showHint,      setShowHint]      = useState(true);

  const sliceDist = Math.abs(currentSlice - 15);
  const sizeMult  = Math.max(0.35, 1 - sliceDist * 0.04);

  // ── helpers ──────────────────────────────────────────────────────────────
  const canvasXY = (e) => {
    const r = canvasRef.current.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };

  const imageLayout = useCallback(() => {
    const canvas = canvasRef.current;
    const img    = imgRef.current;
    if (!canvas || !img) return null;
    const s = stateRef.current;
    const scaleBase = Math.min(canvas.width / img.width, canvas.height / img.height);
    const drawW = img.width  * scaleBase * s.zoom;
    const drawH = img.height * scaleBase * s.zoom;
    const drawX = (canvas.width  - drawW) / 2 + s.pan.x;
    const drawY = (canvas.height - drawH) / 2 + s.pan.y;
    return { drawX, drawY, drawW, drawH, scaleBase };
  }, []);

  // ── Draw ─────────────────────────────────────────────────────────────────
  const drawFrame = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const W = canvas.width, H = canvas.height;
    const s = stateRef.current;

    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, H);

    const img = imgRef.current;
    if (img) {
      const lay = imageLayout();
      if (!lay) return;
      const { drawX, drawY, drawW, drawH } = lay;

      // W/L brightness/contrast approximation
      const brightness = Math.max(30, Math.min(220, 100 + (s.wl / 500) * 60));
      const contrast   = Math.max(50, Math.min(400, 100 + (2000 / Math.max(s.ww, 1)) * 60));
      ctx.save();
      ctx.filter = `grayscale(1) brightness(${brightness.toFixed(0)}%) contrast(${contrast.toFixed(0)}%)`;
      ctx.drawImage(img, drawX, drawY, drawW, drawH);
      ctx.restore();

      // ── Contour target ────────────────────────────────────────────────
      const tp = targetPos || getAutoCenter(activeScan);
      const tcx = drawX + tp.rx * drawW;
      const tcy = drawY + tp.ry * drawH;
      const brx = drawW * 0.10 * sizeMult;
      const bry = drawH * 0.08 * sizeMult;

      // AI heatmap
      if (contours?.ai_mask) {
        ctx.save();
        ctx.fillStyle = "rgba(6,182,212,0.15)"; ctx.strokeStyle = "#06B6D4"; ctx.lineWidth = 1.5; ctx.setLineDash([6,3]);
        ctx.beginPath(); ctx.ellipse(tcx, tcy, brx*1.6, bry*1.6, 0, 0, Math.PI*2); ctx.fill(); ctx.stroke();
        ctx.restore();
      }
      // PTV green
      if (contours?.ptv) {
        ctx.save(); ctx.strokeStyle = "#10B981"; ctx.lineWidth = 2.5; ctx.setLineDash([]);
        ctx.beginPath(); ctx.ellipse(tcx, tcy, brx*1.65, bry*1.65, 0, 0, Math.PI*2); ctx.stroke();
        ctx.fillStyle = "rgba(16,185,129,0.75)"; ctx.fillRect(tcx+brx*1.65, tcy-bry*1.65-18, 96, 16);
        ctx.fillStyle="#fff"; ctx.font="bold 9px monospace"; ctx.textAlign="left";
        ctx.fillText("PTV 60.0 Gy", tcx+brx*1.65+4, tcy-bry*1.65-5);
        ctx.restore();
      }
      // CTV blue dashed
      if (contours?.ctv) {
        ctx.save(); ctx.strokeStyle="#3B82F6"; ctx.lineWidth=2; ctx.setLineDash([4,3]);
        ctx.beginPath(); ctx.ellipse(tcx, tcy, brx*1.3, bry*1.3, 0, 0, Math.PI*2); ctx.stroke();
        ctx.restore();
      }
      // GTV red
      if (contours?.gtv) {
        ctx.save();
        ctx.fillStyle="rgba(239,68,68,0.28)"; ctx.strokeStyle="#EF4444"; ctx.lineWidth=2.5; ctx.setLineDash([]);
        ctx.beginPath(); ctx.ellipse(tcx, tcy, brx, bry, 0, 0, Math.PI*2); ctx.fill(); ctx.stroke();
        ctx.fillStyle="#fff"; ctx.font="bold 10px monospace"; ctx.textAlign="center";
        ctx.fillText(`GTV ${(24.2*sizeMult).toFixed(1)} cm³`, tcx, tcy+4);
        ctx.restore();
      }
      // OAR yellow rings
      if (contours?.oars) {
        const [l1, l2] = getOarLabels(activeScan);
        const or1 = Math.max(8, brx*0.55); const or2 = Math.max(6, brx*0.40);
        const o1x = tcx - brx*1.8, o1y = tcy + bry*2.0;
        const o2x = tcx + brx*1.5, o2y = tcy - bry*1.8;
        const drawOar = (ox, oy, or_, lbl) => {
          ctx.save();
          ctx.fillStyle="rgba(245,158,11,0.20)"; ctx.strokeStyle="#F59E0B"; ctx.lineWidth=2; ctx.setLineDash([]);
          ctx.beginPath(); ctx.arc(ox,oy,or_,0,Math.PI*2); ctx.fill(); ctx.stroke();
          ctx.setLineDash([3,3]); ctx.strokeStyle="rgba(245,158,11,0.5)"; ctx.lineWidth=1;
          ctx.beginPath(); ctx.moveTo(ox,oy); ctx.lineTo(tcx,tcy); ctx.stroke();
          ctx.setLineDash([]); ctx.fillStyle="#FDE68A"; ctx.font="bold 8px monospace"; ctx.textAlign="center";
          ctx.fillText(lbl, ox, oy+4);
          ctx.restore();
        };
        drawOar(o1x,o1y,or1,l1); drawOar(o2x,o2y,or2,l2);
      }
      // Crosshair
      ctx.save(); ctx.strokeStyle="#60A5FA"; ctx.lineWidth=1.5; ctx.globalAlpha=0.9; ctx.setLineDash([]);
      ctx.beginPath(); ctx.moveTo(tcx-20,tcy); ctx.lineTo(tcx-7,tcy); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(tcx+7, tcy); ctx.lineTo(tcx+20,tcy); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(tcx,tcy-20); ctx.lineTo(tcx,tcy-7); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(tcx,tcy+7);  ctx.lineTo(tcx,tcy+20); ctx.stroke();
      ctx.fillStyle="#60A5FA"; ctx.beginPath(); ctx.arc(tcx,tcy,3,0,Math.PI*2); ctx.fill();
      if (isCustom) { ctx.fillStyle="#FCD34D"; ctx.font="bold 9px monospace"; ctx.textAlign="left"; ctx.fillText("Custom Target", tcx+10, tcy-8); }
      ctx.restore();
    } else {
      ctx.fillStyle="#334155"; ctx.font="13px sans-serif"; ctx.textAlign="center";
      ctx.fillText("Upload a scan to view the DICOM canvas", W/2, H/2-10);
      ctx.fillStyle="#64748B"; ctx.font="11px sans-serif";
      ctx.fillText("PNG / JPEG images supported", W/2, H/2+14);
    }

    // ── Ruler ─────────────────────────────────────────────────────────────
    if (ruler && rulerStep >= 1) {
      ctx.save(); ctx.strokeStyle="#FACC15"; ctx.lineWidth=1.5; ctx.setLineDash([5,3]);
      ctx.beginPath(); ctx.moveTo(ruler.x1,ruler.y1);
      if (rulerStep===2) ctx.lineTo(ruler.x2,ruler.y2);
      ctx.stroke();
      ctx.fillStyle="#FACC15"; ctx.setLineDash([]);
      ctx.beginPath(); ctx.arc(ruler.x1,ruler.y1,4,0,Math.PI*2); ctx.fill();
      if (rulerStep===2) {
        ctx.beginPath(); ctx.arc(ruler.x2,ruler.y2,4,0,Math.PI*2); ctx.fill();
        const px = Math.hypot(ruler.x2-ruler.x1,ruler.y2-ruler.y1);
        const mm = (px*0.26).toFixed(1);
        const mx=(ruler.x1+ruler.x2)/2, my=(ruler.y1+ruler.y2)/2-10;
        ctx.fillStyle="rgba(0,0,0,0.7)"; ctx.fillRect(mx-30,my-13,62,17);
        ctx.fillStyle="#FACC15"; ctx.font="bold 10px monospace"; ctx.textAlign="center";
        ctx.fillText(`${mm} mm`, mx, my);
      }
      ctx.restore();
    }

    // ── HUD ───────────────────────────────────────────────────────────────
    ctx.save(); ctx.fillStyle="rgba(15,23,42,0.82)"; ctx.fillRect(8,8,164,84);
    ctx.font="10px monospace"; ctx.textAlign="left";
    ctx.fillStyle="#CBD5E1"; ctx.fillText(`PATIENT:  ${activeScan?.patient_id||"PT-9981"}`, 14,24);
    ctx.fillStyle="#93C5FD"; ctx.fillText(`DIAGNOSIS: ${activeScan?.diagnosis||"Glioblastoma"}`, 14,38);
    ctx.fillStyle="#CBD5E1"; ctx.fillText(`SLICE:    ${currentSlice} / 30`, 14,52);
    ctx.fillStyle="#F87171"; ctx.fillText(`GTV VOL:  ${(24.2*sizeMult).toFixed(1)} cm³`, 14,66);
    ctx.fillStyle = isCustom ? "#FCD34D" : "#34D399";
    ctx.fillText(isCustom ? "TARGET: MANUAL" : "TARGET: AI AUTO", 14,80);
    ctx.restore();

    ctx.save(); ctx.fillStyle="rgba(15,23,42,0.82)"; ctx.fillRect(W-150, H-46, 142, 38);
    ctx.font="10px monospace"; ctx.textAlign="left";
    ctx.fillStyle="#93C5FD"; ctx.fillText(`W: ${s.ww}  L: ${s.wl}`, W-144, H-28);
    ctx.fillStyle="#34D399"; ctx.fillText(`ZOOM: ${Math.round(s.zoom*100)}%  SLICE: ${currentSlice}`, W-144, H-14);
    ctx.restore();
  }, [activeScan, contours, targetPos, isCustom, ruler, rulerStep, currentSlice, sizeMult, imageLayout]);

  // ── Effects ──────────────────────────────────────────────────────────────
  useEffect(() => {
    const { ww, wl } = getPresetWL(activePreset);
    stateRef.current.ww = ww; stateRef.current.wl = wl;
    setWwDisplay(ww); setWlDisplay(wl); drawFrame();
  }, [activePreset, drawFrame]);

  useEffect(() => {
    stateRef.current.pan={x:0,y:0}; stateRef.current.zoom=1.0;
    setZoom(1.0); setTargetPos(null); setIsCustom(false); setRuler(null); setRulerStep(0); setShowHint(true);
  }, [activeScan]);

  useEffect(() => {
    const src = activeScan?.raw_scan_b64
      ? `data:image/png;base64,${activeScan.raw_scan_b64}`
      : activeScan?.highlight_b64
      ? `data:image/png;base64,${activeScan.highlight_b64}`
      : activeScan?.segmentation_mask_b64
      ? `data:image/png;base64,${activeScan.segmentation_mask_b64}`
      : null;
    if (!src) { imgRef.current = null; drawFrame(); return; }
    const img = new Image(); img.onload = () => { imgRef.current = img; drawFrame(); }; img.src = src;
  }, [activeScan, drawFrame]);

  useEffect(() => { drawFrame(); }, [drawFrame, contours, currentSlice, ruler, rulerStep]);

  useEffect(() => {
    const el = containerRef.current; if (!el) return;
    const ro = new ResizeObserver(() => {
      const c = canvasRef.current; if (!c) return;
      c.width = el.clientWidth; c.height = el.clientHeight; drawFrame();
    });
    ro.observe(el); return () => ro.disconnect();
  }, [drawFrame]);

  // ── Pointer events ────────────────────────────────────────────────────────
  const onPointerDown = (e) => {
    e.preventDefault();
    const s = stateRef.current; const { x, y } = canvasXY(e);
    s.dragging=true; s.dragStart={x,y}; s.panStart={...s.pan}; s.wwStart=s.ww; s.wlStart=s.wl;
    s.rightDrag = e.button === 2;

    if (activeTool===TOOL_RULER) {
      if (rulerStep===0||rulerStep===2) { setRuler({x1:x,y1:y,x2:x,y2:y}); setRulerStep(1); }
      else if (rulerStep===1) { setRuler(r=>({...r,x2:x,y2:y})); setRulerStep(2); }
      s.dragging=false; return;
    }
    if (activeTool===TOOL_TARGET && !s.rightDrag) {
      const lay = imageLayout(); if (!lay) return;
      const rx=(x-lay.drawX)/lay.drawW; const ry=(y-lay.drawY)/lay.drawH;
      if (rx>=0&&rx<=1&&ry>=0&&ry<=1) { setTargetPos({rx,ry}); setIsCustom(true); setShowHint(false); }
      s.dragging=false; return;
    }
    canvasRef.current.setPointerCapture(e.pointerId);
  };

  const onPointerMove = (e) => {
    const s = stateRef.current; if (!s.dragging) return;
    const { x, y } = canvasXY(e); const dx=x-s.dragStart.x; const dy=y-s.dragStart.y;
    if (s.rightDrag || e.buttons===2) {
      s.ww = Math.max(1, Math.round(s.wwStart + dx*8));
      s.wl = Math.round(s.wlStart - dy*4);
      setWwDisplay(s.ww); setWlDisplay(s.wl);
    } else {
      s.pan.x=s.panStart.x+dx; s.pan.y=s.panStart.y+dy;
    }
    drawFrame();
  };

  const onPointerUp = () => { stateRef.current.dragging=false; };

  const onWheel = (e) => {
    e.preventDefault();
    const s=stateRef.current; const { x, y }=canvasXY(e);
    const delta = e.deltaY>0 ? 0.9 : 1.1;
    const newZ  = Math.max(0.2, Math.min(8, s.zoom*delta));
    const c=canvasRef.current; const cx=c.width/2; const cy=c.height/2;
    s.pan.x = x - (x-s.pan.x-cx)*(newZ/s.zoom) - cx;
    s.pan.y = y - (y-s.pan.y-cy)*(newZ/s.zoom) - cy;
    s.zoom=newZ; setZoom(newZ); drawFrame();
  };

  const resetView = () => {
    const s=stateRef.current; s.pan={x:0,y:0}; s.zoom=1.0;
    const {ww,wl}=getPresetWL(activePreset); s.ww=ww; s.wl=wl;
    setZoom(1.0); setWwDisplay(ww); setWlDisplay(wl);
    setTargetPos(null); setIsCustom(false); setRuler(null); setRulerStep(0); setShowHint(true);
    drawFrame();
  };

  const tools = [
    { id:TOOL_TARGET, icon:<Target className="w-4 h-4"/>, label:"Snap Target", color:"text-blue-400"  },
    { id:TOOL_PAN,    icon:<Move   className="w-4 h-4"/>, label:"Pan",         color:"text-slate-300" },
    { id:TOOL_RULER,  icon:<Ruler  className="w-4 h-4"/>, label:"Ruler (mm)", color:"text-yellow-400"},
  ];

  return (
    <div className="bg-slate-950 border border-slate-800 rounded-2xl p-4 text-white shadow-2xl space-y-3">

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-slate-800 pb-3 gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="bg-blue-500/20 text-blue-400 border border-blue-500/30 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider">CareAI Canvas Viewer</span>
            <span className="bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 px-2 py-0.5 rounded-full text-[10px] font-semibold">
              {activeScan?.raw_scan_b64 ? 'Original scan' : 'AI preview'}
            </span>
            <span className="text-xs text-slate-400 font-mono">Slice: {currentSlice}/30</span>
          </div>
          <h3 className="text-sm font-bold text-white mt-1">
            {activeScan?.file_name||"Brain_CT_Volume.dcm"}
            <span className="text-slate-400 font-normal ml-2">({activeScan?.scan_type||"Axial Brain Protocol"})</span>
          </h3>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <div className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-[10px] font-mono">
            <span className="text-blue-400 font-bold">W:{wwDisplay}</span>
            <span className="text-slate-500 mx-1">|</span>
            <span className="text-cyan-400 font-bold">L:{wlDisplay}</span>
            <span className="text-slate-500 mx-1">|</span>
            <span className="text-emerald-400 font-bold">{Math.round(zoom*100)}%</span>
          </div>
          {isCustom && (
            <button onClick={()=>{setTargetPos(null);setIsCustom(false);setShowHint(true);drawFrame();}}
              className="flex items-center gap-1 px-2.5 py-1.5 bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-400 rounded-lg text-[11px] font-semibold transition-colors">
              <Target className="w-3.5 h-3.5"/><span>Reset Target</span>
            </button>
          )}
          <button onClick={resetView} className="p-2 bg-slate-900 hover:bg-slate-800 border border-slate-800 rounded-lg text-slate-300 hover:text-white transition-colors" title="Reset View">
            <RotateCcw className="w-4 h-4"/>
          </button>
        </div>
      </div>

      {/* Hint */}
      {showHint && (
        <div className="flex items-start gap-2 bg-blue-500/10 border border-blue-500/25 rounded-lg px-3 py-2 text-[11px] text-blue-300">
          <Info className="w-4 h-4 text-blue-400 shrink-0 mt-0.5"/>
          <span><b className="text-blue-200">How to use:</b> Select <b>Snap Target</b> then click on the lesion. <b>Scroll</b> to zoom. <b>Left-drag</b> to pan. <b>Right-drag</b> to adjust Window/Level live.</span>
        </div>
      )}

      {/* Toolbar */}
      <div className="flex items-center gap-2 bg-slate-900/60 border border-slate-800 rounded-xl px-3 py-2 flex-wrap">
        <span className="text-[10px] text-slate-500 font-semibold uppercase mr-1">Tools:</span>
        {tools.map(t=>(
          <button key={t.id} onClick={()=>setActiveTool(t.id)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[11px] font-semibold border transition-all ${
              activeTool===t.id
                ? "bg-blue-600/30 border-blue-500/60 text-blue-300"
                : "bg-slate-800 border-slate-700 text-slate-400 hover:text-white hover:border-slate-600"
            }`}>
            <span className={activeTool===t.id?"text-blue-300":t.color}>{t.icon}</span>
            <span>{t.label}</span>
          </button>
        ))}
        <div className="ml-auto flex items-center gap-2">
          {ruler&&rulerStep===2&&(
            <button onClick={()=>{setRuler(null);setRulerStep(0);drawFrame();}}
              className="text-[10px] text-yellow-400 hover:text-yellow-300 border border-yellow-600/40 rounded px-2 py-1">Clear Ruler</button>
          )}
          <span className="text-[10px] text-slate-500 font-mono">Right-drag = W/L</span>
        </div>
      </div>

      {/* Canvas */}
      <div ref={containerRef} className="relative rounded-xl overflow-hidden border border-slate-700 shadow-inner" style={{height:"400px"}}>
        <canvas ref={canvasRef} width={800} height={400}
          className="w-full h-full block"
          style={{cursor:activeTool===TOOL_TARGET?"crosshair":activeTool===TOOL_RULER?"cell":"grab"}}
          onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp}
          onWheel={onWheel} onContextMenu={e=>e.preventDefault()}/>
        <div className="absolute bottom-2 left-1/2 -translate-x-1/2 bg-slate-900/75 border border-slate-700 rounded-lg px-3 py-1 text-[10px] text-slate-400 pointer-events-none whitespace-nowrap">
          🎯 Click lesion to align contours &nbsp;·&nbsp; 🖱 Right-drag = W/L &nbsp;·&nbsp; ⚙ Scroll = Zoom
        </div>
      </div>

      {/* Sliders */}
      <div className="bg-slate-900 border border-slate-800 p-3 rounded-xl flex flex-col sm:flex-row items-center justify-between gap-4 text-xs">
        <div className="flex items-center gap-3 w-full sm:w-auto">
          <span className="text-slate-400 font-semibold whitespace-nowrap">Slice:</span>
          <input type="range" min="1" max="30" value={currentSlice} onChange={e=>setCurrentSlice(parseInt(e.target.value))}
            className="w-full sm:w-44 h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500"/>
          <span className="font-mono text-blue-400 font-bold">{currentSlice} / 30</span>
        </div>
        <div className="flex items-center gap-4 w-full sm:w-auto justify-end flex-wrap">
          <div className="flex items-center gap-2">
            <span className="text-slate-400 font-semibold text-[11px]">Window:</span>
            <input type="range" min="1" max="3000" value={wwDisplay}
              onChange={e=>{const v=parseInt(e.target.value);stateRef.current.ww=v;setWwDisplay(v);drawFrame();}}
              className="w-20 h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500"/>
            <span className="text-slate-400 text-[10px] w-10">{wwDisplay}</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-slate-400 font-semibold text-[11px]">Level:</span>
            <input type="range" min="-1024" max="1024" value={wlDisplay}
              onChange={e=>{const v=parseInt(e.target.value);stateRef.current.wl=v;setWlDisplay(v);drawFrame();}}
              className="w-20 h-1.5 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-cyan-500"/>
            <span className="text-slate-400 text-[10px] w-10">{wlDisplay}</span>
          </div>
          <button onClick={resetView} className="p-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-md transition-colors" title="Reset all">
            <RotateCcw className="w-3.5 h-3.5"/>
          </button>
        </div>
      </div>
    </div>
  );
}

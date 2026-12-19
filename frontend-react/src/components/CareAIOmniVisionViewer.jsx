import React, { useEffect, useMemo, useRef, useState } from 'react';
import dicomParser from 'dicom-parser';
import { Minus, Plus, RotateCcw, ScanLine } from 'lucide-react';

let engineSequence = 0;
let cornerstoneInitPromise = globalThis.__careAICornerstoneInitPromise || null;
let cornerstoneRuntime = globalThis.__careAICornerstoneRuntime || null;

function initializeDicomViewer() {
  if (!cornerstoneInitPromise) {
    cornerstoneInitPromise = Promise.all([
      import('@cornerstonejs/core'),
      import('@cornerstonejs/dicom-image-loader')
    ]).then(async ([core, dicomImageLoader]) => {
      await core.init();
      await dicomImageLoader.init({ maxWebWorkers: 1 });
      return { core, dicomImageLoader };
    });
    globalThis.__careAICornerstoneInitPromise = cornerstoneInitPromise;
  }
  return cornerstoneInitPromise.then((runtime) => {
    cornerstoneRuntime = runtime;
    globalThis.__careAICornerstoneRuntime = runtime;
    return runtime;
  });
}

function parseNumberValues(value) {
  if (!value) return null;
  const values = value.split('\\').map(Number);
  return values.every(Number.isFinite) ? values : null;
}

function getSlicePosition(dataset) {
  const orientation = parseNumberValues(dataset.string('x00200037'));
  const position = parseNumberValues(dataset.string('x00200032'));
  if (orientation?.length === 6 && position?.length === 3) {
    const normal = [
      orientation[1] * orientation[5] - orientation[2] * orientation[4],
      orientation[2] * orientation[3] - orientation[0] * orientation[5],
      orientation[0] * orientation[4] - orientation[1] * orientation[3]
    ];
    return normal.reduce((sum, value, index) => sum + value * position[index], 0);
  }
  const location = dataset.floatString('x00201041');
  return Number.isFinite(location) ? location : null;
}

function compareInstances(a, b) {
  if (a.position != null && b.position != null && a.position !== b.position) {
    return a.position - b.position;
  }
  if (a.instanceNumber != null && b.instanceNumber != null && a.instanceNumber !== b.instanceNumber) {
    return a.instanceNumber - b.instanceNumber;
  }
  return a.file.name.localeCompare(b.file.name, undefined, { numeric: true, sensitivity: 'base' });
}

function firstNumber(value, fallback) {
  const number = Array.isArray(value) ? Number(value[0]) : Number(value);
  return Number.isFinite(number) ? number : fallback;
}

function getDicomWindow(image) {
  if (!image) return null;
  const min = Number.isFinite(image.minPixelValue) ? image.minPixelValue : 0;
  const max = Number.isFinite(image.maxPixelValue) ? image.maxPixelValue : 255;
  return {
    center: firstNumber(image.windowCenter, (min + max) / 2),
    width: Math.max(1, firstNumber(image.windowWidth, max - min)),
    min,
    max
  };
}

function normalizeFileMeta(file, bytes, dataset) {
  if (dataset.elements.x00020000 || bytes.length < 132) return file;
  if (String.fromCharCode(...bytes.subarray(128, 132)) !== 'DICM') return file;

  const firstDatasetElement = Object.values(dataset.elements)
    .filter((element) => !element.tag.startsWith('x0002'))
    .sort((a, b) => a.dataOffset - b.dataOffset)[0];
  if (!firstDatasetElement) return file;

  const longVr = new Set(['OB', 'OD', 'OF', 'OL', 'OV', 'OW', 'SQ', 'SV', 'UC', 'UN', 'UR', 'UT', 'UV']);
  const headerLength = longVr.has(firstDatasetElement.vr) ? 12 : 8;
  const datasetOffset = firstDatasetElement.dataOffset - headerLength;
  if (datasetOffset <= 132 || datasetOffset > bytes.length) return file;

  const fileMetaLength = datasetOffset - 132;
  const repairedHeader = new Uint8Array(12);
  repairedHeader.set([0x02, 0x00, 0x00, 0x00, 0x55, 0x4c, 0x04, 0x00]);
  new DataView(repairedHeader.buffer).setUint32(8, fileMetaLength, true);

  return new File([bytes.subarray(0, 132), repairedHeader, bytes.subarray(132)], file.name, {
    type: file.type || 'application/dicom',
    lastModified: file.lastModified
  });
}

function releaseImageIds(imageIds) {
  imageIds.forEach((imageId) => {
    const fileIndex = Number(imageId.slice('dicomfile:'.length));
    if (Number.isInteger(fileIndex)) cornerstoneRuntime?.dicomImageLoader.wadouri.fileManager.remove(fileIndex);
  });
}

export default function CareAIOmniVisionViewer({
  activeScan,
  activePreset,
  setActivePreset,
  dicomFiles = [],
  onSliceChange
}) {
  const viewportRef = useRef(null);
  const engineRef = useRef(null);
  const dragRef = useRef(null);
  const onSliceChangeRef = useRef(onSliceChange);
  const activePresetRef = useRef(activePreset);
  const engineId = useMemo(() => `careai-dicom-engine-${++engineSequence}`, []);
  const viewportId = `${engineId}-stack`;
  const [seriesGroups, setSeriesGroups] = useState([]);
  const [activeSeriesUid, setActiveSeriesUid] = useState('');
  const [currentIndex, setCurrentIndex] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [windowLevel, setWindowLevel] = useState(null);
  const [loading, setLoading] = useState(false);
  const [viewerError, setViewerError] = useState('');

  useEffect(() => {
    onSliceChangeRef.current = onSliceChange;
  }, [onSliceChange]);

  useEffect(() => {
    activePresetRef.current = activePreset;
    const viewport = engineRef.current?.getViewport(viewportId);
    if (!viewport) return;
    viewport.setProperties({ invert: activePreset === 'inverted' });
    viewport.render();
  }, [activePreset, viewportId]);

  useEffect(() => {
    let cancelled = false;
    const imageIdsToRelease = [];

    const loadSeries = async () => {
      setSeriesGroups([]);
      setActiveSeriesUid('');
      setCurrentIndex(0);
      setViewerError('');
      if (!dicomFiles.length) return;

      setLoading(true);
      const groups = new Map();
      let rejectedMultiframe = 0;
      let unreadable = 0;

      try {
        const runtime = await initializeDicomViewer();
        for (const file of dicomFiles) {
          if (cancelled) return;

          try {
            const bytes = new Uint8Array(await file.arrayBuffer());
            const dataset = dicomParser.parseDicom(bytes, { untilTag: 'x7fe00010' });
            const numberOfFrames = Number(dataset.intString('x00280008') || 1);
            if (numberOfFrames > 1) {
              rejectedMultiframe += 1;
              continue;
            }
            const loaderFile = normalizeFileMeta(file, bytes, dataset);
            const imageId = runtime.dicomImageLoader.wadouri.fileManager.add(loaderFile);
            imageIdsToRelease.push(imageId);

            const seriesUid = dataset.string('x0020000e') || 'single-series';
            const group = groups.get(seriesUid) || {
              uid: seriesUid,
              description: dataset.string('x0008103e') || 'DICOM series',
              modality: dataset.string('x00080060') || 'Unknown',
              rows: dataset.uint16('x00280010'),
              columns: dataset.uint16('x00280011'),
              instances: []
            };
            const instanceNumber = dataset.intString('x00200013');
            group.instances.push({
              file,
              imageId,
              position: getSlicePosition(dataset),
              instanceNumber: Number.isFinite(instanceNumber) ? instanceNumber : null
            });
            groups.set(seriesUid, group);
          } catch {
            unreadable += 1;
          }
        }

        if (cancelled) return;
        const parsedGroups = Array.from(groups.values())
          .map((group) => ({
            ...group,
            instances: group.instances.sort(compareInstances)
          }))
          .filter((group) => group.instances.length > 0);

        if (!parsedGroups.length) {
          const detail = rejectedMultiframe
            ? 'This viewer supports single-frame DICOM series. Export the multi-frame study as individual slice files.'
            : 'No readable DICOM images were found. Choose a folder or files from one DICOM study.';
          setViewerError(detail);
          return;
        }

        setSeriesGroups(parsedGroups);
        setActiveSeriesUid(parsedGroups[0].uid);
        if (unreadable || rejectedMultiframe) {
          setViewerError(
            `${unreadable ? `${unreadable} unreadable file(s) skipped. ` : ''}` +
            `${rejectedMultiframe ? `${rejectedMultiframe} multi-frame file(s) skipped.` : ''}`
          );
        }
      } catch (error) {
        setViewerError(error?.message || 'Unable to prepare the DICOM series.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    loadSeries();
    return () => {
      cancelled = true;
      releaseImageIds(imageIdsToRelease);
    };
  }, [dicomFiles]);

  useEffect(() => {
    let cancelled = false;
    const viewportElement = viewportRef.current;
    if (!viewportElement) return undefined;

    const setup = async () => {
      try {
        const runtime = await initializeDicomViewer();
        if (cancelled || !viewportRef.current) return;

        const engine = new runtime.core.RenderingEngine(engineId);
        engineRef.current = engine;
        engine.enableElement({
          viewportId,
          type: runtime.core.Enums.ViewportType.STACK,
          element: viewportRef.current,
          defaultOptions: { background: [0, 0, 0] }
        });
        engine.renderViewports([viewportId]);

        const resizeObserver = new ResizeObserver(() => engine.resize(true, true));
        resizeObserver.observe(viewportRef.current);
        viewportRef.current.dataset.resizeObserverId = engineId;
        engineRef.current.resizeObserver = resizeObserver;
      } catch (error) {
        if (!cancelled) setViewerError(error?.message || 'The DICOM viewer could not be initialized.');
      }
    };

    setup();
    return () => {
      cancelled = true;
      engineRef.current?.resizeObserver?.disconnect();
      engineRef.current?.destroy();
      engineRef.current = null;
    };
  }, [engineId, viewportId]);

  useEffect(() => {
    let cancelled = false;
    const group = seriesGroups.find((entry) => entry.uid === activeSeriesUid);
    const engine = engineRef.current;
    if (!group || !engine) return undefined;

    const setStack = async () => {
      try {
        setLoading(true);
        await initializeDicomViewer();
        const image = await cornerstoneRuntime.core.imageLoader.loadAndCacheImage(group.instances[0].imageId);
        if (cancelled) return;
        const viewport = engine.getViewport(viewportId);
        await viewport.setStack(group.instances.map((instance) => instance.imageId), 0);
        if (cancelled) return;
        viewport.setProperties({ invert: activePresetRef.current === 'inverted' });
        viewport.render();
        setCurrentIndex(0);
        setZoom(viewport.getZoom());
        setWindowLevel(getDicomWindow(image));
        onSliceChangeRef.current?.(group.instances[0].file);
      } catch (error) {
        if (!cancelled) {
          setViewerError(error?.message || 'Unable to display this DICOM series.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    setStack();
    return () => {
      cancelled = true;
    };
  }, [activeSeriesUid, seriesGroups, viewportId]);

  const activeSeries = seriesGroups.find((group) => group.uid === activeSeriesUid);
  const sliceCount = activeSeries?.instances.length || 0;
  const imageSource = activeScan?.raw_scan_b64
    ? `data:image/png;base64,${activeScan.raw_scan_b64}`
    : null;

  const showSlice = async (nextIndex) => {
    const boundedIndex = Math.max(0, Math.min(sliceCount - 1, nextIndex));
    const viewport = engineRef.current?.getViewport(viewportId);
    if (!viewport || !activeSeries || boundedIndex === currentIndex) return;

    try {
      await viewport.setImageIdIndex(boundedIndex);
      viewport.render();
      setCurrentIndex(boundedIndex);
      const image = await cornerstoneRuntime.core.imageLoader.loadAndCacheImage(
        activeSeries.instances[boundedIndex].imageId
      );
      setWindowLevel(getDicomWindow(image));
      onSliceChangeRef.current?.(activeSeries.instances[boundedIndex].file);
    } catch (error) {
      setViewerError(error?.message || 'Unable to display the selected DICOM slice.');
    }
  };

  const adjustZoom = (amount) => {
    const viewport = engineRef.current?.getViewport(viewportId);
    if (!viewport) return;
    const nextZoom = Math.max(1, Math.min(4, viewport.getZoom() + amount));
    viewport.setZoom(nextZoom);
    viewport.render();
    setZoom(nextZoom);
  };

  const adjustWindow = (key, value) => {
    const viewport = engineRef.current?.getViewport(viewportId);
    if (!viewport || !windowLevel) return;
    const nextWindow = { ...windowLevel, [key]: Number(value) };
    setWindowLevel(nextWindow);
    viewport.setProperties({
      voiRange: {
        lower: nextWindow.center - nextWindow.width / 2,
        upper: nextWindow.center + nextWindow.width / 2
      }
    });
    viewport.render();
  };

  const resetView = () => {
    const viewport = engineRef.current?.getViewport(viewportId);
    if (!viewport) return;
    viewport.resetCamera();
    viewport.render();
    setZoom(viewport.getZoom());
  };

  const handleWheel = (event) => {
    if (!sliceCount) return;
    event.preventDefault();
    const delta = event.deltaY > 0 ? 1 : -1;
    showSlice(currentIndex + delta);
  };

  const handlePointerDown = (event) => {
    if (event.button !== 0 || !engineRef.current || zoom <= 1) return;
    const viewport = engineRef.current.getViewport(viewportId);
    dragRef.current = {
      x: event.clientX,
      y: event.clientY,
      pan: viewport.getPan()
    };
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const handlePointerMove = (event) => {
    if (!dragRef.current) return;
    const viewport = engineRef.current?.getViewport(viewportId);
    if (!viewport) return;
    viewport.setPan([
      dragRef.current.pan[0] + event.clientX - dragRef.current.x,
      dragRef.current.pan[1] + event.clientY - dragRef.current.y
    ]);
    viewport.render();
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-800 bg-[#0d1523] text-white shadow-xl">
      <header className="flex flex-col gap-4 border-b border-white/10 bg-gradient-to-r from-[#151f31] to-[#101827] px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
        <div className="flex min-w-0 items-center gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-cyan-300/20 bg-cyan-300/10 text-cyan-200">
            <ScanLine className="h-5 w-5" />
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[10px] font-bold uppercase tracking-[0.18em] text-cyan-200">DICOM series review</span>
              <span className="rounded-full border border-emerald-300/20 bg-emerald-300/10 px-2 py-0.5 text-[9px] font-bold uppercase tracking-wide text-emerald-200">
                {sliceCount ? 'DICOM loaded' : 'Ready for DICOM'}
              </span>
            </div>
            <h2 className="mt-1 truncate text-sm font-semibold text-white">
              {activeSeries?.description || activeScan?.file_name || 'Choose a DICOM series below'}
            </h2>
          </div>
        </div>

        <div className="flex items-center gap-2 self-start rounded-xl border border-white/10 bg-black/20 p-1.5 sm:self-auto">
          <button type="button" onClick={() => adjustZoom(-0.25)} disabled={!sliceCount || zoom <= 1} aria-label="Zoom out" className="rounded-lg p-2 text-slate-300 hover:bg-white/10 disabled:opacity-40">
            <Minus className="h-4 w-4" />
          </button>
          <span className="min-w-12 text-center font-mono text-xs text-slate-300">{Math.round(zoom * 100)}%</span>
          <button type="button" onClick={() => adjustZoom(0.25)} disabled={!sliceCount || zoom >= 4} aria-label="Zoom in" className="rounded-lg p-2 text-slate-300 hover:bg-white/10 disabled:opacity-40">
            <Plus className="h-4 w-4" />
          </button>
          <button type="button" onClick={resetView} disabled={!sliceCount} aria-label="Reset viewer" title="Reset zoom and pan" className="rounded-lg p-2 text-slate-300 hover:bg-white/10 disabled:opacity-40">
            <RotateCcw className="h-4 w-4" />
          </button>
        </div>
      </header>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_230px]">
        <div className="min-w-0 border-b border-white/10 p-3 sm:p-5 xl:border-b-0 xl:border-r">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-300">
              <ScanLine className="h-3.5 w-3.5 text-cyan-300" />
              DICOM stack viewport
            </div>
            <div className="flex items-center gap-2">
              {seriesGroups.length > 1 && (
                <select
                  aria-label="DICOM series"
                  value={activeSeriesUid}
                  onChange={(event) => setActiveSeriesUid(event.target.value)}
                  className="max-w-48 rounded-lg border border-white/10 bg-[#172235] px-2.5 py-1.5 text-xs text-white outline-none focus:border-cyan-300/60"
                >
                  {seriesGroups.map((group) => (
                    <option key={group.uid} value={group.uid}>
                      {group.description} ({group.instances.length})
                    </option>
                  ))}
                </select>
              )}
              <label className="flex items-center gap-2 text-[11px] text-slate-400">
                Display
                <select
                  value={activePreset}
                  onChange={(event) => setActivePreset(event.target.value)}
                  className="rounded-lg border border-white/10 bg-[#172235] px-2.5 py-1.5 text-xs text-white outline-none focus:border-cyan-300/60"
                >
                  <option value="standard">Standard</option>
                  <option value="inverted">Inverted</option>
                </select>
              </label>
            </div>
          </div>

          {sliceCount > 0 && windowLevel && (
            <div className="mb-3 grid grid-cols-1 gap-3 rounded-lg border border-white/10 bg-white/[0.03] p-3 sm:grid-cols-2">
              <label className="text-[10px] font-medium text-slate-400">
                Window width: {Math.round(windowLevel.width)}
                <input
                  type="range"
                  min="1"
                  max={Math.max(1, Math.ceil(windowLevel.max - windowLevel.min))}
                  step="1"
                  value={Math.min(windowLevel.width, Math.max(1, windowLevel.max - windowLevel.min))}
                  onChange={(event) => adjustWindow('width', event.target.value)}
                  aria-label="DICOM window width"
                  className="mt-1 block w-full accent-cyan-400"
                />
              </label>
              <label className="text-[10px] font-medium text-slate-400">
                Window center: {Math.round(windowLevel.center)}
                <input
                  type="range"
                  min={Math.floor(windowLevel.min)}
                  max={Math.ceil(windowLevel.max)}
                  step="1"
                  value={Math.min(windowLevel.max, Math.max(windowLevel.min, windowLevel.center))}
                  onChange={(event) => adjustWindow('center', event.target.value)}
                  aria-label="DICOM window center"
                  className="mt-1 block w-full accent-cyan-400"
                />
              </label>
            </div>
          )}

          <div
            ref={viewportRef}
            onWheel={handleWheel}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={() => { dragRef.current = null; }}
            onPointerCancel={() => { dragRef.current = null; }}
            className={`relative mx-auto h-[min(65vh,660px)] min-h-[380px] w-full overflow-hidden rounded-xl border border-white/10 bg-black ${
              zoom > 1 ? 'cursor-grab active:cursor-grabbing' : 'cursor-default'
            }`}
            aria-label="DICOM stack viewport. Use the mouse wheel or slice slider to browse slices."
          >
            {imageSource && !sliceCount && (
              <img src={imageSource} alt="Uploaded scan preview" className="pointer-events-none absolute inset-0 m-auto max-h-full max-w-full object-contain" />
            )}
            {loading && (
              <div className="absolute inset-0 z-10 flex items-center justify-center bg-black/55 text-xs text-slate-200">
                Loading DICOM images…
              </div>
            )}
            {!sliceCount && !loading && !viewerError && !imageSource && (
              <div className="absolute inset-0 flex items-center justify-center px-6 text-center text-xs text-slate-400">
                Select DICOM files or a study folder to view its slices.
              </div>
            )}
            {viewerError && (
              <p role="alert" className="absolute bottom-3 left-3 right-3 z-20 rounded-lg border border-amber-300/20 bg-black/80 px-3 py-2 text-xs text-amber-100">
                {viewerError}
              </p>
            )}
          </div>

          {sliceCount > 0 && (
            <div className="mt-3 grid grid-cols-[auto_1fr_auto] items-center gap-3">
              <button type="button" onClick={() => showSlice(currentIndex - 1)} disabled={currentIndex <= 0} className="rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-slate-200 disabled:opacity-40">
                Previous
              </button>
              <input
                type="range"
                min="0"
                max={sliceCount - 1}
                value={currentIndex}
                onChange={(event) => showSlice(Number(event.target.value))}
                aria-label="DICOM slice"
                className="w-full accent-cyan-400"
              />
              <button type="button" onClick={() => showSlice(currentIndex + 1)} disabled={currentIndex >= sliceCount - 1} className="rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-slate-200 disabled:opacity-40">
                Next
              </button>
              <span className="col-span-3 text-center font-mono text-[11px] text-slate-400">
                Slice {currentIndex + 1} / {sliceCount}
                {activeSeries?.instances[currentIndex]?.file?.name ? ` · ${activeSeries.instances[currentIndex].file.name}` : ''}
              </span>
            </div>
          )}
          {sliceCount > 0 && (
            <p className="mt-2 text-[10px] leading-4 text-slate-500">
              Scroll or use the slider to browse slices. Drag to pan while zoomed. Display inversion is visual only; this prototype is not a diagnostic-grade viewer.
            </p>
          )}
        </div>

        <aside className="space-y-4 bg-[#111b2b] p-4 sm:p-5">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500">Study details</p>
            <dl className="mt-3 space-y-3">
              <div>
                <dt className="text-[10px] text-slate-500">Modality</dt>
                <dd className="mt-0.5 text-xs font-semibold text-slate-200">{activeSeries?.modality || activeScan?.format || 'Waiting for DICOM'}</dd>
              </div>
              <div>
                <dt className="text-[10px] text-slate-500">Image dimensions</dt>
                <dd className="mt-0.5 text-xs font-semibold text-slate-200">
                  {activeSeries?.rows && activeSeries?.columns ? `${activeSeries.columns} × ${activeSeries.rows} px` : '—'}
                </dd>
              </div>
              <div>
                <dt className="text-[10px] text-slate-500">Loaded slices</dt>
                <dd className="mt-0.5 text-xs font-semibold text-slate-200">{sliceCount || '—'}</dd>
              </div>
              <div>
                <dt className="text-[10px] text-slate-500">AI classifier</dt>
                <dd className="mt-0.5 text-xs font-semibold leading-5 text-slate-200">
                  {activeScan?.model_name || 'SigLIP 2 brain MRI research model'}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-xl border border-amber-300/15 bg-amber-300/5 p-3 text-[10px] leading-4 text-amber-100/80">
            Research demonstration only. AI classification runs on one selected slice, not the full volume. The model is not clinically validated and must not guide diagnosis or treatment.
          </div>
        </aside>
      </div>
    </section>
  );
}

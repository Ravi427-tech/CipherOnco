import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle, Building2, Check, Clipboard, Download, FileText,
  KeyRound, LoaderCircle, Network, Plus, RefreshCw, ShieldCheck
} from 'lucide-react';
import {
  enrollFederatedSite,
  getFederatedBenchmarks,
  getFederatedModels,
  getFederatedRounds,
  getFederatedScanTrainingSummary,
  getFederatedSites,
  getFederatedTasks,
  rotateFederatedSiteToken,
  runFederatedBenchmark,
  runFederatedDemoRound,
  startFederatedRound,
  updateFederatedSite
} from '../services/api';

const LATEST_SYNTHETIC_RUN_KEY = 'careai-federated-latest-synthetic-run';

function messageFor(error) {
  return error.response?.data?.detail || error.message || 'Federated learning request failed.';
}

function readSavedSyntheticRun() {
  const saved = sessionStorage.getItem(LATEST_SYNTHETIC_RUN_KEY);
  if (!saved) return null;
  try {
    const result = JSON.parse(saved);
    if (
      result?.synthetic_only === true &&
      typeof result.model_version_id === 'string' &&
      Array.isArray(result.round_metrics) &&
      result.held_out_metrics
    ) {
      return result;
    }
  } catch (error) {
    console.warn('Saved synthetic federated result was unreadable and has been cleared.', error);
  }
  sessionStorage.removeItem(LATEST_SYNTHETIC_RUN_KEY);
  return null;
}

function downloadTextFile(filename, content, type) {
  const file = new Blob([content], { type });
  const url = URL.createObjectURL(file);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

function csvCell(value) {
  return `"${String(value).replaceAll('"', '""')}"`;
}

function SectionTitle({ icon: Icon, title, detail, action }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-start gap-3">
        <span className="rounded-lg bg-indigo-50 p-2 text-indigo-700"><Icon className="h-5 w-5" /></span>
        <div>
          <h2 className="text-sm font-bold text-slate-900">{title}</h2>
          <p className="mt-1 text-xs text-slate-500">{detail}</p>
        </div>
      </div>
      {action}
    </div>
  );
}

export default function FederatedLearningPage() {
  const [tasks, setTasks] = useState([]);
  const [sites, setSites] = useState([]);
  const [rounds, setRounds] = useState([]);
  const [models, setModels] = useState([]);
  const [benchmarks, setBenchmarks] = useState([]);
  const [scanTrainingSummary, setScanTrainingSummary] = useState(null);
  const [taskId, setTaskId] = useState('brain_mri_classification');
  const [siteName, setSiteName] = useState('');
  const [parameterCount, setParameterCount] = useState(52);
  const [minimumSites, setMinimumSites] = useState(2);
  const [benchmarkRepeats, setBenchmarkRepeats] = useState(3);
  const [benchmarkRounds, setBenchmarkRounds] = useState(12);
  const [benchmarkEpochs, setBenchmarkEpochs] = useState(3);
  const [newSite, setNewSite] = useState(null);
  const [demoResult, setDemoResult] = useState(readSavedSyntheticRun);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const activeSiteCount = sites.filter((site) => site.status === 'active').length;
  const demoRoundCount = Number(demoResult?.round_count) || 0;
  const completedDemoRounds = Array.isArray(demoResult?.round_metrics)
    ? Math.min(demoResult.round_metrics.length, demoRoundCount)
    : 0;
  const demoTrainingProgress = demoRoundCount > 0
    ? Math.round((completedDemoRounds / demoRoundCount) * 100)
    : 0;
  const classRecallValues = Object.values(demoResult?.held_out_metrics?.per_class_recall || {})
    .map(Number)
    .filter((recall) => Number.isFinite(recall) && recall >= 0 && recall <= 1);
  const meanClassRecall = classRecallValues.length > 0
    ? classRecallValues.reduce((sum, recall) => sum + recall, 0) / classRecallValues.length
    : null;

  const refresh = useCallback(async () => {
    try {
      const [taskResponse, siteResponse, roundResponse, modelResponse, benchmarkResponse, scanSummary] = await Promise.all([
        getFederatedTasks(),
        getFederatedSites(),
        getFederatedRounds(),
        getFederatedModels(),
        getFederatedBenchmarks(),
        getFederatedScanTrainingSummary()
      ]);
      setTasks(taskResponse.tasks);
      setSites(siteResponse);
      setRounds(roundResponse);
      setModels(modelResponse);
      setBenchmarks(benchmarkResponse);
      setScanTrainingSummary(scanSummary);
    } catch (requestError) {
      setError(messageFor(requestError));
    }
  }, []);

  useEffect(() => {
    let isCurrent = true;
    const loadInitialState = async () => {
      try {
        const [taskResponse, siteResponse, roundResponse, modelResponse, benchmarkResponse, scanSummary] = await Promise.all([
          getFederatedTasks(),
          getFederatedSites(),
          getFederatedRounds(),
          getFederatedModels(),
          getFederatedBenchmarks(),
          getFederatedScanTrainingSummary()
        ]);
        if (isCurrent) {
          setTasks(taskResponse.tasks);
          setSites(siteResponse);
          setRounds(roundResponse);
          setModels(modelResponse);
          setBenchmarks(benchmarkResponse);
          setScanTrainingSummary(scanSummary);
        }
      } catch (requestError) {
        if (isCurrent) setError(messageFor(requestError));
      }
    };
    loadInitialState();
    return () => { isCurrent = false; };
  }, []);

  const handleEnroll = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    setNotice('');
    try {
      setNewSite(await enrollFederatedSite(siteName));
      setSiteName('');
      setNotice('Site created. Copy the token now; it will not be shown again.');
      await refresh();
    } catch (requestError) {
      setError(messageFor(requestError));
    } finally {
      setBusy(false);
    }
  };

  const handleBenchmark = async () => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await runFederatedBenchmark({
        repeats: Number(benchmarkRepeats),
        rounds: Number(benchmarkRounds),
        local_epochs: Number(benchmarkEpochs)
      });
      setNotice(`Synthetic benchmark ${result.experiment_id} completed and saved.`);
      await refresh();
    } catch (requestError) {
      setError(messageFor(requestError));
    } finally {
      setBusy(false);
    }
  };

  const handleStartRound = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const created = await startFederatedRound({
        task_id: taskId,
        parameter_count: Number(parameterCount),
        minimum_sites: Number(minimumSites)
      });
      setNotice(`Round ${created.round_id} is collecting encrypted local updates.`);
      await refresh();
    } catch (requestError) {
      setError(messageFor(requestError));
    } finally {
      setBusy(false);
    }
  };

  const handleDemoRound = async () => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const completed = await runFederatedDemoRound({
        task_id: taskId,
        parameter_count: 52
      });
      const result = { ...completed, run_completed_at: new Date().toISOString() };
      sessionStorage.setItem(LATEST_SYNTHETIC_RUN_KEY, JSON.stringify(result));
      setDemoResult(result);
      setNotice(`${completed.notice} Model version ${completed.model_version_id}.`);
      await refresh();
    } catch (requestError) {
      setError(messageFor(requestError));
    } finally {
      setBusy(false);
    }
  };

  const downloadDemoJson = () => {
    if (!demoResult) return;
    downloadTextFile(
      `federated-synthetic-run-${demoResult.model_version_id}.json`,
      `${JSON.stringify({
        report_type: 'synthetic_federated_training_result',
        exported_at: new Date().toISOString(),
        result: demoResult
      }, null, 2)}\n`,
      'application/json;charset=utf-8'
    );
    setNotice('Detailed synthetic-run JSON report downloaded.');
  };

  const downloadDemoCsv = () => {
    if (!demoResult) return;
    const rows = [
      ['record_type', 'round', 'metric', 'class_name', 'value', 'model_version_id'],
      ['metadata', '', 'synthetic_only', '', demoResult.synthetic_only, demoResult.model_version_id],
      ['metadata', '', 'dataset_sha256', '', demoResult.synthetic_dataset_sha256, demoResult.model_version_id],
      ...demoResult.round_metrics.flatMap((metric) => [
        ['round', metric.round, 'held_out_accuracy', '', metric.held_out_accuracy, metric.model_version_id],
        ['round', metric.round, 'held_out_macro_f1', '', metric.held_out_macro_f1, metric.model_version_id]
      ]),
      ['final', '', 'held_out_accuracy', '', demoResult.held_out_metrics.accuracy, demoResult.model_version_id],
      ['final', '', 'held_out_macro_f1', '', demoResult.held_out_metrics.macro_f1, demoResult.model_version_id],
      ...Object.entries(demoResult.held_out_metrics.per_class_recall).map(([className, recall]) => [
        'per_class_recall', '', 'recall', className, recall, demoResult.model_version_id
      ])
    ];
    const csv = `\uFEFF${rows.map((row) => row.map(csvCell).join(',')).join('\r\n')}\r\n`;
    downloadTextFile(
      `federated-synthetic-run-${demoResult.model_version_id}.csv`,
      csv,
      'text/csv;charset=utf-8'
    );
    setNotice('Synthetic-run metrics CSV downloaded.');
  };

  const handleSiteStatus = async (site) => {
    setBusy(true);
    setError('');
    try {
      await updateFederatedSite(site.site_id, site.status === 'active' ? 'revoked' : 'active');
      await refresh();
    } catch (requestError) {
      setError(messageFor(requestError));
    } finally {
      setBusy(false);
    }
  };

  const handleRotateToken = async (site) => {
    setBusy(true);
    setError('');
    try {
      setNewSite(await rotateFederatedSiteToken(site.site_id));
      setNotice('Site token rotated. The previous credential is now invalid; copy the new token securely.');
      await refresh();
    } catch (requestError) {
      setError(messageFor(requestError));
    } finally {
      setBusy(false);
    }
  };

  const copyToken = async () => {
    await navigator.clipboard.writeText(newSite.site_token);
    setNotice('One-time site token copied to clipboard.');
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <header className="rounded-2xl border border-indigo-200 bg-gradient-to-r from-indigo-950 to-slate-900 p-6 text-white shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-indigo-300/30 bg-indigo-400/10 px-3 py-1 text-xs font-semibold text-indigo-100">
              <Network className="h-3.5 w-3.5" /> Federated learning · Research prototype
            </div>
            <h1 className="text-2xl font-bold">Train across sites without centralizing local examples</h1>
            <p className="mt-2 text-sm leading-6 text-slate-300">
              Each hospital runs its own task-specific adapter and sends only Paillier-encrypted,
              sample-weighted model parameters. The coordinator averages encrypted updates and
              creates a versioned research artifact.
            </p>
          </div>
          <ShieldCheck className="h-12 w-12 text-indigo-200" aria-hidden="true" />
        </div>
      </header>

      {(error || notice) && (
        <p role={error ? 'alert' : 'status'} className={`rounded-lg border p-3 text-sm ${error ? 'border-red-200 bg-red-50 text-red-800' : 'border-emerald-200 bg-emerald-50 text-emerald-900'}`}>
          {error || notice}
        </p>
      )}

      {newSite && (
        <section className="rounded-xl border border-amber-300 bg-amber-50 p-5">
          <div className="flex items-start gap-3">
            <KeyRound className="mt-0.5 h-5 w-5 shrink-0 text-amber-800" />
            <div className="min-w-0 flex-1">
              <h2 className="text-sm font-bold text-amber-950">Provision this credential securely</h2>
              <p className="mt-1 text-xs leading-5 text-amber-900">
                Site {newSite.site_id}. Copy the token to the site operator over an approved secure channel;
                never place it in source control, a browser URL, or a shared chat.
              </p>
              <code className="mt-3 block break-all rounded bg-white p-3 text-xs text-slate-900">{newSite.site_token}</code>
              <div className="mt-3 flex flex-wrap gap-2">
                <button type="button" onClick={copyToken} className="inline-flex items-center gap-2 rounded-md bg-amber-900 px-3 py-2 text-xs font-bold text-white">
                  <Clipboard className="h-3.5 w-3.5" /> Copy token
                </button>
                <button type="button" onClick={() => setNewSite(null)} className="rounded-md border border-amber-400 px-3 py-2 text-xs font-bold text-amber-950">
                  Dismiss
                </button>
              </div>
            </div>
          </div>
        </section>
      )}

      <section className="grid gap-5 lg:grid-cols-2">
        <article className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <SectionTitle icon={Building2} title="Participating sites" detail="Provision credentials, revoke access, and review connection metadata." />
          <form onSubmit={handleEnroll} className="flex gap-2">
            <input
              value={siteName}
              onChange={(event) => setSiteName(event.target.value)}
              maxLength={120}
              required
              aria-label="Hospital or site name"
              placeholder="Hospital or research site name"
              className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
            <button disabled={busy} className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-3 py-2 text-xs font-bold text-white disabled:opacity-50">
              <Plus className="h-4 w-4" /> Enroll site
            </button>
          </form>
          <div className="divide-y divide-slate-100">
            {sites.length === 0 ? <p className="py-4 text-xs text-slate-500">No sites enrolled.</p> : sites.map((site) => (
              <div key={site.site_id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-slate-800">{site.site_name}</p>
                  <p className="mt-0.5 text-[11px] text-slate-500">{site.site_id} · {site.last_seen_at ? `last connected ${site.last_seen_at}` : 'not connected yet'}</p>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleSiteStatus(site)}
                  aria-label={`${site.status === 'active' ? 'Revoke' : 'Reactivate'} site ${site.site_name}`}
                  className={`rounded-md px-2.5 py-1.5 text-[11px] font-bold ${site.status === 'active' ? 'bg-red-50 text-red-700' : 'bg-emerald-50 text-emerald-700'}`}
                >
                  {site.status === 'active' ? 'Revoke' : 'Reactivate'}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleRotateToken(site)}
                  className="rounded-md bg-indigo-50 px-2.5 py-1.5 text-[11px] font-bold text-indigo-700"
                >
                  Rotate token
                </button>
              </div>
            ))}
          </div>
        </article>

        <article className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <SectionTitle icon={Network} title="Start a training round" detail="Each task has its own model and rounds; updates from different tasks cannot mix." />
          <form onSubmit={handleStartRound} className="space-y-3">
            <label className="block text-xs font-semibold text-slate-700">
              Research task
              <select value={taskId} onChange={(event) => setTaskId(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
                {tasks.map((task) => <option key={task.task_id} value={task.task_id}>{task.name}</option>)}
              </select>
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label className="block text-xs font-semibold text-slate-700">
                Site-round model parameters (max 256)
                <input type="number" min="1" max="256" value={parameterCount} onChange={(event) => setParameterCount(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </label>
              <label className="block text-xs font-semibold text-slate-700">
                Minimum sites
                <input type="number" min="2" max={Math.max(activeSiteCount, 2)} value={minimumSites} onChange={(event) => setMinimumSites(event.target.value)} className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </label>
            </div>
            <button
              disabled={busy || activeSiteCount < Number(minimumSites)}
              title={activeSiteCount < Number(minimumSites)
                ? `Reactivate or enroll at least ${Number(minimumSites)} sites to start this round.`
                : undefined}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-4 py-2.5 text-sm font-bold text-white disabled:cursor-not-allowed disabled:opacity-50"
            >
              {busy ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Network className="h-4 w-4" />}
              Start encrypted FedAvg round
            </button>
            <button
              type="button"
              onClick={handleDemoRound}
              disabled={busy || taskId !== 'brain_mri_classification'}
              className="ml-2 inline-flex items-center gap-2 rounded-lg border border-indigo-300 px-4 py-2.5 text-sm font-bold text-indigo-800 disabled:opacity-50"
            >
              {busy ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Network className="h-4 w-4" />}
              Train encrypted synthetic MRI example
            </button>
            <p className="mt-2 text-xs text-slate-500">
              The synthetic classifier uses its fixed 52-parameter architecture; the parameter field applies only to normal site rounds.
            </p>
            {activeSiteCount < Number(minimumSites) && (
              <p role="status" className="mt-2 rounded-lg bg-amber-50 p-3 text-xs leading-5 text-amber-900">
                {activeSiteCount} of {sites.length} enrolled sites are active; this round needs {Number(minimumSites)} active sites.
                Use Reactivate beside a revoked site, or enroll another site. After starting, the round waits for each site client.
                The synthetic example below can run without active real-site clients.
              </p>
            )}
          </form>
          <p className="rounded-lg bg-slate-50 p-3 text-[11px] leading-5 text-slate-600">
            Tracks: brain MRI classification (four existing labels), tumor segmentation, and treatment-response prediction.
            They are task definitions only; each site still needs a separately validated local data/model adapter.
            The runnable synthetic training example is limited to the four-class track and uses generated numerical features, not MRI pixels.
          </p>
        </article>
      </section>

      <section className="space-y-4 rounded-xl border border-indigo-200 bg-white p-5 shadow-xs" aria-labelledby="local-scan-data-heading">
        <SectionTitle
          icon={ShieldCheck}
          title="Scans available for this site's local training"
          detail="Only brain-MRI scans with a doctor-confirmed label can be loaded by this site's training adapter."
        />
        {scanTrainingSummary && (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-xs font-semibold text-slate-600">Brain-MRI scan records</p>
                <p className="mt-1 text-2xl font-bold text-slate-900">{scanTrainingSummary.total_scans}</p>
              </div>
              <div className="rounded-lg bg-emerald-50 p-3">
                <p className="text-xs font-semibold text-emerald-800">Doctor-confirmed / eligible</p>
                <p className="mt-1 text-2xl font-bold text-slate-900">{scanTrainingSummary.confirmed_label_count}</p>
              </div>
              <div className="rounded-lg bg-amber-50 p-3">
                <p className="text-xs font-semibold text-amber-800">Awaiting label review</p>
                <p className="mt-1 text-2xl font-bold text-slate-900">{scanTrainingSummary.needs_label_count}</p>
              </div>
            </div>
            <div className={`rounded-lg border p-3 text-xs leading-5 ${scanTrainingSummary.eligible_to_train ? 'border-emerald-200 bg-emerald-50 text-emerald-900' : 'border-amber-200 bg-amber-50 text-amber-950'}`}>
              {scanTrainingSummary.eligible_to_train
                ? `This site meets the minimum of ${scanTrainingSummary.minimum_local_examples} confirmed scans for a local update. An enrolled site operator must run the training client for its active round.`
                : `${scanTrainingSummary.confirmed_label_count} of ${scanTrainingSummary.minimum_local_examples} confirmed scans required for local training. Review each result and confirm its ground-truth class in Scan Analysis.`}
            </div>
            <p className="text-[11px] leading-5 text-slate-600">
              Local adapter: {scanTrainingSummary.feature_count} image-derived research features · {scanTrainingSummary.parameter_count} parameters.
              {' '}{scanTrainingSummary.notice}
              {' '}These engineered features are a research prototype and are not the existing SigLIP image classifier.
            </p>
          </>
        )}
      </section>

      {demoResult && (
        <section className="space-y-4 rounded-xl border border-emerald-200 bg-white p-5 shadow-xs" aria-labelledby="synthetic-run-heading">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 id="synthetic-run-heading" className="text-base font-bold text-slate-900">Encrypted synthetic training run completed</h2>
              <p className="mt-1 text-xs text-slate-600">
                {demoResult.round_count} FedAvg rounds · {demoResult.local_epochs_per_round} local epochs per round · {demoResult.parameter_count} model parameters · model {demoResult.model_version_id}
              </p>
              <p className="mt-1 text-[11px] text-slate-500">
                Completed {new Date(demoResult.run_completed_at).toLocaleString()} · Result is saved for this browser tab.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button type="button" onClick={downloadDemoJson} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
                <Download className="h-4 w-4" /> Download JSON report
              </button>
              <button type="button" onClick={downloadDemoCsv} className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">
                <FileText className="h-4 w-4" /> Download metrics CSV
              </button>
              <span className="rounded-full bg-amber-100 px-3 py-1 text-[11px] font-bold text-amber-900">Synthetic only</span>
            </div>
          </div>
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3">
            <div className="mb-2 flex items-center justify-between gap-3">
              <p className="text-xs font-semibold text-emerald-900">Training progress</p>
              <p className="text-sm font-bold text-emerald-900">
                {demoTrainingProgress}% · {completedDemoRounds}/{demoRoundCount} FedAvg rounds
              </p>
            </div>
            <div
              role="progressbar"
              aria-label="Synthetic training rounds completed"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={demoTrainingProgress}
              className="h-2.5 overflow-hidden rounded-full bg-emerald-100"
            >
              <div
                className="h-full rounded-full bg-emerald-600 transition-[width] duration-500"
                style={{ width: `${demoTrainingProgress}%` }}
              />
            </div>
            <p className="mt-2 text-[11px] text-emerald-800">
              Completion shows rounds finished, not model accuracy. Held-out accuracy and macro-F1 below are measured results and are not expected to be 100%.
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {demoResult.synthetic_training_sites.map((site) => (
              <div key={site.site_name} className="rounded-lg bg-indigo-50 p-3">
                <p className="text-xs font-semibold text-indigo-800">{site.site_name}</p>
                <p className="mt-1 text-sm font-bold text-slate-900">{site.synthetic_examples} generated training examples</p>
              </div>
            ))}
            <div className="rounded-lg bg-slate-50 p-3">
              <p className="text-xs font-semibold text-slate-700">Held-out synthetic site · {demoResult.held_out_site.site_name}</p>
              <p className="mt-1 text-sm font-bold text-slate-900">{demoResult.held_out_site.synthetic_examples} generated evaluation examples</p>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Held-out accuracy</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">{(demoResult.held_out_metrics.accuracy * 100).toFixed(1)}%</p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Held-out macro-F1</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">{(demoResult.held_out_metrics.macro_f1 * 100).toFixed(1)}%</p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Mean per-class recall</p>
              <p className="mt-1 text-2xl font-bold text-slate-900">
                {meanClassRecall === null ? '—' : `${(meanClassRecall * 100).toFixed(1)}%`}
              </p>
              <p className="mt-1 text-[10px] text-slate-500">Average of the class recall values below</p>
            </div>
          </div>
          <div>
            <h3 className="mb-2 text-sm font-bold text-slate-800">Per-class recall on held-out synthetic site</h3>
            <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
              {Object.entries(demoResult.held_out_metrics.per_class_recall).map(([className, recall]) => (
                <div key={className} className="rounded-lg border border-slate-200 px-3 py-2">
                  <p className="text-xs text-slate-600">{className}</p>
                  <p className="mt-1 text-lg font-bold text-slate-900">{(recall * 100).toFixed(1)}%</p>
                </div>
              ))}
            </div>
          </div>
          <div>
            <h3 className="mb-2 text-sm font-bold text-slate-800">Metrics by federated round</h3>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[28rem] text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr><th className="py-2 pr-3">Round</th><th className="py-2 pr-3">Held-out accuracy</th><th className="py-2 pr-3">Held-out macro-F1</th><th className="py-2">Model version</th></tr>
                </thead>
                <tbody>
                  {demoResult.round_metrics.map((metric) => (
                    <tr key={metric.round} className="border-b border-slate-100">
                      <td className="py-2 pr-3 font-semibold">{metric.round}</td>
                      <td className="py-2 pr-3">{(metric.held_out_accuracy * 100).toFixed(1)}%</td>
                      <td className="py-2 pr-3">{(metric.held_out_macro_f1 * 100).toFixed(1)}%</td>
                      <td className="py-2 font-mono">{metric.model_version_id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs leading-5 text-amber-950">
            {demoResult.notice} Dataset SHA-256: <span className="font-mono">{demoResult.synthetic_dataset_sha256}</span>
            {' '}Downloads contain metrics and run provenance, not model weights. The latest report is retained only in this browser tab.
          </p>
        </section>
      )}

      <section className="grid gap-5 lg:grid-cols-2">
        <article className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <SectionTitle
            icon={RefreshCw}
            title="Training rounds"
            detail="Status and participant counts only; no patient records or site-level model parameters are shown."
            action={<button type="button" onClick={refresh} disabled={busy} aria-label="Refresh federation status" className="rounded-md border border-slate-200 p-2 text-slate-600"><RefreshCw className="h-4 w-4" /></button>}
          />
          <div className="space-y-2">
            {rounds.length === 0 ? <p className="py-3 text-xs text-slate-500">No rounds started yet.</p> : rounds.map((round) => (
              <div key={round.round_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-100 p-3">
                <div>
                  <p className="text-xs font-bold text-slate-800">
                    {round.round_id} · {round.task_id}
                    {round.mode === 'synthetic_demo' && (
                      <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] text-amber-900">
                        {' '}
                        synthetic demo
                      </span>
                    )}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">{round.participating_sites}/{round.minimum_sites} sites · {round.parameter_count} parameters · {round.model_version_id || 'no model version yet'}</p>
                </div>
                <span className={`rounded-full px-2.5 py-1 text-[10px] font-bold ${round.status === 'completed' ? 'bg-emerald-50 text-emerald-800' : round.status === 'collecting' ? 'bg-blue-50 text-blue-800' : 'bg-slate-100 text-slate-600'}`}>{round.status}</span>
              </div>
            ))}
          </div>
        </article>

        <article className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <SectionTitle icon={Check} title="Model versions" detail="Version identifiers are not clinical deployment approvals." />
          <div className="space-y-2">
            {models.length === 0 ? <p className="py-3 text-xs text-slate-500">No global models have been aggregated.</p> : models.map((model) => (
              <div key={model.model_version_id} className="rounded-lg border border-slate-100 p-3">
                <p className="text-xs font-bold text-slate-800">{model.model_version_id}</p>
                <p className="mt-1 text-[11px] text-slate-500">{model.task_id} · from {model.round_id} · {model.created_at}</p>
              </div>
            ))}
          </div>
        </article>
      </section>

      <section className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <SectionTitle
          icon={Check}
          title="Reproducible synthetic research benchmark"
          detail="Compares local-only, FedAvg, FedProx, and centralized reference on the same held-out synthetic site."
        />
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-xs font-semibold text-slate-700">
            Repeated runs
            <input type="number" min="1" max="10" value={benchmarkRepeats} onChange={(event) => setBenchmarkRepeats(event.target.value)} className="mt-1 block w-24 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </label>
          <label className="text-xs font-semibold text-slate-700">
            FL rounds
            <input type="number" min="2" max="30" value={benchmarkRounds} onChange={(event) => setBenchmarkRounds(event.target.value)} className="mt-1 block w-24 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </label>
          <label className="text-xs font-semibold text-slate-700">
            Local epochs per round
            <input type="number" min="1" max="10" value={benchmarkEpochs} onChange={(event) => setBenchmarkEpochs(event.target.value)} className="mt-1 block w-28 rounded-lg border border-slate-300 px-3 py-2 text-sm" />
          </label>
          <button
            type="button"
            onClick={handleBenchmark}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-700 px-4 py-2.5 text-sm font-bold text-white disabled:opacity-50"
          >
            {busy ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
            Run benchmark
          </button>
        </div>
        <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs leading-5 text-amber-950">
          This experiment uses generated 12-feature data with synthetic class labels—not images, real radiomics, patients, or hospital data.
          It runs in-process as a methods comparison; unlike the separate site round protocol above, benchmark updates are not Paillier-encrypted
          or sent between networked clients. Its metrics demonstrate method comparison only and cannot establish medical performance.
        </p>

        {benchmarks[0] && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-bold text-slate-900">Latest experiment · {benchmarks[0].experiment_id}</h3>
                <p className="mt-1 text-xs text-slate-500">
                  Held-out site: {benchmarks[0].dataset.held_out_site.site_name} · {benchmarks[0].dataset.held_out_site.synthetic_subjects} synthetic subjects · {benchmarks[0].dataset.independent_dataset_cohorts || 1} synthetic cohorts
                </p>
              </div>
              <span className="rounded-full bg-slate-100 px-3 py-1 text-[11px] font-bold text-slate-700">patient-group split verified</span>
            </div>
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
              {Object.entries(benchmarks[0].metrics).map(([method, metrics]) => (
                <article key={method} className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-slate-700">{method.replaceAll('_', ' ')}</h4>
                  <p className="mt-3 text-[11px] text-slate-500">Held-out macro-F1 · mean ± std across synthetic runs</p>
                  <p className="mt-1 text-xl font-bold tabular-nums text-slate-900">
                    {metrics.macro_f1.mean.toFixed(3)} ± {metrics.macro_f1.std.toFixed(3)}
                  </p>
                  <p className="mt-2 text-[11px] text-slate-500">Accuracy {metrics.accuracy.mean.toFixed(3)} ± {metrics.accuracy.std.toFixed(3)}</p>
                  <div className="mt-3 space-y-1">
                    {Object.entries(metrics.per_class_recall).map(([label, recall]) => (
                      <div key={label} className="flex justify-between gap-2 text-[10px] text-slate-600">
                        <span>{label}</span><span className="font-semibold tabular-nums">{recall.toFixed(3)}</span>
                      </div>
                    ))}
                  </div>
                </article>
              ))}
            </div>
            <details className="rounded-lg border border-slate-200 p-3">
              <summary className="cursor-pointer text-xs font-bold text-slate-700">Dataset, split, and reproducibility provenance</summary>
              <div className="mt-3 grid gap-3 text-[11px] text-slate-600 md:grid-cols-2">
                <p>Dataset: {benchmarks[0].dataset.name}. Base seed: {benchmarks[0].dataset.seed_base ?? benchmarks[0].dataset.seed}. Features: {benchmarks[0].dataset.feature_count}.</p>
                <p>Repeat variation: {benchmarks[0].configuration.repeat_variation || 'Model initialization varies; the synthetic dataset remains fixed.'}</p>
                <p>Training sites: {benchmarks[0].dataset.training_sites.map((site) => site.site_name).join(', ')}.</p>
                <p className="break-all">Dataset SHA-256: {benchmarks[0].dataset.dataset_sha256}</p>
                <p className="break-all">Configuration SHA-256: {benchmarks[0].configuration_sha256}</p>
                <p className="break-all">Benchmark source SHA-256: {benchmarks[0].benchmark_source_sha256}</p>
                <p>Optimization: {benchmarks[0].configuration.optimizer} FedProx μ={benchmarks[0].configuration.fedprox_mu}.</p>
              </div>
              {benchmarks[0].dataset.cohorts_by_repeat && (
                <div className="mt-4 space-y-1">
                  <h4 className="text-xs font-bold text-slate-700">Independent cohort provenance</h4>
                  {benchmarks[0].dataset.cohorts_by_repeat.map((cohort) => (
                    <p key={cohort.repeat} className="break-all text-[10px] text-slate-600">
                      Run {cohort.repeat} · dataset seed {cohort.dataset_seed} · init seed {cohort.initialization_seed} · {cohort.held_out_site.site_name} · data SHA-256 {cohort.dataset_sha256}
                    </p>
                  ))}
                </div>
              )}
              <div className="mt-4 overflow-x-auto">
                <table className="min-w-full border-collapse text-[10px]">
                  <caption className="mb-2 text-left text-xs font-bold text-slate-700">FedAvg mean confusion matrix over repeated runs (rows = true class, columns = predicted)</caption>
                  <thead><tr><th className="border p-2 text-left">True ↓ / Predicted →</th>{benchmarks[0].dataset.class_names.map((label) => <th key={label} className="border p-2">{label}</th>)}</tr></thead>
                  <tbody>{benchmarks[0].metrics.fedavg.mean_confusion_matrix.map((row, rowIndex) => (
                    <tr key={benchmarks[0].dataset.class_names[rowIndex]}>
                      <th className="border p-2 text-left">{benchmarks[0].dataset.class_names[rowIndex]}</th>
                      {row.map((count, columnIndex) => <td key={`${rowIndex}-${columnIndex}`} className="border p-2 text-center tabular-nums">{count.toFixed(1)}</td>)}
                    </tr>
                  ))}</tbody>
                </table>
              </div>
              <p className="mt-3 text-[11px] leading-5 text-slate-600">{benchmarks[0].model_card.data_limitations}</p>
            </details>
            <div>
              <h3 className="text-xs font-bold text-slate-700">Saved experiment history</h3>
              <div className="mt-2 space-y-1">
                {benchmarks.slice(0, 5).map((experiment) => (
                  <p key={experiment.experiment_id} className="text-[11px] text-slate-500">
                    {experiment.experiment_id} · {experiment.created_at || 'just completed'} · seed {experiment.dataset.seed_base ?? experiment.dataset.seed} · {experiment.dataset.independent_dataset_cohorts || experiment.configuration.repeats} runs
                  </p>
                ))}
              </div>
            </div>
          </div>
        )}
      </section>

      <section className="flex gap-3 rounded-xl border border-amber-300 bg-amber-50 p-5 text-xs leading-5 text-amber-950">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
        <div>
          <p className="font-bold">Prototype limitations — do not use clinical data</p>
          <p className="mt-1">
            This implementation caps demonstration models at 256 parameters. Paillier aggregation is performed by this same coordinator,
            which holds each round’s temporary private key; it is not threshold encryption or production secure aggregation.
            No differential privacy, clinical model adapters, dataset validation, clinical evaluation, or deployment approval is included.
            A coordinator restart interrupts open rounds. Configure HTTPS, strong site credentials, independent key custody, and governance
            before any real sites are connected. This screen makes no diagnostic or treatment recommendations.
          </p>
        </div>
      </section>
    </div>
  );
}

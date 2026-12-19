import React, { useState } from 'react';
import { AlertTriangle, Building2, LockKeyhole, Network, Play, ShieldCheck } from 'lucide-react';
import { runFederatedAnalytics } from '../services/api';

const METRIC_LABELS = {
  scans_received: 'Scans received',
  scans_reviewed: 'Scans reviewed',
  symptom_reports: 'Symptom reports',
  patient_followups: 'Patient follow-ups'
};

function getErrorMessage(error) {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  return error.message || 'Could not run the encrypted analytics demonstration.';
}

export default function FederatedAnalyticsPage() {
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [running, setRunning] = useState(false);

  const handleRun = async () => {
    setRunning(true);
    setError('');
    try {
      setResult(await runFederatedAnalytics());
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setRunning(false);
    }
  };

  return (
    <main className="mx-auto max-w-6xl space-y-6">
      <header className="rounded-2xl border border-indigo-200 bg-gradient-to-r from-indigo-950 to-slate-900 p-6 text-white shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-indigo-300/30 bg-indigo-400/10 px-3 py-1 text-xs font-semibold text-indigo-100">
              <LockKeyhole className="h-3.5 w-3.5" />
              Encrypted federated analytics · Prototype
            </div>
            <h1 className="text-2xl font-bold">Cross-site analytics, without sharing site-level counts</h1>
            <p className="mt-2 text-sm leading-6 text-slate-300">
              Each simulated site creates its own summary and encrypts the counts with Paillier
              additive homomorphic encryption. The server combines ciphertexts and returns only
              the decrypted totals.
            </p>
          </div>
          <Network className="h-12 w-12 text-indigo-200" aria-hidden="true" />
        </div>
        <button
          type="button"
          onClick={handleRun}
          disabled={running}
          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-sm font-bold text-indigo-950 transition-colors hover:bg-indigo-50 disabled:cursor-wait disabled:opacity-60"
        >
          <Play className="h-4 w-4" />
          {running ? 'Encrypting and aggregating…' : 'Run synthetic demo round'}
        </button>
      </header>

      <section className="grid gap-4 md:grid-cols-3">
        <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center gap-3 text-indigo-700">
            <span className="rounded-lg bg-indigo-50 p-2"><Building2 className="h-5 w-5" /></span>
            <h2 className="text-sm font-bold text-slate-900">Site-local generation</h2>
          </div>
          <p className="mt-3 text-xs leading-5 text-slate-600">Each mock site generates synthetic metrics locally. No patient records are queried.</p>
        </article>
        <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center gap-3 text-emerald-700">
            <span className="rounded-lg bg-emerald-50 p-2"><LockKeyhole className="h-5 w-5" /></span>
            <h2 className="text-sm font-bold text-slate-900">Ciphertext aggregation</h2>
          </div>
          <p className="mt-3 text-xs leading-5 text-slate-600">Paillier ciphertexts can be added together; this workflow returns combined totals, not a site-by-site breakdown.</p>
        </article>
        <article className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center gap-3 text-blue-700">
            <span className="rounded-lg bg-blue-50 p-2"><ShieldCheck className="h-5 w-5" /></span>
            <h2 className="text-sm font-bold text-slate-900">Aggregate output only</h2>
          </div>
          <p className="mt-3 text-xs leading-5 text-slate-600">The demo displays combined totals only. It does not train a model or make clinical recommendations.</p>
        </article>
      </section>

      {error && (
        <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </p>
      )}

      {result && (
        <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-slate-900">Aggregated results</h2>
              <p className="mt-1 text-xs text-slate-500">Round {result.round_id} · {result.key_size_bits}-bit {result.algorithm}</p>
            </div>
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800">{result.status}</span>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {Object.entries(METRIC_LABELS).map(([key, label]) => (
              <article key={key} className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-semibold text-slate-500">{label}</p>
                <p className="mt-2 text-3xl font-bold tabular-nums text-slate-900">{result.aggregate_metrics[key]}</p>
                <p className="mt-1 text-[11px] text-slate-500">combined total · synthetic</p>
              </article>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
            <span className="font-semibold">Simulated participating sites:</span>
            {result.participating_sites.map((site) => (
              <span key={site} className="rounded-full border border-slate-200 bg-white px-2.5 py-1">{site}</span>
            ))}
            <span className="rounded-full bg-indigo-50 px-2.5 py-1 font-semibold text-indigo-800">Site values withheld</span>
          </div>

          <div className="flex gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs leading-5 text-amber-950">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <p>
              {result.notice} The demonstration key is generated and held in this same backend
              process, so this does not protect individual values from the backend operator.
              Production use needs independently operated sites, authenticated TLS transport,
              managed key custody or threshold decryption, access controls, and privacy review.
            </p>
          </div>
        </section>
      )}

      {!result && !error && (
        <section className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <Network className="mx-auto h-8 w-8 text-slate-400" />
          <h2 className="mt-3 text-sm font-bold text-slate-800">No analytics round run yet</h2>
          <p className="mx-auto mt-1 max-w-xl text-xs leading-5 text-slate-500">
            Run the synthetic demonstration to see how encrypted values are combined. This does not
            connect to hospitals, PACS, patient records, or the medical-image model.
          </p>
        </section>
      )}
    </main>
  );
}

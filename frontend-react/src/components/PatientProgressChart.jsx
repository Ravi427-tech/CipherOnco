import React, { useMemo, useState } from 'react';

function parseLogDate(value) {
  if (!value) return null;
  const dateText = String(value);
  const normalized = /^\d{4}-\d{2}-\d{2} \d/.test(dateText)
    ? `${dateText.replace(' ', 'T')}Z`
    : dateText;
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? null : date;
}

function formatDate(date, options) {
  return date.toLocaleString(undefined, options);
}

function getSeverityStyle(severity) {
  if (severity >= 7) return {
    label: 'High',
    text: 'text-rose-700',
    background: 'bg-rose-50',
    fill: 'bg-rose-500'
  };
  if (severity >= 4) return {
    label: 'Moderate',
    text: 'text-amber-700',
    background: 'bg-amber-50',
    fill: 'bg-amber-500'
  };
  return {
    label: 'Mild',
    text: 'text-emerald-700',
    background: 'bg-emerald-50',
    fill: 'bg-emerald-500'
  };
}

function SeverityMeter({ value }) {
  const style = getSeverityStyle(value);
  return (
    <div className="flex min-w-32 items-center gap-2" aria-label={`Severity ${value} out of 10`}>
      <div className="flex flex-1 gap-0.5" aria-hidden="true">
        {Array.from({ length: 10 }, (_, index) => (
          <span
            key={index}
            className={`h-1.5 flex-1 rounded-full ${index < value ? style.fill : 'bg-slate-200'}`}
          />
        ))}
      </div>
      <span className="w-8 text-right text-xs font-bold text-slate-800">{value}/10</span>
    </div>
  );
}

export default function PatientProgressChart({ symptoms = [], loading = false, error = '' }) {
  const [selectedSymptom, setSelectedSymptom] = useState('all');

  const records = useMemo(() => symptoms
    .map((symptom, index) => {
      const date = parseLogDate(symptom.log_date);
      const severity = Number(symptom.severity_scale);
      const name = String(symptom.symptom_name || '').trim().replace(/\s+/g, ' ');
      if (!date || !name || !Number.isInteger(severity) || severity < 1 || severity > 10) return null;
      return {
        id: symptom.symptom_id || `${date.getTime()}-${name}-${index}`,
        date,
        name,
        severity,
        notes: String(symptom.notes || '').trim()
      };
    })
    .filter(Boolean)
    .sort((a, b) => b.date - a.date), [symptoms]);

  const symptomNames = useMemo(
    () => Array.from(new Set(records.map((record) => record.name))).sort((a, b) => a.localeCompare(b)),
    [records]
  );

  const filteredRecords = useMemo(
    () => records.filter((record) => selectedSymptom === 'all' || record.name === selectedSymptom),
    [records, selectedSymptom]
  );

  const latestRecord = filteredRecords[0];
  const highSeverityCount = filteredRecords.filter((record) => record.severity >= 7).length;
  const symptomCount = new Set(filteredRecords.map((record) => record.name)).size;

  if (!records.length) return null;

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <header className="flex flex-col gap-4 border-b border-slate-100 px-5 py-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" />
            </svg>
          </span>
          <div>
            <h3 className="text-base font-bold text-slate-900">Symptom journal</h3>
            <p className="mt-0.5 text-xs text-slate-500">A record of reported symptoms and severity</p>
          </div>
        </div>
        <label className="flex items-center gap-2 text-xs font-medium text-slate-600">
          Symptom
          <select
            value={selectedSymptom}
            onChange={(event) => setSelectedSymptom(event.target.value)}
            className="max-w-52 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 outline-none focus:border-indigo-400"
          >
            <option value="all">All symptoms</option>
            {symptomNames.map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
        </label>
      </header>

      <div className="grid grid-cols-1 gap-3 border-b border-slate-100 px-5 py-4 sm:grid-cols-3">
        <div className="rounded-xl bg-slate-50 px-4 py-3">
          <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Total reports</p>
          <p className="mt-1 text-xl font-bold text-slate-900">{loading ? '…' : filteredRecords.length}</p>
        </div>
        <div className="rounded-xl bg-indigo-50/70 px-4 py-3">
          <p className="text-[10px] font-bold uppercase tracking-wider text-indigo-600">Latest check-in</p>
          <p className="mt-1 truncate text-sm font-bold text-slate-900">
            {loading ? '…' : latestRecord ? `${latestRecord.name} · ${latestRecord.severity}/10` : 'No check-ins'}
          </p>
        </div>
        <div className="rounded-xl bg-rose-50/70 px-4 py-3">
          <p className="text-[10px] font-bold uppercase tracking-wider text-rose-600">High reports (7+)</p>
          <p className="mt-1 text-xl font-bold text-slate-900">{loading ? '…' : highSeverityCount}</p>
        </div>
      </div>

      <div className="max-h-[28rem] overflow-y-auto px-5 py-4">
        {loading ? (
          <div className="flex h-40 items-center justify-center text-sm text-slate-500">Loading symptom journal…</div>
        ) : error ? (
          <div role="alert" className="flex h-40 items-center justify-center rounded-xl bg-rose-50 px-6 text-center text-sm text-rose-700">
            {error}
          </div>
        ) : filteredRecords.length === 0 ? (
          <div className="flex min-h-44 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-6 text-center">
            <span className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-white text-slate-400 shadow-sm" aria-hidden="true">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8">
                <path strokeLinecap="round" strokeLinejoin="round" d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" />
              </svg>
            </span>
            <p className="text-sm font-semibold text-slate-800">
              {records.length ? 'No reports match these filters' : 'No symptom reports yet'}
            </p>
            <p className="mt-1 max-w-sm text-xs leading-5 text-slate-500">
              {records.length
                ? 'Try a longer time period or choose another symptom.'
                : 'Patient check-ins will appear here as they are recorded. The journal does not create or predict entries.'}
            </p>
          </div>
        ) : (
          <ol className="divide-y divide-slate-100">
            {filteredRecords.map((record) => {
              const style = getSeverityStyle(record.severity);
              return (
                <li key={record.id} className="grid gap-3 py-4 sm:grid-cols-[minmax(0,1fr)_minmax(9rem,0.8fr)_auto] sm:items-center">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate text-sm font-semibold text-slate-900">{record.name}</span>
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${style.background} ${style.text}`}>
                        {style.label}
                      </span>
                    </div>
                    {record.notes && (
                      <p className="mt-1.5 break-words text-xs leading-5 text-slate-600">{record.notes}</p>
                    )}
                  </div>
                  <SeverityMeter value={record.severity} />
                  <time className="text-xs text-slate-500 sm:text-right" dateTime={record.date.toISOString()}>
                    <span className="block font-medium text-slate-700">
                      {formatDate(record.date, { month: 'short', day: 'numeric', year: 'numeric' })}
                    </span>
                    <span className="mt-0.5 block">
                      {formatDate(record.date, { hour: 'numeric', minute: '2-digit' })}
                    </span>
                  </time>
                </li>
              );
            })}
          </ol>
        )}
      </div>

      <footer className="border-t border-slate-100 bg-slate-50/70 px-5 py-3 text-[11px] leading-5 text-slate-500">
        Each row is a reported check-in; no trend or treatment response is inferred. Severity labels describe the selected 1–10 rating. Reports rated 7 or higher are flagged by this app and should be reviewed with the care team.
        {symptomCount > 0 && <span className="ml-1">{symptomCount} symptom{symptomCount === 1 ? '' : 's'} recorded.</span>}
      </footer>
    </section>
  );
}

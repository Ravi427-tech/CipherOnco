import React, { useState } from 'react';
import { Pill, CheckCircle2, Flame, AlertCircle } from 'lucide-react';

export default function MedicationTracker({ patientName }) {
  const [meds, setMeds] = useState([
    { id: 'm1', name: 'Temozolomide (Oral Chemo)', dose: '75 mg/m²', schedule: '08:00 AM (With light food)', taken: false, instructions: 'Do not crush or chew capsule.' },
    { id: 'm2', name: 'Dexamethasone (Cranial Steroid)', dose: '4 mg', schedule: '08:30 AM & 06:00 PM', taken: true, instructions: 'Take with full glass of water.' },
    { id: 'm3', name: 'Ondansetron (Anti-Nausea)', dose: '8 mg', schedule: '30 mins before RT session', taken: false, instructions: 'Prevent post-radiation nausea.' },
    { id: 'm4', name: 'Levetiracetam (Seizure Prophylaxis)', dose: '500 mg', schedule: '10:00 PM (Before sleep)', taken: false, instructions: 'Maintain steady brain level.' }
  ]);
  const [streak, setStreak] = useState(14);

  const toggleMed = (id) => {
    setMeds(prev => prev.map(m => {
      if (m.id === id) {
        return { ...m, taken: !m.taken };
      }
      return m;
    }));
  };

  const takenCount = meds.filter(m => m.taken).length;

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-slate-200 pb-3 gap-2">
        <div>
          <h4 className="text-sm font-bold text-slate-900 font-heading flex items-center gap-2">
            <Pill className="w-4 h-4 text-emerald-600" /> Prescribed Medication Adherence Tracker
          </h4>
          <p className="text-xs text-slate-500">
            Daily dosage schedule & instructions for {patientName || 'Patient'}.
          </p>
        </div>

        <div className="flex items-center space-x-2 bg-amber-50 border border-amber-200 px-3 py-1 rounded-full text-xs font-bold text-amber-800">
          <Flame className="w-4 h-4 text-amber-600 fill-amber-500" />
          <span>{streak} Days Adherence Streak</span>
        </div>
      </div>

      <div className="space-y-2">
        {meds.map((med) => (
          <div
            key={med.id}
            onClick={() => toggleMed(med.id)}
            className={`p-3.5 rounded-xl border transition-all cursor-pointer flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs ${
              med.taken
                ? 'bg-emerald-50/70 border-emerald-300 text-emerald-900'
                : 'bg-white border-slate-200 hover:border-blue-300 text-slate-800'
            }`}
          >
            <div className="flex items-start space-x-3">
              <input
                type="checkbox"
                checked={med.taken}
                onChange={() => {}}
                className="mt-0.5 rounded text-emerald-600 focus:ring-emerald-500 w-4 h-4 cursor-pointer"
              />
              <div>
                <div className="font-bold text-sm text-slate-900 flex items-center gap-2">
                  <span>{med.name}</span>
                  <span className="text-xs font-semibold px-2 py-0.5 rounded bg-blue-100 text-blue-800">
                    {med.dose}
                  </span>
                </div>
                <div className="text-slate-500 text-[11px] mt-0.5 font-medium">
                  {med.instructions}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between sm:justify-end gap-3 text-right">
              <span className="font-semibold text-slate-600 text-[11.5px] bg-slate-100 px-2.5 py-1 rounded-lg">
                ⏰ {med.schedule}
              </span>
              {med.taken ? (
                <span className="text-emerald-700 font-bold flex items-center gap-1 text-[11px] whitespace-nowrap">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Dose Taken
                </span>
              ) : (
                <span className="text-amber-700 font-bold text-[11px] whitespace-nowrap">
                  Pending Dose
                </span>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="bg-slate-50 p-3 rounded-lg border border-slate-200 text-xs flex items-center justify-between">
        <span className="text-slate-600 font-medium">
          Daily Progress: <b>{takenCount} of {meds.length}</b> medications completed today.
        </span>
        <div className="w-32 bg-slate-200 h-2 rounded-full overflow-hidden">
          <div
            className="bg-emerald-500 h-full transition-all duration-500"
            style={{ width: `${(takenCount / meds.length) * 100}%` }}
          ></div>
        </div>
      </div>
    </div>
  );
}

import React, { useState } from 'react';
import { Bell, Building2, LogOut, Phone, ShieldCheck, UserRound } from 'lucide-react';

const PREFERENCES_KEY = 'careai-demo-preferences';

function readPreferences() {
  const defaults = { appointmentReminders: true, clinicalAlerts: true };
  const stored = localStorage.getItem(PREFERENCES_KEY);
  if (!stored) return defaults;

  try {
    return { ...defaults, ...JSON.parse(stored) };
  } catch (error) {
    console.warn('Stored demo preferences were invalid and have been reset.', error);
    localStorage.removeItem(PREFERENCES_KEY);
    return defaults;
  }
}

function InfoItem({ label, value }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 break-words text-sm font-medium text-slate-100">{value || 'Not provided'}</p>
    </div>
  );
}

export default function SettingsPage({ account, activePatient, onSignOut }) {
  const [preferences, setPreferences] = useState(readPreferences);

  const updatePreference = (key) => {
    setPreferences((current) => {
      const next = { ...current, [key]: !current[key] };
      localStorage.setItem(PREFERENCES_KEY, JSON.stringify(next));
      return next;
    });
  };

  const isPatient = account.role === 'patient';

  return (
    <div className="space-y-5 text-slate-100">
      <div>
        <p className="text-xs font-bold uppercase tracking-widest text-blue-400">Workspace</p>
        <h1 className="mt-1 text-2xl font-bold font-heading">My information</h1>
        <p className="mt-1 text-sm text-slate-400">Your signed-in identity and general profile details.</p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <section className="xl:col-span-2 rounded-2xl border border-slate-800 bg-[#101e33] p-5">
          <div className="mb-5 flex items-center gap-3">
            <span className="rounded-xl bg-blue-500/15 p-2.5 text-blue-300"><UserRound className="w-5 h-5" /></span>
            <div>
              <h2 className="font-bold">{isPatient ? 'Patient information' : 'Doctor information'}</h2>
              <p className="text-xs text-slate-400">Profile details from this demo workspace.</p>
            </div>
          </div>

          {isPatient ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <InfoItem label="Patient ID" value={activePatient?.patient_id} />
              <InfoItem label="Full name" value={activePatient?.full_name} />
              <InfoItem label="Age" value={activePatient?.age} />
              <InfoItem label="Gender" value={activePatient?.gender} />
              <InfoItem label="Phone number" value={activePatient?.contact || account.phone} />
              <InfoItem label="Blood group" value={activePatient?.blood_group} />
              <InfoItem label="Diagnosis" value={activePatient?.diagnosis_history} />
              <InfoItem label="Allergies" value={activePatient?.allergies} />
              <InfoItem label="Medical history" value={activePatient?.medical_history} />
              <InfoItem label="Current medications" value={activePatient?.medications} />
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <InfoItem label="Doctor ID" value={account.userId || 'DOC_001'} />
              <InfoItem label="Full name" value={account.fullName || 'Dr. Sarah Jenkins, MD'} />
              <InfoItem label="Phone number" value={account.phone} />
              <InfoItem label="Specialty" value={account.specialty || 'Oncology'} />
              <InfoItem label="Organization" value="CareAI Comprehensive Cancer Center" />
              <InfoItem label="Role" value="Doctor" />
            </div>
          )}
        </section>

        <section className="rounded-2xl border border-slate-800 bg-[#101e33] p-5">
          <div className="mb-4 flex items-center gap-3">
            <span className="rounded-xl bg-violet-500/15 p-2.5 text-violet-300"><Bell className="w-5 h-5" /></span>
            <div>
              <h2 className="font-bold">Preferences</h2>
              <p className="text-xs text-slate-400">Saved on this device.</p>
            </div>
          </div>
          <label className="flex cursor-pointer items-start justify-between gap-3 border-b border-slate-800 py-3 text-sm">
            <span><span className="block font-semibold">Appointment reminders</span><span className="text-xs text-slate-500">Show visit reminder preferences.</span></span>
            <input type="checkbox" checked={preferences.appointmentReminders} onChange={() => updatePreference('appointmentReminders')} className="mt-1 accent-blue-500" />
          </label>
          <label className="flex cursor-pointer items-start justify-between gap-3 py-3 text-sm">
            <span><span className="block font-semibold">Clinical alerts</span><span className="text-xs text-slate-500">Show triage alert preferences.</span></span>
            <input type="checkbox" checked={preferences.clinicalAlerts} onChange={() => updatePreference('clinicalAlerts')} className="mt-1 accent-blue-500" />
          </label>
        </section>

        <section className="xl:col-span-3 rounded-2xl border border-amber-500/30 bg-amber-500/5 p-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <h2 className="font-bold">Session and security</h2>
              <p className="mt-1 text-sm text-slate-400">Phone verification is handled by the configured Twilio Verify service.</p>
              <p className="mt-2 flex items-center gap-2 text-xs text-slate-500">
                {isPatient ? <ShieldCheck className="w-3.5 h-3.5" /> : <Building2 className="w-3.5 h-3.5" />}
                {isPatient ? `Patient ID: ${activePatient?.patient_id || account.userId || 'Loading'}` : `Doctor ID: ${account.userId || 'DOC_001'}`}
              </p>
              <p className="mt-1 flex items-center gap-2 text-xs text-slate-500"><Phone className="w-3.5 h-3.5" /> {account.phone}</p>
            </div>
            <button onClick={onSignOut} className="inline-flex items-center justify-center gap-2 rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-2.5 text-sm font-bold text-red-300 hover:bg-red-500/20">
              <LogOut className="w-4 h-4" /> Sign out
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}

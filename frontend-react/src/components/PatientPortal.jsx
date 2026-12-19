import React, { useState, useEffect } from 'react';
import {
  Heart, Sun, Moon, Coffee, CheckCircle2, AlertTriangle,
  Send, Sparkles, Calendar, Smile, Stethoscope, Printer
} from 'lucide-react';
import { getAppointments, getCarePlan, getSymptoms, getTreatment, logSymptom, sendPatientChat } from '../services/api';
import VisualBodyMap from './VisualBodyMap';
import MedicationTracker from './MedicationTracker';
import PatientProgressChart from './PatientProgressChart';

export default function PatientPortal({ activePatient }) {
  const [carePlan, setCarePlan] = useState({ morning: [], afternoon: [], evening: [] });
  const [completedTasks, setCompletedTasks] = useState({});
  const [symptomHistory, setSymptomHistory] = useState([]);
  const [symptomsLoading, setSymptomsLoading] = useState(false);
  const [symptomsError, setSymptomsError] = useState('');
  const [appointments, setAppointments] = useState([]);
  const [appointmentsError, setAppointmentsError] = useState('');
  const [doctorSlip, setDoctorSlip] = useState(null);
  const [doctorSlipError, setDoctorSlipError] = useState('');
  
  // Symptom Logging Form State
  const [selectedBodyArea, setSelectedBodyArea] = useState('Head');
  const [symptomName, setSymptomName] = useState('Headache');
  const [severity, setSeverity] = useState(3);
  const [symptomNotes, setSymptomNotes] = useState('');
  const [loggingLoading, setLoggingLoading] = useState(false);
  const [latestEvalResult, setLatestEvalResult] = useState(null);

  // Chat State
  const [chatMessages, setChatMessages] = useState([
    { role: 'assistant', content: `Hello ${activePatient?.full_name || 'there'}! I am your 24/7 Care Companion. How are you feeling today? I am here to help answer questions about your daily routine, nutrition, or comfort.` }
  ]);
  const [inputMsg, setInputMsg] = useState('');
  const [chatLoading, setChatLoading] = useState(false);

  useEffect(() => {
    if (activePatient?.patient_id) {
      loadPatientPortalData(activePatient.patient_id);
    }
  }, [activePatient]);

  async function loadPatientPortalData(patientId) {
    setSymptomsLoading(true);
    setSymptomsError('');
    setDoctorSlip(null);
    setDoctorSlipError('');
    const [planResult, symptomResult, appointmentResult, treatmentResult] = await Promise.allSettled([
      getCarePlan(patientId),
      getSymptoms(patientId),
      getAppointments(patientId),
      getTreatment(patientId)
    ]);
    if (planResult.status === 'fulfilled') {
      setCarePlan(planResult.value);
    } else {
      console.error('Error loading patient care plan:', planResult.reason);
    }
    if (symptomResult.status === 'fulfilled') {
      setSymptomHistory(symptomResult.value);
    } else {
      const error = symptomResult.reason;
      setSymptomsError(error?.response?.data?.detail || error?.message || 'Unable to load symptom history.');
    }
    if (appointmentResult.status === 'fulfilled') {
      setAppointments(appointmentResult.value);
      setAppointmentsError('');
    } else {
      const error = appointmentResult.reason;
      setAppointmentsError(error?.response?.data?.detail || error?.message || 'Unable to load appointments.');
    }
    if (treatmentResult.status === 'fulfilled') {
      setDoctorSlip(['Approved', 'Modified'].includes(treatmentResult.value.status)
        ? treatmentResult.value
        : null);
      setDoctorSlipError('');
    } else if (treatmentResult.reason?.response?.status === 404) {
      setDoctorSlip(null);
      setDoctorSlipError('');
    } else {
      setDoctorSlip(null);
      const error = treatmentResult.reason;
      setDoctorSlipError(error?.response?.data?.detail || error?.message || 'Unable to load doctor advice.');
    }
    setSymptomsLoading(false);
  }

  const toggleTask = (taskKey) => {
    setCompletedTasks(prev => ({
      ...prev,
      [taskKey]: !prev[taskKey]
    }));
  };

  const handleLogSymptom = async (e) => {
    e.preventDefault();
    if (!activePatient?.patient_id) return;

    setLoggingLoading(true);
    try {
      const res = await logSymptom({
        patient_id: activePatient.patient_id,
        symptom_name: `${symptomName} (${selectedBodyArea})`,
        severity_scale: parseInt(severity),
        notes: symptomNotes
      });
      setLatestEvalResult(res);
      setSymptomNotes('');
      await loadPatientPortalData(activePatient.patient_id);
    } catch (err) {
      alert('Failed to log symptom: ' + err.message);
    } finally {
      setLoggingLoading(false);
    }
  };

  const handleSendChat = async (e) => {
    e.preventDefault();
    if (!inputMsg.trim()) return;

    const userText = inputMsg;
    setInputMsg('');
    const updated = [...chatMessages, { role: 'user', content: userText }];
    setChatMessages(updated);
    setChatLoading(true);

    try {
      const context = {
        patient_name: activePatient?.full_name,
        diagnosis: activePatient?.diagnosis_history
      };
      const res = await sendPatientChat(updated, activePatient?.patient_id, context);
      setChatMessages([...updated, { role: 'assistant', content: res.reply }]);
    } catch (err) {
      setChatMessages([...updated, { role: 'assistant', content: 'I am here for you! Please continue resting and drink plenty of fluids.' }]);
    } finally {
      setChatLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Empathetic Patient Welcome Banner */}
      <div className="bg-gradient-to-r from-emerald-600 to-teal-700 text-white rounded-2xl p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center space-x-2">
            <span className="bg-white/20 backdrop-blur-md text-white text-xs font-semibold px-3 py-1 rounded-full border border-white/30">
              💚 MyChart Care Portal
            </span>
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-white font-heading">
            Welcome back, {activePatient?.full_name || 'Patient'}
          </h2>
          <p className="text-xs text-emerald-100 max-w-2xl leading-relaxed">
            Your care team is actively guiding your recovery. Below is your personalized daily routine, medication adherence tracker, and interactive symptom logger.
          </p>
        </div>

        <div className="bg-white/10 backdrop-blur-md p-4 rounded-xl border border-white/20 text-xs text-emerald-100 space-y-1">
          <div className="font-semibold text-white flex items-center gap-1.5">
            <Stethoscope className="w-4 h-4 text-emerald-300" /> Attending Oncologist:
          </div>
          <div className="font-bold text-white text-sm">Dr. Sarah Jenkins, MD</div>
          <div className="text-[11px] text-emerald-200">Radiation Oncology Care Team</div>
        </div>
      </div>

      {/* Layperson Diagnosis Card */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
        <h3 className="text-sm font-bold text-slate-900 uppercase tracking-wider mb-2 font-heading flex items-center gap-2">
          <Smile className="w-4 h-4 text-emerald-600" />
          Understanding Your Condition & Recovery Plan
        </h3>
        <p className="text-xs text-slate-600 leading-relaxed">
          Your care team can share doctor-approved treatment details and advice here for{' '}
          <b className="text-slate-800">{activePatient?.diagnosis_history || 'your care'}</b>. A printable Doctor’s Advice Slip appears below after your doctor approves or modifies a plan.
        </p>
      </div>

      {doctorSlipError ? (
        <section role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {doctorSlipError}
        </section>
      ) : doctorSlip && (
        <section className="doctor-slip-print-target rounded-xl border border-emerald-200 bg-white p-5 shadow-xs" aria-labelledby="doctor-slip-title">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-emerald-700">Doctor-evaluated care</p>
              <h3 id="doctor-slip-title" className="mt-1 text-lg font-bold text-slate-900">Doctor’s Advice Slip</h3>
              <p className="mt-1 text-xs text-slate-600">
                Patient: {activePatient?.full_name || 'Patient'} · ID: {activePatient?.patient_id}
              </p>
              <p className="mt-1 text-xs text-slate-600">
                {doctorSlip.updated_at ? `Issued/updated: ${new Date(doctorSlip.updated_at).toLocaleString()}` : 'Doctor-reviewed plan'}
                {' · '}Status: {doctorSlip.status}
              </p>
            </div>
            <button
              type="button"
              onClick={() => window.print()}
              className="doctor-slip-print-action inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-800"
            >
              <Printer className="h-4 w-4" /> Print / Save as PDF
            </button>
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <div className="rounded-lg bg-slate-50 p-3">
              <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">Plan</p>
              <p className="mt-1 text-sm font-semibold text-slate-900">{doctorSlip.plan_type}</p>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">Technique</p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{doctorSlip.technique || 'Not specified'}</p>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">Prescribed schedule</p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">
                {doctorSlip.total_dose_gy != null ? `${doctorSlip.total_dose_gy} Gy` : 'Dose not specified'}
                {doctorSlip.fractions != null ? ` · ${doctorSlip.fractions} fractions` : ''}
                {doctorSlip.schedule ? ` · ${doctorSlip.schedule}` : ''}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 p-3">
              <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">Treatment intent</p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{doctorSlip.intent || 'Not specified'}</p>
            </div>
          </div>
          <div className="mt-3 rounded-lg border border-emerald-100 bg-emerald-50/60 p-4">
            <p className="text-xs font-bold uppercase tracking-wide text-emerald-900">Doctor’s advice and instructions</p>
            <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-800">
              {doctorSlip.patient_instructions?.trim() || 'No additional patient instructions were recorded.'}
            </p>
          </div>
          <p className="mt-3 text-[10px] leading-4 text-slate-500">
            This slip reflects the latest doctor-approved plan saved in your record. Contact your care team if you have questions; do not change treatment based on this printout alone.
          </p>
        </section>
      )}

      {/* Appointments from the patient record */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
        <div className="mb-4 flex items-center gap-2">
          <Calendar className="h-4 w-4 text-emerald-600" />
          <h3 className="text-sm font-bold text-slate-900 font-heading">Appointments</h3>
        </div>
        {appointmentsError ? (
          <p role="alert" className="text-xs text-rose-700">{appointmentsError}</p>
        ) : appointments.length ? (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {appointments.map((appointment) => (
              <div key={appointment.appointment_id} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-start justify-between gap-3">
                  <p className="text-sm font-semibold text-slate-900">{appointment.appointment_type}</p>
                  <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700">
                    {appointment.status}
                  </span>
                </div>
                <p className="mt-2 text-xs text-slate-600">
                  {appointment.appointment_date} · {appointment.appointment_time}
                </p>
                {appointment.notes && <p className="mt-2 text-xs leading-5 text-slate-500">{appointment.notes}</p>}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-500">No appointments are currently recorded for your patient profile.</p>
        )}
      </div>

      <PatientProgressChart symptoms={symptomHistory} loading={symptomsLoading} error={symptomsError} />

      {/* Medication Adherence Tracker Component */}
      <MedicationTracker patientName={activePatient?.full_name} />

      {/* Daily Routine & Symptom Logger Split Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* LEFT 2 COLS: Daily Care Routine Checklist */}
        <div className="lg:col-span-2 bg-white border border-slate-200 rounded-xl p-5 shadow-xs space-y-6">
          <h3 className="text-base font-bold text-slate-900 font-heading flex items-center gap-2">
            <Sun className="w-5 h-5 text-amber-500" />
            Your Personal Daily Care Routine
          </h3>

          {/* Morning Section */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold text-amber-700 bg-amber-50 px-3 py-1.5 rounded-lg border border-amber-200 inline-flex items-center gap-1.5">
              <Sun className="w-3.5 h-3.5 text-amber-600" /> Morning Tasks
            </h4>
            <div className="space-y-2">
              {carePlan.morning?.map((t, idx) => {
                const key = `m_${idx}`;
                const done = !!completedTasks[key];
                return (
                  <div
                    key={idx}
                    onClick={() => toggleTask(key)}
                    className={`p-3 rounded-xl border transition-all cursor-pointer flex items-center justify-between text-xs ${
                      done ? 'bg-slate-50 border-slate-200 text-slate-400 line-through' : 'bg-white border-slate-200 hover:border-emerald-300 text-slate-800'
                    }`}
                  >
                    <div className="flex items-center space-x-3">
                      <input
                        type="checkbox"
                        checked={done}
                        onChange={() => {}}
                        className="rounded text-emerald-600 focus:ring-emerald-500 w-4 h-4 cursor-pointer"
                      />
                      <span className="font-medium">{t.task}</span>
                    </div>
                    <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-600">{t.time}</span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Afternoon Section */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold text-blue-700 bg-blue-50 px-3 py-1.5 rounded-lg border border-blue-200 inline-flex items-center gap-1.5">
              <Coffee className="w-3.5 h-3.5 text-blue-600" /> Afternoon Tasks
            </h4>
            <div className="space-y-2">
              {carePlan.afternoon?.map((t, idx) => {
                const key = `a_${idx}`;
                const done = !!completedTasks[key];
                return (
                  <div
                    key={idx}
                    onClick={() => toggleTask(key)}
                    className={`p-3 rounded-xl border transition-all cursor-pointer flex items-center justify-between text-xs ${
                      done ? 'bg-slate-50 border-slate-200 text-slate-400 line-through' : 'bg-white border-slate-200 hover:border-emerald-300 text-slate-800'
                    }`}
                  >
                    <div className="flex items-center space-x-3">
                      <input
                        type="checkbox"
                        checked={done}
                        onChange={() => {}}
                        className="rounded text-emerald-600 focus:ring-emerald-500 w-4 h-4 cursor-pointer"
                      />
                      <span className="font-medium">{t.task}</span>
                    </div>
                    <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-600">{t.time}</span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Evening Section */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold text-indigo-700 bg-indigo-50 px-3 py-1.5 rounded-lg border border-indigo-200 inline-flex items-center gap-1.5">
              <Moon className="w-3.5 h-3.5 text-indigo-600" /> Evening & Rest Tasks
            </h4>
            <div className="space-y-2">
              {carePlan.evening?.map((t, idx) => {
                const key = `e_${idx}`;
                const done = !!completedTasks[key];
                return (
                  <div
                    key={idx}
                    onClick={() => toggleTask(key)}
                    className={`p-3 rounded-xl border transition-all cursor-pointer flex items-center justify-between text-xs ${
                      done ? 'bg-slate-50 border-slate-200 text-slate-400 line-through' : 'bg-white border-slate-200 hover:border-emerald-300 text-slate-800'
                    }`}
                  >
                    <div className="flex items-center space-x-3">
                      <input
                        type="checkbox"
                        checked={done}
                        onChange={() => {}}
                        className="rounded text-emerald-600 focus:ring-emerald-500 w-4 h-4 cursor-pointer"
                      />
                      <span className="font-medium">{t.task}</span>
                    </div>
                    <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-600">{t.time}</span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* RIGHT 1 COL: Interactive Body Map & Symptom Logger Form */}
        <div className="space-y-6">
          <VisualBodyMap
            selectedArea={selectedBodyArea}
            setSelectedArea={setSelectedBodyArea}
            onSelectSymptom={(s) => setSymptomName(s)}
          />

          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs space-y-5">
            <h3 className="text-base font-bold text-slate-900 font-heading flex items-center gap-2">
              <Heart className="w-5 h-5 text-red-500" /> Log Symptom for {selectedBodyArea}
            </h3>

            <form onSubmit={handleLogSymptom} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Symptom Type:</label>
                <select
                  value={symptomName}
                  onChange={(e) => setSymptomName(e.target.value)}
                  className="w-full text-xs bg-slate-50 border border-slate-300 rounded-lg p-2.5 font-medium"
                >
                  <option value="Headache">Headache / Head Pressure</option>
                  <option value="Shortness of Breath">Shortness of Breath / Cough</option>
                  <option value="Fatigue">Fatigue & Lethargy</option>
                  <option value="Nausea">Nausea / Loss of Appetite</option>
                  <option value="Dizziness">Dizziness or Balance Issues</option>
                  <option value="Pain">Pain (General / Focal)</option>
                </select>
              </div>

              <div>
                <div className="flex justify-between items-center mb-1">
                  <label className="text-xs font-semibold text-slate-700">Severity Level (1-10):</label>
                  <span className={`text-xs font-extrabold ${severity >= 7 ? 'text-red-600' : severity >= 4 ? 'text-amber-600' : 'text-emerald-600'}`}>
                    {severity} / 10
                  </span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="10"
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value)}
                  className="w-full h-2 bg-slate-200 rounded-lg appearance-none cursor-pointer accent-emerald-600"
                />
                <div className="flex justify-between text-[10px] text-slate-400 mt-1">
                  <span>1 (Mild)</span>
                  <span>5 (Moderate)</span>
                  <span>10 (Severe)</span>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Notes / Description:</label>
                <textarea
                  rows="2"
                  value={symptomNotes}
                  onChange={(e) => setSymptomNotes(e.target.value)}
                  placeholder="Describe how you are feeling..."
                  className="w-full text-xs bg-slate-50 border border-slate-300 rounded-lg p-2.5 font-medium"
                />
              </div>

              <button
                type="submit"
                disabled={loggingLoading}
                className="w-full bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs py-2.5 px-4 rounded-lg shadow-xs transition-all flex items-center justify-center gap-2"
              >
                {loggingLoading ? 'Evaluating with AI...' : 'Submit Symptom Log'}
              </button>
            </form>

            {/* AI Feedback Banner */}
            {latestEvalResult && (
              <div className={`p-4 rounded-xl border text-xs space-y-2 ${
                latestEvalResult.alert_doctor
                  ? 'bg-red-50 border-red-300 text-red-900'
                  : 'bg-emerald-50 border-emerald-300 text-emerald-900'
              }`}>
                <div className="font-bold flex items-center gap-1.5">
                  {latestEvalResult.alert_doctor ? (
                    <>
                      <AlertTriangle className="w-4 h-4 text-red-600" />
                      Doctor Alert Triggered ({latestEvalResult.risk_level})
                    </>
                  ) : (
                    <>
                      <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                      Symptom Logged ({latestEvalResult.risk_level})
                    </>
                  )}
                </div>
                <p className="text-[11.5px] leading-relaxed">{latestEvalResult.recommendation}</p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 24/7 AI Care Companion Chat */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-xs flex flex-col h-[400px]">
        <div className="p-4 border-b border-slate-200 bg-slate-50 rounded-t-xl flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Sparkles className="w-5 h-5 text-emerald-600" />
            <h3 className="text-sm font-bold text-slate-900 font-heading">
              24/7 AI Care Companion Assistant
            </h3>
          </div>
          <span className="text-[11px] text-emerald-700 font-medium bg-emerald-100 px-2.5 py-0.5 rounded-full">
            Empathetic Care Active
          </span>
        </div>

        <div className="flex-1 p-4 overflow-y-auto space-y-4">
          {chatMessages.map((msg, idx) => (
            <div
              key={idx}
              className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-3 text-xs font-medium ${
                  msg.role === 'user'
                    ? 'bg-emerald-600 text-white rounded-br-none'
                    : 'bg-slate-100 text-slate-800 rounded-bl-none border border-slate-200'
                }`}
              >
                <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
              </div>
            </div>
          ))}
        </div>

        <form onSubmit={handleSendChat} className="p-4 border-t border-slate-200 bg-slate-50 rounded-b-xl flex gap-3">
          <input
            type="text"
            value={inputMsg}
            onChange={(e) => setInputMsg(e.target.value)}
            placeholder="Ask anything (e.g. 'What foods are best for energy during treatment?')"
            className="flex-1 text-xs bg-white border border-slate-300 rounded-xl px-4 py-3 font-medium focus:ring-2 focus:ring-emerald-500"
          />
          <button
            type="submit"
            disabled={chatLoading || !inputMsg.trim()}
            className="bg-emerald-600 hover:bg-emerald-700 text-white px-5 py-3 rounded-xl font-semibold text-xs transition-colors flex items-center gap-1.5 disabled:opacity-50"
          >
            <Send className="w-4 h-4" /> Send
          </button>
        </form>
      </div>
    </div>
  );
}

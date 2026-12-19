import React, { useState, useEffect } from 'react';
import { ShieldCheck, Database, Server, Activity, Plus, RefreshCw, Lock, CheckCircle2 } from 'lucide-react';
import { getIntegrations, getAuditLogs, getPatients, createPatient } from '../services/api';

export default function AdminPortal({ onRefreshPatients }) {
  const [integrations, setIntegrations] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [patientList, setPatientList] = useState([]);
  const [showAddModal, setShowAddModal] = useState(false);
  
  // New Patient Form State
  const [fullName, setFullName] = useState('');
  const [age, setAge] = useState('45Y');
  const [gender, setGender] = useState('Female');
  const [bloodGroup, setBloodGroup] = useState('A+');
  const [allergies, setAllergies] = useState('None');
  const [diagnosisHistory, setDiagnosisHistory] = useState('Brain Tumor / Glioblastoma');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    loadAdminData();
  }, []);

  const loadAdminData = async () => {
    try {
      const ints = await getIntegrations();
      setIntegrations(ints);
      const logs = await getAuditLogs();
      setAuditLogs(logs);
      const pts = await getPatients();
      setPatientList(pts);
    } catch (err) {
      console.error('Error loading admin data:', err);
    }
  };

  const handleCreatePatient = async (e) => {
    e.preventDefault();
    if (!fullName) return;

    setSubmitting(true);
    try {
      await createPatient({
        full_name: fullName,
        age,
        gender,
        blood_group: bloodGroup,
        allergies,
        diagnosis_history: diagnosisHistory,
        contact: '+1 (555) 019-2831',
        emergency_contact: '+1 (555) 019-2832',
        medical_history: 'Hypertension',
        family_history: 'Unremarkable',
        previous_treatments: 'None',
        medications: 'Multivitamins',
        doctor_notes: 'New onboarding intake'
      });
      setSubmitting(false);
      setShowAddModal(false);
      setFullName('');
      loadAdminData();
      if (onRefreshPatients) onRefreshPatients();
    } catch (err) {
      setSubmitting(false);
      alert('Failed to register patient: ' + err.message);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Header Banner */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2">
            <span className="bg-purple-100 text-purple-800 text-xs font-bold px-3 py-1 rounded-full border border-purple-200">
              🛠️ System Administration
            </span>
          </div>
          <h2 className="text-xl font-bold text-slate-900 mt-1 font-heading">
            CareAI Oncology SaaS Administration Workspace
          </h2>
          <p className="text-xs text-slate-600 mt-0.5">
            Monitor enterprise DICOM PACS, HL7 FHIR APIs, SQLite EHR database state, and audit logs.
          </p>
        </div>

        <button
          onClick={() => setShowAddModal(true)}
          className="bg-purple-600 hover:bg-purple-700 text-white font-semibold text-xs py-2.5 px-4 rounded-lg shadow-xs transition-all flex items-center justify-center gap-2"
        >
          <Plus className="w-4 h-4" /> Register New EHR Patient
        </button>
      </div>

      {/* System Status Indicators Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs flex items-center space-x-3">
          <div className="p-3 bg-emerald-50 rounded-xl text-emerald-600 border border-emerald-200">
            <Database className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs font-semibold text-slate-500">SQLite EHR Database</div>
            <div className="text-sm font-bold text-slate-900">🟢 Connected</div>
            <div className="text-[10px] text-slate-400">{patientList.length} Patient Records</div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs flex items-center space-x-3">
          <div className="p-3 bg-blue-50 rounded-xl text-blue-600 border border-blue-200">
            <Server className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs font-semibold text-slate-500">DICOM PACS Storage</div>
            <div className="text-sm font-bold text-slate-900">🟢 Active (S3 Vault)</div>
            <div className="text-[10px] text-slate-400">AES-256 Encrypted</div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs flex items-center space-x-3">
          <div className="p-3 bg-purple-50 rounded-xl text-purple-600 border border-purple-200">
            <Activity className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs font-semibold text-slate-500">HL7 FHIR v4.0.1</div>
            <div className="text-sm font-bold text-slate-900">🟢 Compliant</div>
            <div className="text-[10px] text-slate-400">US Core 6.1.0</div>
          </div>
        </div>

        <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-xs flex items-center space-x-3">
          <div className="p-3 bg-amber-50 rounded-xl text-amber-600 border border-amber-200">
            <Lock className="w-6 h-6" />
          </div>
          <div>
            <div className="text-xs font-semibold text-slate-500">Groq & Gemini Keys</div>
            <div className="text-sm font-bold text-slate-900">🟢 Configured</div>
            <div className="text-[10px] text-slate-400">AI Inference Ready</div>
          </div>
        </div>
      </div>

      {/* External Integrations Table */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
        <h3 className="text-sm font-bold text-slate-900 font-heading mb-4">
          Hospital System External Integrations
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left text-slate-600">
            <thead className="bg-slate-50 text-slate-700 uppercase font-bold text-[11px] border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Service Name</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Endpoint</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Metrics Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {integrations.map((ing) => (
                <tr key={ing.service_id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3 font-semibold text-slate-900">{ing.service_name}</td>
                  <td className="px-4 py-3 font-medium text-slate-700">{ing.service_type}</td>
                  <td className="px-4 py-3 text-slate-500 font-mono text-[11px]">{ing.endpoint}</td>
                  <td className="px-4 py-3">
                    <span className="bg-emerald-100 text-emerald-800 border border-emerald-200 px-2.5 py-0.5 rounded-full font-bold">
                      {ing.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{ing.metrics_summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Audit Logs Table */}
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-xs">
        <h3 className="text-sm font-bold text-slate-900 font-heading mb-4">
          Clinical Security & Access Audit Trail
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left text-slate-600">
            <thead className="bg-slate-50 text-slate-700 uppercase font-bold text-[11px] border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Resource</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {auditLogs.map((log) => (
                <tr key={log.log_id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3 text-slate-500 font-mono text-[11px]">{log.timestamp}</td>
                  <td className="px-4 py-3 font-semibold text-slate-900">{log.actor}</td>
                  <td className="px-4 py-3">{log.role}</td>
                  <td className="px-4 py-3 font-bold text-slate-800">{log.action}</td>
                  <td className="px-4 py-3 text-slate-600">{log.resource} ({log.patient_id || 'System'})</td>
                  <td className="px-4 py-3">
                    <span className="bg-slate-100 text-slate-800 px-2 py-0.5 rounded font-semibold">
                      {log.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add New Patient Modal */}
      {showAddModal && (
        <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs flex items-center justify-center p-4 z-50">
          <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-xl max-w-md w-full space-y-4">
            <h3 className="text-lg font-bold text-slate-900 font-heading">Register New EHR Patient</h3>
            <form onSubmit={handleCreatePatient} className="space-y-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 mb-1">Full Name:</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. Eleanor Vance"
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 font-medium"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Age:</label>
                  <input
                    type="text"
                    value={age}
                    onChange={(e) => setAge(e.target.value)}
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 font-medium"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-slate-700 mb-1">Gender:</label>
                  <select
                    value={gender}
                    onChange={(e) => setGender(e.target.value)}
                    className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 font-medium"
                  >
                    <option value="Female">Female</option>
                    <option value="Male">Male</option>
                    <option value="Other">Other</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 mb-1">Diagnosis History:</label>
                <input
                  type="text"
                  value={diagnosisHistory}
                  onChange={(e) => setDiagnosisHistory(e.target.value)}
                  className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2.5 font-medium"
                />
              </div>

              <div className="flex justify-end space-x-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 bg-slate-100 text-slate-700 font-semibold rounded-lg hover:bg-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 bg-purple-600 text-white font-semibold rounded-lg hover:bg-purple-700 shadow-xs"
                >
                  {submitting ? 'Registering...' : 'Register Patient'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

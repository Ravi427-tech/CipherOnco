import React, { useState, useEffect, useCallback } from 'react';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
import DoctorWorkstation from './components/DoctorWorkstation';
import PatientPortal from './components/PatientPortal';
import AdminPortal from './components/AdminPortal';
import SettingsPage from './components/SettingsPage';
import LoginPage from './components/LoginPage';
import FederatedLearningPage from './components/FederatedLearningPage';
import { getPatient, getPatients, logoutSession } from './services/api';

const SESSION_KEY = 'careai-demo-session';

function readSession() {
  const storedSession = sessionStorage.getItem(SESSION_KEY);
  if (!storedSession) return null;

  try {
    const session = JSON.parse(storedSession);
    if (
      !['patient', 'doctor'].includes(session.role) ||
      typeof session.userId !== 'string' ||
      typeof session.phone !== 'string' ||
      session.otpVerified !== true ||
      typeof session.access_token !== 'string'
    ) {
      sessionStorage.removeItem(SESSION_KEY);
      sessionStorage.removeItem('careai-access-token');
      return null;
    }
    sessionStorage.setItem('careai-access-token', session.access_token);
    return session;
  } catch (error) {
    console.warn('Stored demo session was invalid and has been cleared.', error);
    sessionStorage.removeItem(SESSION_KEY);
    sessionStorage.removeItem('careai-access-token');
    return null;
  }
}

export default function App() {
  const [activeNav, setActiveNav] = useState('dashboard');
  const [activePortal, setActivePortal] = useState('doctor');
  const [patients, setPatients] = useState([]);
  const [activePatientId, setActivePatientId] = useState('');
  const [loading, setLoading] = useState(true);
  const [account, setAccount] = useState(readSession);

  const handleSignIn = (user) => {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(user));
    sessionStorage.setItem('careai-access-token', user.access_token);
    setAccount(user);
    setActivePatientId('');
    setActivePortal(user.role === 'patient' ? 'patient' : 'doctor');
    setActiveNav(user.role === 'patient' ? 'patient_portal' : 'dashboard');
  };

  const handleSignOut = async () => {
    try {
      await logoutSession();
    } catch (error) {
      console.error('Could not revoke the session on the server:', error);
    } finally {
      sessionStorage.removeItem(SESSION_KEY);
      sessionStorage.removeItem('careai-access-token');
      setAccount(null);
      setPatients([]);
      setActivePatientId('');
      setActiveNav('dashboard');
      setActivePortal('doctor');
    }
  };

  useEffect(() => {
    const handleExpiredSession = () => {
      setAccount(null);
      setPatients([]);
      setActivePatientId('');
      setActiveNav('dashboard');
      setActivePortal('doctor');
    };
    window.addEventListener('careai-session-expired', handleExpiredSession);
    return () => window.removeEventListener('careai-session-expired', handleExpiredSession);
  }, []);

  const loadPatients = useCallback(async () => {
    try {
      return account?.role === 'patient'
        ? [await getPatient(account.userId)]
        : await getPatients();
    } catch (err) {
      console.error('Failed to load patients:', err);
      return [];
    }
  }, [account]);

  const updatePatients = useCallback((data) => {
    setPatients(data);
    const phoneDigits = account?.phone?.replace(/\D/g, '');
    const matchingPatient = account?.role === 'patient' && phoneDigits
      ? data.find((patient) => patient.contact?.replace(/\D/g, '') === phoneDigits)
      : null;
    setActivePatientId((current) => current || (
      account?.role === 'patient'
        ? matchingPatient?.patient_id || account.userId
        : data[0]?.patient_id || ''
    ));
    setLoading(false);
  }, [account]);

  const refreshPatients = useCallback(async () => {
    updatePatients(await loadPatients());
  }, [loadPatients, updatePatients]);

  useEffect(() => {
    let isCurrent = true;
    if (account) {
      loadPatients().then((data) => {
        if (isCurrent) updatePatients(data);
      });
    }
    return () => {
      isCurrent = false;
    };
  }, [account, loadPatients, updatePatients]);

  const activePatient = patients.find(p => p.patient_id === activePatientId) || (account?.role === 'patient' ? undefined : patients[0]);
  const signedInProfile = account?.role === 'patient' && activePatient
    ? { ...account, fullName: activePatient.full_name, userId: activePatient.patient_id }
    : account;

  if (!account) {
    return <LoginPage onSignIn={handleSignIn} />;
  }

  return (
    <div className="app-shell min-h-screen flex flex-col font-sans antialiased selection:bg-blue-500 selection:text-white">
      {/* Top Dark Header */}
      <Header
        activeNav={activeNav}
        setActiveNav={setActiveNav}
        activePortal={activePortal}
        setActivePortal={setActivePortal}
        patients={patients}
        activePatientId={activePatientId}
        setActivePatientId={setActivePatientId}
        account={signedInProfile}
        activePatient={activePatient}
        onOpenSettings={() => setActiveNav('settings')}
      />

      {/* Main Body with Sidebar + Workspace Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Dark Sidebar Navigation */}
        <Sidebar
          activeNav={activeNav}
          setActiveNav={setActiveNav}
          activePortal={activePortal}
          setActivePortal={setActivePortal}
          onSignOut={handleSignOut}
          role={account.role}
        />

        {/* Workspace Canvas Area */}
        <main className="workspace-content flex-1 p-4 sm:p-5 overflow-y-auto">
          <div className="max-w-[1800px] mx-auto">
            {activeNav === 'federated_analytics' && account.role === 'doctor' ? (
              <FederatedLearningPage />
            ) : activeNav === 'settings' ? (
              <SettingsPage account={signedInProfile} activePatient={activePatient} onSignOut={handleSignOut} />
            ) : activeNav === 'treatment' ? (
              loading ? (
                <div className="flex items-center justify-center h-64 text-slate-400 text-sm font-semibold">
                  Connecting to CareAI Clinical Workstation...
                </div>
              ) : (
                <DoctorWorkstation activePatient={activePatient} patients={patients} onSelectPatient={setActivePatientId} initialTab="treatment" />
              )
            ) : loading ? (
              <div className="flex items-center justify-center h-64 text-slate-400 text-sm font-semibold">
                Connecting to CareAI Clinical Workstation...
              </div>
            ) : account.role === 'patient' && !activePatient ? (
              <section className="mx-auto max-w-xl rounded-2xl border border-amber-500/30 bg-amber-500/5 p-6 text-center text-slate-100">
                <h1 className="text-xl font-bold font-heading">No patient record is linked to this phone</h1>
                <p className="mt-2 text-sm text-slate-400">Sign out and use a phone number saved on a sample patient profile.</p>
                <button onClick={handleSignOut} className="mt-4 rounded-lg border border-slate-600 px-4 py-2 text-sm font-semibold hover:bg-slate-800">Sign out</button>
              </section>
            ) : activePortal === 'doctor' ? (
              <DoctorWorkstation activePatient={activePatient} patients={patients} onSelectPatient={setActivePatientId} initialTab="dashboard" />
            ) : activePortal === 'patient' ? (
              <PatientPortal activePatient={activePatient} />
            ) : (
              <AdminPortal onRefreshPatients={refreshPatients} />
            )}
          </div>
        </main>
      </div>

      {/* Bottom Footer Bar */}
      <footer className="app-footer border-t py-2.5 px-6 text-center text-xs">
        <div className="max-w-[1800px] mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <div>
            <b>CareAI Oncology Platform</b> v3.5 | Clinical Radiation Oncology Workstation
          </div>
          <div className="flex items-center space-x-4 text-[11px] text-slate-500">
            <span>HL7 FHIR v4 Interoperability</span>
            <span>•</span>
            <span>SHAP Explainability</span>
            <span>•</span>
            <span>Demo only · No production security controls</span>
          </div>
        </div>
      </footer>
    </div>
  );
}

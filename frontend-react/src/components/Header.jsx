import React from 'react';
import { Stethoscope, UserCheck } from 'lucide-react';

export default function Header({
  activeNav,
  setActiveNav,
  activePortal,
  setActivePortal,
  patients,
  activePatientId,
  setActivePatientId,
  account,
  activePatient,
  onOpenSettings
}) {
  return (
    <header className="app-header sticky top-0 z-50 select-none">
      <div className="max-w-[1800px] mx-auto px-4 py-2.5 flex items-center justify-between gap-4">
        {/* Left Hospital Title & Online Status Badge */}
        <div className="flex items-center space-x-4">
          <div className="flex items-center space-x-2.5">
            <div className="p-2 bg-blue-600 rounded-lg text-white shadow-sm">
              <Stethoscope className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-white font-heading uppercase">
                CareAI Comprehensive Cancer Center
              </h1>
              <p className="text-[10px] text-blue-300 font-medium">
                Clinical Oncology & Precision Radiation Therapy Platform
              </p>
            </div>
          </div>

          {/* Green Glowing ONLINE Badge */}
          <div className="flex items-center space-x-2 bg-emerald-500/20 border border-emerald-500/30 px-3 py-1 rounded-full text-emerald-300 text-[11px] font-bold">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
            <span>ONLINE</span>
          </div>
        </div>

        {/* Center / Top Right Header Nav Tabs */}
        {account?.role === 'doctor' && <div className="hidden md:flex items-center space-x-6 text-xs font-semibold">
          <button
            onClick={() => { setActiveNav('dashboard'); setActivePortal('doctor'); }}
            className={`py-1 px-3 rounded-lg transition-colors ${
              activePortal === 'doctor' && activeNav === 'dashboard'
                ? 'bg-blue-600 text-white font-bold shadow-xs'
                : 'text-slate-300 hover:text-white hover:bg-slate-800'
            }`}
          >
            Dashboard
          </button>

          <button
            onClick={() => { setActiveNav('treatment'); setActivePortal('doctor'); }}
            className={`py-1 px-3 rounded-lg transition-colors ${
              activeNav === 'treatment'
                ? 'bg-blue-600 text-white font-bold shadow-xs'
                : 'text-slate-300 hover:text-white hover:bg-slate-800'
            }`}
          >
            Treatment Plan & DVH
          </button>

          <button
            onClick={() => { setActiveNav('admin_portal'); setActivePortal('admin'); }}
            className={`py-1 px-3 rounded-lg transition-colors ${
              activePortal === 'admin'
                ? 'bg-purple-600 text-white font-bold shadow-xs'
                : 'text-slate-300 hover:text-white hover:bg-slate-800'
            }`}
          >
            System Admin
          </button>
        </div>}

        {/* Right Patient Profile Selector & Doctor Profile */}
        <div className="flex items-center space-x-4">
          {/* Patient Selector Dropdown */}
          {account?.role === 'doctor' && <div className="flex items-center space-x-2 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg text-xs">
            <UserCheck className="w-3.5 h-3.5 text-blue-400" />
            <select
              value={activePatientId}
              onChange={(e) => setActivePatientId(e.target.value)}
              className="bg-transparent text-white font-semibold focus:outline-none cursor-pointer text-xs"
            >
              {patients.map((p) => (
                <option key={p.patient_id} value={p.patient_id} className="bg-slate-900 text-white">
                  {p.full_name} ({p.patient_id} - {p.age})
                </option>
              ))}
            </select>
          </div>}

          {/* Doctor Avatar Profile */}
          <div className="flex items-center space-x-2.5 border-l border-slate-800 pl-4">
            <button
              onClick={onOpenSettings}
              className="flex items-center gap-2.5 rounded-lg px-2 py-1 hover:bg-slate-800/70 transition-colors text-left"
              title="Open profile settings"
            >
              <span className="w-8 h-8 rounded-full border border-blue-500/50 bg-blue-600/20 text-blue-200 flex items-center justify-center text-xs font-bold">
                {(account?.fullName || 'U').trim().charAt(0).toUpperCase()}
              </span>
              <span className="hidden lg:block">
                <span className="block text-xs font-bold text-white leading-tight">{account?.fullName || 'Clinical user'}</span>
                <span className="block text-[10px] text-blue-300">
                  {account?.role === 'doctor' ? `Doctor ID: ${account.userId}` : `Patient ID: ${activePatient?.patient_id || account?.userId || 'Loading'}`}
                </span>
              </span>
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}

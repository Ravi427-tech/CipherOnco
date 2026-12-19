import React from 'react';
import {
  LayoutDashboard, Stethoscope, Settings, FileText,
  HelpCircle, LogOut, ShieldCheck, HeartHandshake, Network
} from 'lucide-react';

export default function Sidebar({ activeNav, setActiveNav, activePortal, setActivePortal, onSignOut, role }) {
  return (
    <aside className="app-sidebar w-16 border-r flex flex-col items-center py-4 justify-between select-none">
      {/* Top Nav Icon Links */}
      <div className="space-y-6 w-full flex flex-col items-center">
        {/* Main Logo / App Icon */}
        <div className="p-2.5 bg-blue-600 rounded-xl text-white shadow-md cursor-pointer hover:bg-blue-500 transition-colors">
          <Stethoscope className="w-5 h-5" />
        </div>

        <nav className="space-y-3 w-full flex flex-col items-center">
          {role === 'doctor' ? (
            <>
              <button
                onClick={() => { setActiveNav('dashboard'); setActivePortal('doctor'); }}
                className={`p-3 rounded-xl transition-all ${
                  activeNav === 'dashboard' && activePortal === 'doctor'
                    ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30'
                    : 'text-slate-400 hover:text-white hover:bg-slate-800/60'
                }`}
                title="Dashboard Workstation"
                aria-label="Dashboard Workstation"
              >
                <LayoutDashboard className="w-5 h-5" />
              </button>

              <button
                onClick={() => { setActiveNav('treatment'); setActivePortal('doctor'); }}
                className={`p-3 rounded-xl transition-all ${
                  activeNav === 'treatment'
                    ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30'
                    : 'text-slate-400 hover:text-white hover:bg-slate-800/60'
                }`}
                title="Treatment Plan & DVH Analysis"
                aria-label="Treatment Plan and DVH Analysis"
              >
                <FileText className="w-5 h-5" />
              </button>

              <button
                onClick={() => { setActiveNav('federated_analytics'); setActivePortal('doctor'); }}
                className={`p-3 rounded-xl transition-all ${
                  activeNav === 'federated_analytics'
                    ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30'
                    : 'text-slate-400 hover:text-white hover:bg-slate-800/60'
                }`}
                title="Federated Learning"
                aria-label="Federated Learning"
              >
                <Network className="w-5 h-5" />
              </button>

              <button
                onClick={() => { setActiveNav('admin_portal'); setActivePortal('admin'); }}
                className={`p-3 rounded-xl transition-all ${
                  activePortal === 'admin'
                    ? 'bg-purple-600/20 text-purple-400 border border-purple-500/30'
                    : 'text-slate-400 hover:text-white hover:bg-slate-800/60'
                }`}
                title="System Administration"
                aria-label="System Administration"
              >
                <ShieldCheck className="w-5 h-5" />
              </button>
            </>
          ) : (
            <button
              onClick={() => { setActiveNav('patient_portal'); setActivePortal('patient'); }}
              className={`p-3 rounded-xl transition-all ${
                activePortal === 'patient'
                  ? 'bg-emerald-600/20 text-emerald-400 border border-emerald-500/30'
                  : 'text-slate-400 hover:text-white hover:bg-slate-800/60'
              }`}
              title="Patient Portal"
              aria-label="Patient Portal"
            >
              <HeartHandshake className="w-5 h-5" />
            </button>
          )}

          <button
            onClick={() => setActiveNav('settings')}
            className={`p-3 rounded-xl transition-all ${
              activeNav === 'settings'
                ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30'
                : 'text-slate-400 hover:text-white hover:bg-slate-800/60'
            }`}
            title="Settings & System Configuration"
          >
            <Settings className="w-5 h-5" />
          </button>
        </nav>
      </div>

      {/* Bottom Help & Logout Buttons */}
      <div className="space-y-3 w-full flex flex-col items-center">
        <button
          onClick={() => alert('CareAI Oncology Platform Version 3.5\nDocumentation & Clinical Help active.')}
          className="p-3 text-slate-400 hover:text-white hover:bg-slate-800/60 rounded-xl transition-colors"
          title="Clinical Support & Help"
        >
          <HelpCircle className="w-5 h-5" />
        </button>
        <button
          onClick={onSignOut}
          className="p-3 text-slate-400 hover:text-red-400 hover:bg-slate-800/60 rounded-xl transition-colors"
          title="Sign out"
          aria-label="Sign out"
        >
          <LogOut className="w-5 h-5" />
        </button>
      </div>
    </aside>
  );
}

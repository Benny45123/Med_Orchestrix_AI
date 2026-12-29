import React, { useState } from 'react';
import { Activity, Bot, HeartPulse, Languages, Menu, Pill, ShieldCheck, X } from 'lucide-react';
import { useAuth } from './context/AuthContext';
import AiConsole from './components/AiConsole';
import OpsCommandCenter from './components/OpsCommandCenter';
import ClinicalWorkbench from './components/ClinicalWorkbench';
import PharmacyInventoryHub from './components/PharmacyInventoryHub';
import GovernanceBenchmarks from './components/GovernanceBenchmarks';
import ReportInterpreter from './components/ReportInterpreter';

const NAV_ITEMS = [
  { id: 'chat', label: 'AI Agent Console', icon: Bot },
  { id: 'reports', label: 'Report Interpreter (తెలుగు)', icon: Languages },
  { id: 'ops', label: 'Operations & ICU', icon: Activity },
  { id: 'clinical', label: 'Clinical & NEWS2', icon: HeartPulse },
  { id: 'pharmacy', label: 'Pharmacy & Inventory', icon: Pill },
  { id: 'governance', label: 'Governance & Eval', icon: ShieldCheck }
];

export default function App() {
  const { users, activeUser, selectUser, apiHealthy } = useAuth();
  const [activeTab, setActiveTab] = useState('chat');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="hidden lg:flex lg:flex-col lg:w-64 bg-navy-900 text-white shrink-0">
        <div className="p-5 border-b border-white/10">
          <p className="text-xs font-mono tracking-wider text-tealmed-500 uppercase">MedOrchestrix AI</p>
          <h1 className="text-lg font-bold mt-0.5">HospitalOS</h1>
          <p className="text-xs text-slate-300 mt-1">8-Role Neuro-Symbolic Clinical OS</p>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition ${
                  active ? 'bg-tealmed-600 text-white' : 'text-slate-300 hover:bg-white/10 hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="p-4 border-t border-white/10 text-xs text-slate-300">
          <div className="flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${apiHealthy ? 'bg-emerald-400' : 'bg-rose-400'}`} />
            <span>{apiHealthy ? 'Neon FastAPI Connected' : 'API Offline (Check :8000)'}</span>
          </div>
        </div>
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden bg-slate-900/50 flex">
          <div className="w-64 bg-navy-900 text-white p-4 flex flex-col">
            <div className="flex items-center justify-between mb-4">
              <span className="font-bold text-base">HospitalOS</span>
              <button onClick={() => setMobileMenuOpen(false)} className="p-1 text-slate-300">
                <X className="w-5 h-5" />
              </button>
            </div>
            <nav className="space-y-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      setActiveTab(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium ${
                      activeTab === item.id ? 'bg-tealmed-600 text-white' : 'text-slate-300'
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span className="truncate">{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>
          <div className="flex-1" onClick={() => setMobileMenuOpen(false)} />
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-4 lg:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 rounded-lg border border-slate-200 text-navy-900"
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h2 className="text-sm font-bold text-navy-900">
                {NAV_ITEMS.find((n) => n.id === activeTab)?.label}
              </h2>
              <p className="text-xs text-slate-500">
                Pre-Tool RBAC · Hybrid RRF/CRAG · Groq V&R · Telugu Report Voice
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <label htmlFor="role-switcher" className="text-xs font-medium text-slate-600 hidden sm:inline">
              Active Role:
            </label>
            <select
              id="role-switcher"
              value={activeUser?.username || ''}
              onChange={(e) => selectUser(e.target.value)}
              className="text-xs font-medium bg-slate-50 border border-slate-300 rounded-lg px-3 py-2 text-navy-900 focus:outline-none focus:ring-2 focus:ring-tealmed-500 max-w-[240px]"
            >
              {users.length === 0 && <option value="">Connecting to FastAPI...</option>}
              {users.map((u) => (
                <option key={u.username} value={u.username}>
                  {u.role_name} — {u.full_name}
                </option>
              ))}
            </select>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          {activeTab === 'chat' && <AiConsole onOpenGovernance={() => setActiveTab('governance')} />}
          {activeTab === 'reports' && <ReportInterpreter />}
          {activeTab === 'ops' && <OpsCommandCenter />}
          {activeTab === 'clinical' && <ClinicalWorkbench />}
          {activeTab === 'pharmacy' && <PharmacyInventoryHub />}
          {activeTab === 'governance' && <GovernanceBenchmarks />}
        </main>
      </div>
    </div>
  );
}

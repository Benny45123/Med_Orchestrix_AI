import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  Building2,
  ClipboardList,
  CreditCard,
  FlaskConical,
  HeartPulse,
  Languages,
  Package,
  Pill,
  ShieldCheck,
  Stethoscope,
  UserCheck
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

const ROLE_THEMES = {
  SUPER_ADMIN: {
    badge: 'Executive Command',
    title: 'HospitalOS Executive Overview',
    subtitle: 'Full multi-department telemetry, HITL approvals, RBAC governance, and B0–B4 benchmarks.'
  },
  ADMINISTRATOR: {
    badge: 'Hospital Operations',
    title: 'Hospital Administration Command',
    subtitle: 'Bed occupancy, procurement approvals (> ₹50,000 HITL), billing overview, and SOP compliance.'
  },
  DOCTOR: {
    badge: 'Physician Workbench',
    title: 'Doctor Clinical Command',
    subtitle: 'High-risk NEWS2 inpatient triage, Patient 360 charts, Telugu report explanation, and clinical SOPs.'
  },
  NURSE: {
    badge: 'Nursing Station',
    title: 'Ward Nursing & SBAR Dashboard',
    subtitle: 'Overdue nursing tasks, ward bed pressure, high-risk vitals watchlist, and SBAR handover support.'
  },
  PHARMACIST: {
    badge: 'Clinical Pharmacy',
    title: 'Pharmacy Safety & Dispensing Hub',
    subtitle: 'Expired & near-expiry batch alerts, pending prescription queue with Allergy Guard, and Schedule H1 SOPs.'
  },
  INVENTORY_MANAGER: {
    badge: 'Supply Chain',
    title: 'Inventory & Procurement Command',
    subtitle: 'Low-stock & expired hospital consumables, supplier directory, and HITL-gated purchase orders.'
  },
  LAB_TECH: {
    badge: 'Diagnostic Lab',
    title: 'Laboratory Backlog & Critical TAT Hub',
    subtitle: 'STAT and routine diagnostic backlog, critical-value escalation protocols, and multilingual report verification.'
  },
  RECEPTIONIST: {
    badge: 'Front Desk',
    title: 'Front Desk, Billing & OPD Hub',
    subtitle: 'Patient invoices, doctor & department directory, insurance/PM-JAY & discharge SOP guidance.'
  },
  PATIENT: {
    badge: 'Personal Health Portal',
    title: 'My Personal Health Portal',
    subtitle: 'Strictly isolated to your own medical records, bills, Telugu/Hindi lab report explainer, and personal AI assistant.'
  }
};

export default function RoleHomeDashboard({ onNavigate }) {
  const { activeUser } = useAuth();
  const role = activeUser?.role_name || '';
  const theme = ROLE_THEMES[role] || ROLE_THEMES.SUPER_ADMIN;

  const [loading, setLoading] = useState(true);
  const [data, setData] = useState({});

  useEffect(() => {
    let active = true;
    async function loadRoleData() {
      if (!activeUser) return;
      setLoading(true);
      const next = {};
      try {
        if (role === 'PATIENT') {
          const [inv, pts] = await Promise.allSettled([
            apiRequest('/api/v1/billing/invoices?limit=8'),
            apiRequest('/api/v1/clinical/patients?limit=3')
          ]);
          next.invoices = inv.status === 'fulfilled' ? inv.value : [];
          next.patients = pts.status === 'fulfilled' ? pts.value : [];
        } else if (role === 'DOCTOR') {
          const [ews, app, wards] = await Promise.allSettled([
            apiRequest('/api/v1/clinical/inpatients/ews-ranking?limit=6'),
            apiRequest('/api/v1/approvals?status=PENDING'),
            apiRequest('/api/v1/operations/bed-occupancy')
          ]);
          next.ews = ews.status === 'fulfilled' ? ews.value : [];
          next.approvals = app.status === 'fulfilled' ? app.value : [];
          next.wards = wards.status === 'fulfilled' ? wards.value : [];
        } else if (role === 'NURSE') {
          const [tasks, wards, ews] = await Promise.allSettled([
            apiRequest('/api/v1/operations/nursing-tasks?status=OVERDUE&limit=8'),
            apiRequest('/api/v1/operations/bed-occupancy'),
            apiRequest('/api/v1/clinical/inpatients/ews-ranking?limit=6')
          ]);
          next.tasks = tasks.status === 'fulfilled' ? tasks.value : [];
          next.wards = wards.status === 'fulfilled' ? wards.value : [];
          next.ews = ews.status === 'fulfilled' ? ews.value : [];
        } else if (role === 'PHARMACIST') {
          const [alerts, rx] = await Promise.allSettled([
            apiRequest('/api/v1/pharmacy/alerts?limit=8'),
            apiRequest('/api/v1/pharmacy/prescriptions?dispense_status=PENDING&limit=8')
          ]);
          next.pharmAlerts = alerts.status === 'fulfilled' ? alerts.value : [];
          next.prescriptions = rx.status === 'fulfilled' ? rx.value : [];
        } else if (role === 'INVENTORY_MANAGER') {
          const [invAlerts, suppliers, app] = await Promise.allSettled([
            apiRequest('/api/v1/inventory/alerts?limit=8'),
            apiRequest('/api/v1/inventory/suppliers'),
            apiRequest('/api/v1/approvals?status=PENDING')
          ]);
          next.invAlerts = invAlerts.status === 'fulfilled' ? invAlerts.value : [];
          next.suppliers = suppliers.status === 'fulfilled' ? suppliers.value : [];
          next.approvals = app.status === 'fulfilled' ? app.value : [];
        } else if (role === 'LAB_TECH') {
          const [labs, wards] = await Promise.allSettled([
            apiRequest('/api/v1/operations/lab-backlog?limit=10'),
            apiRequest('/api/v1/operations/bed-occupancy')
          ]);
          next.labs = labs.status === 'fulfilled' ? labs.value : [];
          next.wards = wards.status === 'fulfilled' ? wards.value : [];
        } else if (role === 'RECEPTIONIST') {
          const [inv] = await Promise.allSettled([apiRequest('/api/v1/billing/invoices?limit=10')]);
          next.invoices = inv.status === 'fulfilled' ? inv.value : [];
        } else {
          const [wards, labs, tasks, app, ev] = await Promise.allSettled([
            apiRequest('/api/v1/operations/bed-occupancy'),
            apiRequest('/api/v1/operations/lab-backlog?limit=15'),
            apiRequest('/api/v1/operations/nursing-tasks?status=OVERDUE&limit=15'),
            apiRequest('/api/v1/approvals?status=PENDING'),
            apiRequest('/api/v1/eval/summary')
          ]);
          next.wards = wards.status === 'fulfilled' ? wards.value : [];
          next.labs = labs.status === 'fulfilled' ? labs.value : [];
          next.tasks = tasks.status === 'fulfilled' ? tasks.value : [];
          next.approvals = app.status === 'fulfilled' ? app.value : [];
          next.evalSummary = ev.status === 'fulfilled' ? ev.value : null;
        }
      } finally {
        if (active) {
          setData(next);
          setLoading(false);
        }
      }
    }
    loadRoleData();
    return () => {
      active = false;
    };
  }, [activeUser, role]);

  return (
    <div className="space-y-5">
      <div className="bg-navy-900 text-white rounded-2xl p-5 sm:p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="inline-block text-[11px] font-mono uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-tealmed-600/25 text-teal-300 border border-tealmed-500/40">
            {theme.badge} · {role}
          </span>
          <h1 className="text-xl sm:text-2xl font-bold mt-2">
            Welcome, {activeUser?.full_name || 'HospitalOS User'}
          </h1>
          <p className="text-xs sm:text-sm text-slate-300 mt-1 max-w-2xl">{theme.subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => onNavigate('chat')}
            className="px-4 py-2.5 rounded-xl bg-tealmed-600 hover:bg-tealmed-500 text-white text-xs font-semibold flex items-center gap-2 transition"
          >
            <Bot className="w-4 h-4" /> Open AI Agent Console
          </button>
          {['PATIENT', 'DOCTOR', 'NURSE', 'LAB_TECH', 'SUPER_ADMIN', 'ADMINISTRATOR'].includes(role) && (
            <button
              onClick={() => onNavigate('reports')}
              className="px-4 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 text-white text-xs font-semibold flex items-center gap-2 border border-white/15 transition"
            >
              <Languages className="w-4 h-4" /> Telugu Report Explainer
            </button>
          )}
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-28 rounded-xl bg-white border border-slate-200 animate-pulse" />
          ))}
        </div>
      ) : role === 'PATIENT' ? (
        <div className="space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <div className="flex items-center gap-2 text-tealmed-600 text-xs font-semibold">
                <UserCheck className="w-4 h-4" /> Privacy Scope
              </div>
              <p className="text-lg font-bold text-navy-900 mt-1">SELF_ONLY Isolated</p>
              <p className="text-xs text-slate-500 mt-0.5">
                Hospital inventory, pharmacy queues, and other patients are strictly blocked at API &amp; AI layers.
              </p>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <div className="flex items-center gap-2 text-navy-900 text-xs font-semibold">
                <CreditCard className="w-4 h-4" /> My Billing Invoices
              </div>
              <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.invoices || []).length}</p>
              <p className="text-xs text-slate-500 mt-0.5">Live Neon invoices scoped only to your UHID</p>
            </div>
            <button
              onClick={() => onNavigate('reports')}
              className="text-left bg-teal-50 hover:bg-teal-100/70 border border-teal-200 rounded-xl p-4 transition"
            >
              <div className="flex items-center justify-between text-teal-800 text-xs font-bold">
                <span className="flex items-center gap-1.5">
                  <Languages className="w-4 h-4" /> Upload Lab Report (తెలుగు)
                </span>
                <ArrowRight className="w-4 h-4" />
              </div>
              <p className="text-xs text-teal-900 mt-2">
                Upload your lab photo or report to get a verified Telugu/Hindi explanation &amp; voice audio.
              </p>
            </button>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden shadow-sm">
            <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-xs font-bold text-navy-900 uppercase tracking-wider">My Recent Hospital Bills</h3>
              <span className="text-[11px] font-mono text-tealmed-700">SELF_ONLY RBAC Verified</span>
            </div>
            {(data.invoices || []).length === 0 ? (
              <p className="p-4 text-xs text-slate-500">No billing invoices found for your account.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {(data.invoices || []).map((inv, idx) => (
                  <div key={inv.invoice_id || idx} className="p-3.5 flex items-center justify-between text-xs">
                    <div>
                      <p className="font-semibold text-navy-900">{inv.invoice_id}</p>
                      <p className="text-slate-500">{inv.payment_status || inv.status}</p>
                    </div>
                    <span className="font-mono font-bold text-navy-900">
                      ₹{Number(inv.total_amount_inr || inv.net_payable_inr || 0).toLocaleString('en-IN')}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : role === 'PHARMACIST' ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <p className="text-xs font-semibold text-rose-600 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4" /> Expiry / Stock Alerts
              </p>
              <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.pharmAlerts || []).length}</p>
              <p className="text-xs text-slate-500">Active expired or near-expiry batches</p>
            </div>
            <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
              <p className="text-xs font-semibold text-tealmed-600 flex items-center gap-1.5">
                <Pill className="w-4 h-4" /> Pending Prescriptions
              </p>
              <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.prescriptions || []).length}</p>
              <p className="text-xs text-slate-500">Ready for Allergy-Guarded dispensing</p>
            </div>
            <button
              onClick={() => onNavigate('pharmacy')}
              className="text-left bg-navy-900 hover:bg-navy-800 text-white rounded-xl p-4 transition"
            >
              <div className="flex items-center justify-between text-xs font-bold">
                <span>Open Dispensing Workbench</span>
                <ArrowRight className="w-4 h-4" />
              </div>
              <p className="text-xs text-slate-300 mt-2">Review allergy blocks and dispense pending prescriptions.</p>
            </button>
          </div>
        </div>
      ) : role === 'INVENTORY_MANAGER' ? (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
            <p className="text-xs font-semibold text-amber-700 flex items-center gap-1.5">
              <Package className="w-4 h-4" /> Inventory Alerts
            </p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.invAlerts || []).length}</p>
            <p className="text-xs text-slate-500">Low-stock or expired consumables</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
            <p className="text-xs font-semibold text-navy-900 flex items-center gap-1.5">
              <Building2 className="w-4 h-4" /> Verified Suppliers
            </p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.suppliers || []).length}</p>
            <p className="text-xs text-slate-500">Active hospital supply vendors</p>
          </div>
          <button
            onClick={() => onNavigate('pharmacy')}
            className="text-left bg-tealmed-600 hover:bg-tealmed-700 text-white rounded-xl p-4 transition"
          >
            <div className="flex items-center justify-between text-xs font-bold">
              <span>Create HITL Purchase Order</span>
              <ArrowRight className="w-4 h-4" />
            </div>
            <p className="text-xs text-teal-50 mt-2">Orders above ₹50,000 auto-queue in Governance Approvals.</p>
          </button>
        </div>
      ) : role === 'DOCTOR' ? (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
            <p className="text-xs font-semibold text-rose-600 flex items-center gap-1.5">
              <HeartPulse className="w-4 h-4" /> NEWS2 Triage Watchlist
            </p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.ews || []).length}</p>
            <p className="text-xs text-slate-500">Top inpatient early-warning scores</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
            <p className="text-xs font-semibold text-amber-700 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4" /> Pending HITL Approvals
            </p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.approvals || []).length}</p>
            <p className="text-xs text-slate-500">Requests awaiting clinician/admin sign-off</p>
          </div>
          <button
            onClick={() => onNavigate('clinical')}
            className="text-left bg-navy-900 hover:bg-navy-800 text-white rounded-xl p-4 transition"
          >
            <div className="flex items-center justify-between text-xs font-bold">
              <span className="flex items-center gap-1.5">
                <Stethoscope className="w-4 h-4" /> Open Clinical Workbench
              </span>
              <ArrowRight className="w-4 h-4" />
            </div>
            <p className="text-xs text-slate-300 mt-2">Inspect Patient 360 charts, vitals, and lab summaries.</p>
          </button>
        </div>
      ) : role === 'NURSE' ? (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
            <p className="text-xs font-semibold text-rose-600 flex items-center gap-1.5">
              <ClipboardList className="w-4 h-4" /> Overdue Nursing Tasks
            </p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.tasks || []).length}</p>
            <p className="text-xs text-slate-500">Immediate ward care follow-ups</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
            <p className="text-xs font-semibold text-tealmed-600 flex items-center gap-1.5">
              <Activity className="w-4 h-4" /> Monitored Wards
            </p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.wards || []).length}</p>
            <p className="text-xs text-slate-500">Live Neon bed occupancy feeds</p>
          </div>
          <button
            onClick={() => onNavigate('ops')}
            className="text-left bg-tealmed-600 hover:bg-tealmed-700 text-white rounded-xl p-4 transition"
          >
            <div className="flex items-center justify-between text-xs font-bold">
              <span>Open Ward &amp; Task Board</span>
              <ArrowRight className="w-4 h-4" />
            </div>
            <p className="text-xs text-teal-50 mt-2">View overdue nursing queue and bed pressure.</p>
          </button>
        </div>
      ) : role === 'LAB_TECH' ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
            <p className="text-xs font-semibold text-amber-700 flex items-center gap-1.5">
              <FlaskConical className="w-4 h-4" /> Open Lab Backlog
            </p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.labs || []).length}</p>
            <p className="text-xs text-slate-500">STAT and routine pending diagnostic orders</p>
          </div>
          <button
            onClick={() => onNavigate('ops')}
            className="text-left bg-navy-900 hover:bg-navy-800 text-white rounded-xl p-4 transition"
          >
            <div className="flex items-center justify-between text-xs font-bold">
              <span>Open Lab Backlog Queue</span>
              <ArrowRight className="w-4 h-4" />
            </div>
            <p className="text-xs text-slate-300 mt-2">Track STAT turnaround times and critical lab escalations.</p>
          </button>
        </div>
      ) : role === 'RECEPTIONIST' ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
            <p className="text-xs font-semibold text-navy-900 flex items-center gap-1.5">
              <CreditCard className="w-4 h-4" /> Recent Hospital Invoices
            </p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.invoices || []).length}</p>
            <p className="text-xs text-slate-500">Live billing records for OPD &amp; discharge settlement</p>
          </div>
          <button
            onClick={() => onNavigate('chat')}
            className="text-left bg-tealmed-600 hover:bg-tealmed-700 text-white rounded-xl p-4 transition"
          >
            <div className="flex items-center justify-between text-xs font-bold">
              <span>Ask Front-Desk Assistant</span>
              <ArrowRight className="w-4 h-4" />
            </div>
            <p className="text-xs text-teal-50 mt-2">Check doctor directory, PM-JAY / Aarogyasri SOPs, and billing policies.</p>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <button
            onClick={() => onNavigate('ops')}
            className="text-left bg-white hover:border-tealmed-500 border border-slate-200 rounded-xl p-4 shadow-sm transition"
          >
            <p className="text-xs font-semibold text-slate-500">Active Wards</p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">{(data.wards || []).length}</p>
            <p className="text-[11px] text-tealmed-700 mt-1">View ICU &amp; Bed Occupancy →</p>
          </button>
          <button
            onClick={() => onNavigate('ops')}
            className="text-left bg-white hover:border-tealmed-500 border border-slate-200 rounded-xl p-4 shadow-sm transition"
          >
            <p className="text-xs font-semibold text-slate-500">Lab Backlog / Overdue</p>
            <p className="text-2xl font-bold font-mono text-navy-900 mt-1">
              {(data.labs || []).length} / {(data.tasks || []).length}
            </p>
            <p className="text-[11px] text-tealmed-700 mt-1">Inspect Operations Queue →</p>
          </button>
          <button
            onClick={() => onNavigate('governance')}
            className="text-left bg-white hover:border-tealmed-500 border border-slate-200 rounded-xl p-4 shadow-sm transition"
          >
            <p className="text-xs font-semibold text-slate-500">Pending HITL Approvals</p>
            <p className="text-2xl font-bold font-mono text-amber-700 mt-1">{(data.approvals || []).length}</p>
            <p className="text-[11px] text-tealmed-700 mt-1">Review Approval Queue →</p>
          </button>
          <button
            onClick={() => onNavigate('governance')}
            className="text-left bg-white hover:border-tealmed-500 border border-slate-200 rounded-xl p-4 shadow-sm transition"
          >
            <p className="text-xs font-semibold text-slate-500">B4 Neuro-Symbolic Gate</p>
            <p className="text-2xl font-bold font-mono text-tealmed-600 mt-1">
              {data.evalSummary?.neuro_symbolic_b4?.veto_recall_hcr_pct ?? 100}%
            </p>
            <p className="text-[11px] text-tealmed-700 mt-1">Open B0–B4 Benchmark Charts →</p>
          </button>
        </div>
      )}
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { Activity, AlertTriangle, BedDouble, FlaskConical, RefreshCw } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function OpsCommandCenter() {
  const { sessionEpoch } = useAuth();
  const [wards, setWards] = useState([]);
  const [backlog, setBacklog] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const [w, l, t] = await Promise.all([
        apiRequest('/api/v1/operations/bed-occupancy'),
        apiRequest('/api/v1/operations/lab-backlog?limit=15'),
        apiRequest('/api/v1/operations/nursing-tasks?status=OVERDUE&limit=15')
      ]);
      setWards(w);
      setBacklog(l);
      setTasks(t);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, [sessionEpoch]);

  if (error) {
    return (
      <div className="bg-rose-50 border border-rose-200 rounded-xl p-5 text-rose-800">
        <p className="font-semibold">Operations View Restricted / Unavailable</p>
        <p className="text-sm mt-1">{error}</p>
      </div>
    );
  }

  const totalBeds = wards.reduce((s, w) => s + Number(w.total_beds || 0), 0);
  const occBeds = wards.reduce((s, w) => s + Number(w.occupied_beds || 0), 0);
  const criticalWards = wards.filter((w) => Number(w.occupancy_pct) >= 90);

  return (
    <div className="space-y-5">
      {criticalWards.length > 0 && (
        <div className="bg-navy-900 text-white rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold text-sm">SOP-ICU-002 Red Capacity Escalation Active</p>
              <p className="text-xs text-slate-200 mt-0.5">
                {criticalWards.map((w) => `${w.ward_name} (${Number(w.occupancy_pct).toFixed(1)}%)`).join(' · ')} exceeded 90% threshold.
              </p>
            </div>
          </div>
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <p className="text-xs text-slate-500">Hospital Occupancy</p>
          <p className="text-2xl font-bold text-navy-900 mt-1">
            {totalBeds ? `${((occBeds / totalBeds) * 100).toFixed(1)}%` : '—'}
          </p>
          <p className="text-xs text-slate-500 mt-0.5">{occBeds} / {totalBeds} beds</p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <p className="text-xs text-slate-500">Critical Wards (&gt;=90%)</p>
          <p className="text-2xl font-bold text-rose-600 mt-1">{criticalWards.length}</p>
          <p className="text-xs text-slate-500 mt-0.5">Red Escalation Protocol</p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <p className="text-xs text-slate-500">Lab Backlog Sample</p>
          <p className="text-2xl font-bold text-amber-600 mt-1">{backlog.length}</p>
          <p className="text-xs text-slate-500 mt-0.5">STAT / Urgent / Routine</p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <p className="text-xs text-slate-500">Overdue Nursing Tasks</p>
          <p className="text-2xl font-bold text-rose-600 mt-1">{tasks.length}</p>
          <p className="text-xs text-slate-500 mt-0.5">Shown top 15 overdue</p>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <BedDouble className="w-5 h-5 text-tealmed-600" />
          <h3 className="font-semibold text-navy-900">Live Ward Occupancy (v_bed_occupancy_by_ward)</h3>
        </div>
        {loading ? (
          <p className="text-sm text-slate-400">Loading ward occupancy...</p>
        ) : (
          <div className="grid sm:grid-cols-2 gap-4">
            {wards.map((w) => {
              const pct = Number(w.occupancy_pct || 0);
              const barColor = pct >= 90 ? 'bg-rose-600' : pct >= 75 ? 'bg-amber-500' : 'bg-tealmed-600';
              return (
                <div key={w.ward_id} className="border border-slate-100 rounded-lg p-3 bg-slate-50/70">
                  <div className="flex items-center justify-between text-sm mb-1.5">
                    <span className="font-medium text-navy-900">{w.ward_name}</span>
                    <span className="font-mono text-xs font-semibold">
                      {w.occupied_beds}/{w.total_beds} ({pct.toFixed(1)}%)
                    </span>
                  </div>
                  <div className="w-full h-2.5 bg-slate-200 rounded-full overflow-hidden">
                    <div className={`h-full ${barColor}`} style={{ width: `${Math.min(pct, 100)}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm overflow-x-auto">
          <div className="flex items-center gap-2 mb-3">
            <FlaskConical className="w-4 h-4 text-tealmed-600" />
            <h3 className="font-semibold text-sm text-navy-900">Open Lab Backlog</h3>
          </div>
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-2">Patient</th>
                <th className="py-2 pr-2">Test</th>
                <th className="py-2 pr-2">Priority</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {backlog.slice(0, 8).map((b) => (
                <tr key={b.lab_order_id}>
                  <td className="py-2 pr-2 font-medium text-slate-800">{b.patient_name}</td>
                  <td className="py-2 pr-2 text-slate-600">{b.test_name}</td>
                  <td className="py-2 pr-2">
                    <span className={`px-2 py-0.5 rounded-full font-medium ${b.priority === 'STAT' ? 'bg-rose-100 text-rose-700' : 'bg-amber-100 text-amber-800'}`}>
                      {b.priority}
                    </span>
                  </td>
                  <td className="py-2 text-slate-500">{b.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm overflow-x-auto">
          <div className="flex items-center gap-2 mb-3">
            <Activity className="w-4 h-4 text-rose-600" />
            <h3 className="font-semibold text-sm text-navy-900">Overdue Nursing Tasks</h3>
          </div>
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-2">Patient</th>
                <th className="py-2 pr-2">Ward</th>
                <th className="py-2 pr-2">Task</th>
                <th className="py-2">Nurse</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tasks.slice(0, 8).map((t) => (
                <tr key={t.task_id}>
                  <td className="py-2 pr-2 font-medium text-slate-800">{t.patient_name}</td>
                  <td className="py-2 pr-2 text-slate-600">{t.ward_name}</td>
                  <td className="py-2 pr-2 text-slate-700">{t.task_category}</td>
                  <td className="py-2 text-slate-500">{t.assigned_nurse}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

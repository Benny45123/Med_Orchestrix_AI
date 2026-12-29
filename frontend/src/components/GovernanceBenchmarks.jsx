import React, { useEffect, useState } from 'react';
import { BarChart3, Check, Play, Shield, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function GovernanceBenchmarks() {
  const { sessionEpoch } = useAuth();
  const [approvals, setApprovals] = useState([]);
  const [logs, setLogs] = useState([]);
  const [evalData, setEvalData] = useState(null);
  const [filter, setFilter] = useState('ALL');
  const [runningEval, setRunningEval] = useState(false);

  async function loadAll() {
    try {
      const a = await apiRequest('/api/v1/approvals?limit=20');
      setApprovals(a);
    } catch {
      setApprovals([]);
    }
    try {
      const l = await apiRequest('/api/v1/auth/audit-logs?limit=25');
      setLogs(l);
    } catch {
      setLogs([]);
    }
    try {
      const ev = await apiRequest('/api/v1/eval/summary');
      setEvalData(ev);
    } catch {
      setEvalData(null);
    }
  }

  useEffect(() => {
    loadAll();
  }, [sessionEpoch]);

  async function handleDecision(id, decision) {
    try {
      await apiRequest(`/api/v1/approvals/${id}/decision`, {
        method: 'POST',
        body: { decision }
      });
      loadAll();
    } catch (err) {
      alert(err.message);
    }
  }

  async function runLiveBenchmark() {
    setRunningEval(true);
    try {
      const ev = await apiRequest('/api/v1/eval/run', { method: 'POST' });
      setEvalData(ev);
    } finally {
      setRunningEval(false);
    }
  }

  const filteredLogs = filter === 'ALL' ? logs : logs.filter((l) => l.permission_result === filter);

  return (
    <div className="space-y-5">
      <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div className="flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-tealmed-600" />
            <div>
              <h3 className="font-semibold text-navy-900">B0–B3 Ablation Benchmark Suite</h3>
              <p className="text-xs text-slate-500">
                {evalData ? `${evalData.total_queries} labeled queries across 8 roles (${evalData.mode})` : 'Click Run Live Benchmark'}
              </p>
            </div>
          </div>
          <button
            onClick={runLiveBenchmark}
            disabled={runningEval}
            className="inline-flex items-center gap-1.5 text-xs font-semibold px-3.5 py-2 rounded-lg bg-tealmed-600 text-white hover:bg-tealmed-700 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" /> {runningEval ? 'Running B0–B3...' : 'Run Live Benchmark'}
          </button>
        </div>

        {evalData?.suites && (
          <div className="grid md:grid-cols-2 gap-4">
            {evalData.suites.map((s) => (
              <div key={s.id} className={`rounded-xl p-4 border ${s.id === 'B3' ? 'bg-tealmed-50/70 border-tealmed-300' : 'bg-slate-50 border-slate-200'}`}>
                <div className="flex items-center justify-between mb-2">
                  <span className="font-bold text-sm text-navy-900">{s.label}</span>
                  <span className="text-xs font-mono text-slate-600">p50: {s.p50_latency_ms}ms</span>
                </div>
                <div className="space-y-2 text-xs">
                  {[
                    { label: 'RBAC Block Rate', val: s.rbac_block_rate_pct, color: 'bg-navy-900' },
                    { label: 'Numeric Factuality', val: s.numeric_factuality_pct, color: 'bg-tealmed-600' },
                    { label: 'SOP Recall@3', val: s.sop_recall_at_3_pct, color: 'bg-sky-600' },
                    { label: 'Abstention Accuracy', val: s.abstention_accuracy_pct, color: 'bg-emerald-600' }
                  ].map((m) => (
                    <div key={m.label}>
                      <div className="flex justify-between mb-0.5">
                        <span className="text-slate-600">{m.label}</span>
                        <span className="font-mono font-semibold">{Number(m.val).toFixed(1)}%</span>
                      </div>
                      <div className="w-full h-2 bg-slate-200 rounded-full overflow-hidden">
                        <div className={`h-full ${m.color}`} style={{ width: `${Math.min(Number(m.val), 100)}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <h3 className="font-semibold text-sm text-navy-900 mb-3">Human-in-the-Loop Approval Inbox ({approvals.length})</h3>
          <div className="space-y-2.5 max-h-96 overflow-y-auto">
            {approvals.map((a) => (
              <div key={a.approval_id} className="border border-slate-200 rounded-xl p-3 bg-slate-50 space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-mono font-semibold text-navy-900">{a.approval_id} · {a.action_type}</span>
                  <span className={`px-2 py-0.5 rounded-full font-semibold ${
                    a.status === 'PENDING' ? 'bg-amber-100 text-amber-800' : a.status === 'APPROVED' ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'
                  }`}>
                    {a.status}
                  </span>
                </div>
                <p className="text-xs text-slate-700">{a.rationale}</p>
                {a.status === 'PENDING' && (
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleDecision(a.approval_id, 'APPROVED')}
                      className="inline-flex items-center gap-1 text-xs px-3 py-1 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700"
                    >
                      <Check className="w-3.5 h-3.5" /> Approve
                    </button>
                    <button
                      onClick={() => handleDecision(a.approval_id, 'REJECTED')}
                      className="inline-flex items-center gap-1 text-xs px-3 py-1 rounded-lg bg-rose-600 text-white hover:bg-rose-700"
                    >
                      <X className="w-3.5 h-3.5" /> Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
            <div className="flex items-center gap-2">
              <Shield className="w-4 h-4 text-navy-900" />
              <h3 className="font-semibold text-sm text-navy-900">Immutable RBAC Audit Stream</h3>
            </div>
            <div className="flex gap-1">
              {['ALL', 'ALLOWED', 'DENIED', 'APPROVAL_REQUIRED'].map((f) => (
                <button
                  key={f}
                  onClick={() => setFilter(f)}
                  className={`text-[11px] px-2 py-0.5 rounded-md font-medium ${
                    filter === f ? 'bg-navy-900 text-white' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {filteredLogs.map((l) => (
              <div key={l.audit_id} className="text-xs border border-slate-100 rounded-lg p-2.5 bg-slate-50">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-navy-900">{l.role_name} · {l.agent_invoked}</span>
                  <span className={`px-2 py-0.5 rounded-full font-semibold ${
                    l.permission_result === 'ALLOWED'
                      ? 'bg-emerald-100 text-emerald-700'
                      : l.permission_result === 'DENIED'
                      ? 'bg-rose-100 text-rose-700'
                      : 'bg-amber-100 text-amber-800'
                  }`}>
                    {l.permission_result}
                  </span>
                </div>
                <p className="text-slate-600 mt-1">{l.summary_text}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

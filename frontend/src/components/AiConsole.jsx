import React, { useEffect, useState } from 'react';
import {
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Cpu,
  FileText,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Wrench,
  X
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { QUICK_PROMPTS } from '../data/quickPrompts';

function PipelineTraceCard({ trace }) {
  const [open, setOpen] = useState(false);
  if (!trace || trace.length === 0) return null;

  return (
    <div className="mt-2.5 border border-slate-200 rounded-lg bg-slate-50/70 overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full px-3 py-2 flex items-center justify-between gap-2 text-left hover:bg-slate-100/70 transition"
      >
        <div className="flex items-center gap-2 flex-wrap">
          <Cpu className="w-3.5 h-3.5 text-tealmed-600 shrink-0" />
          <span className="text-[11px] font-semibold text-navy-900">Agent Execution Trace</span>
          <div className="flex items-center gap-1">
            {trace.map((step) => (
              <span
                key={step.id}
                title={`${step.label}: ${step.summary}`}
                className={`w-2 h-2 rounded-full ${
                  step.status === 'passed'
                    ? 'bg-tealmed-600'
                    : step.status === 'repaired'
                    ? 'bg-amber-500'
                    : step.status === 'skipped'
                    ? 'bg-slate-400'
                    : 'bg-rose-500'
                }`}
              />
            ))}
          </div>
        </div>
        {open ? <ChevronUp className="w-3.5 h-3.5 text-slate-500" /> : <ChevronDown className="w-3.5 h-3.5 text-slate-500" />}
      </button>

      {open && (
        <div className="px-3 pb-3 pt-1 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 border-t border-slate-200/80">
          {trace.map((step, idx) => (
            <div key={step.id} className="p-2 rounded-lg bg-white border border-slate-200 text-[11px]">
              <div className="flex items-center justify-between gap-1 mb-1">
                <span className="font-bold text-navy-900">
                  {idx + 1}. {step.label}
                </span>
                <span className="font-mono text-[10px] text-slate-500">{step.latency_ms}ms</span>
              </div>
              <p className="text-slate-600 leading-snug">{step.summary}</p>
              <span
                className={`inline-block mt-1.5 px-1.5 py-0.5 rounded font-mono text-[10px] uppercase ${
                  step.status === 'passed'
                    ? 'bg-teal-50 text-teal-700'
                    : step.status === 'repaired'
                    ? 'bg-amber-50 text-amber-800'
                    : step.status === 'skipped'
                    ? 'bg-slate-100 text-slate-600'
                    : 'bg-rose-50 text-rose-700'
                }`}
              >
                {step.status}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function AiConsole({ onOpenGovernance }) {
  const { activeUser } = useAuth();
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState('groq_verified');
  const [groqStatus, setGroqStatus] = useState({ groq_configured: false, models: {} });
  const [selectedCitation, setSelectedCitation] = useState(null);

  useEffect(() => {
    let active = true;
    async function checkGroq() {
      try {
        const st = await apiRequest('/api/v1/chat/status');
        if (active) setGroqStatus(st);
      } catch {
        if (active) setGroqStatus({ groq_configured: false, models: {} });
      }
    }
    checkGroq();
    return () => {
      active = false;
    };
  }, []);

  const prompts = QUICK_PROMPTS[activeUser?.role_name] || QUICK_PROMPTS.SUPER_ADMIN;

  async function sendMessage(textToSend) {
    const clean = (textToSend ?? input).trim();
    if (!clean || loading) return;
    setInput('');
    setMessages((prev) => [...prev, { id: Date.now(), sender: 'user', text: clean }]);
    setLoading(true);
    try {
      const data = await apiRequest('/api/v1/chat', {
        method: 'POST',
        body: { message: clean, top_k: 3, rag_mode: 'hybrid_rrf', mode }
      });
      setMessages((prev) => [...prev, { id: Date.now() + 1, sender: 'assistant', data }]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { id: Date.now() + 1, sender: 'error', text: err.message || 'Request failed' }
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
        <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
          <div className="flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-tealmed-600" />
            <h2 className="font-semibold text-navy-900">Role-Aware Neuro-Symbolic Agent Console</h2>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-lg">
              <button
                type="button"
                onClick={() => setMode('groq_verified')}
                className={`px-2.5 py-1 text-xs font-semibold rounded-md transition ${
                  mode === 'groq_verified' ? 'bg-tealmed-600 text-white' : 'text-slate-600 hover:text-navy-900'
                }`}
              >
                Groq AI + Verified
              </button>
              <button
                type="button"
                onClick={() => setMode('deterministic_offline')}
                className={`px-2.5 py-1 text-xs font-semibold rounded-md transition ${
                  mode === 'deterministic_offline' ? 'bg-navy-900 text-white' : 'text-slate-600 hover:text-navy-900'
                }`}
              >
                Offline Deterministic
              </button>
            </div>
            <span
              className={`text-[11px] font-mono px-2.5 py-1 rounded-full border ${
                groqStatus.groq_configured
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
              }`}
            >
              {groqStatus.groq_configured
                ? `Groq Live · ${groqStatus.models?.primary || 'gpt-oss-120b'}`
                : 'Groq Key Not Set (Auto-Fallback Active)'}
            </span>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {prompts.map((p, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => sendMessage(p)}
              className="text-xs text-left bg-slate-50 hover:bg-teal-50 border border-slate-200 hover:border-tealmed-500 text-slate-700 hover:text-navy-900 px-3 py-1.5 rounded-lg transition"
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl shadow-sm flex flex-col min-h-[420px] max-h-[62vh]">
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center py-12 px-4">
              <Bot className="w-10 h-10 text-tealmed-600 mb-3" />
              <p className="text-sm font-semibold text-navy-900">
                Ask across Clinical, NEWS2, Operations, Pharmacy, Inventory, or Hospital SOPs
              </p>
              <p className="text-xs text-slate-500 mt-1 max-w-md">
                Every request passes deterministic Pre-Tool RBAC (&lt;1 ms), Hybrid RRF + CRAG retrieval, optional Groq LLM synthesis, and Closed-Loop Numeric Verify-and-Repair.
              </p>
            </div>
          )}

          {messages.map((m) => {
            if (m.sender === 'user') {
              return (
                <div key={m.id} className="flex justify-end">
                  <div className="max-w-2xl bg-navy-900 text-white rounded-2xl rounded-tr-sm px-4 py-2.5 text-sm">
                    {m.text}
                  </div>
                </div>
              );
            }
            if (m.sender === 'error') {
              return (
                <div key={m.id} className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700">
                  {m.text}
                </div>
              );
            }
            const d = m.data;
            return (
              <div key={m.id} className="flex justify-start">
                <div className="max-w-3xl w-full bg-white border border-slate-200 rounded-2xl rounded-tl-sm p-4 shadow-sm">
                  <div className="flex flex-wrap items-center gap-1.5 mb-2.5">
                    {(d.agents_used || []).map((a) => (
                      <span
                        key={a}
                        className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-navy-100 text-navy-900"
                      >
                        {a}
                      </span>
                    ))}
                    {d.rbac_blocked && (
                      <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-rose-100 text-rose-800 flex items-center gap-1">
                        <ShieldAlert className="w-3 h-3" /> RBAC Blocked
                      </span>
                    )}
                    {d.factuality && (
                      <span
                        className={`text-[11px] font-mono px-2 py-0.5 rounded-full flex items-center gap-1 ${
                          d.factuality.auto_repaired
                            ? 'bg-amber-50 text-amber-800 border border-amber-200'
                            : d.factuality.verified
                            ? 'bg-teal-50 text-teal-800 border border-teal-200'
                            : 'bg-rose-50 text-rose-800 border border-rose-200'
                        }`}
                      >
                        {d.factuality.auto_repaired ? (
                          <Wrench className="w-3 h-3" />
                        ) : (
                          <ShieldCheck className="w-3 h-3" />
                        )}
                        {d.factuality.auto_repaired
                          ? 'V&R Auto-Repaired'
                          : `Numeric: ${Math.round((d.factuality.numeric_grounding_score ?? 1) * 100)}%`}
                      </span>
                    )}
                    {d.confidence_tier && (
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                        CRAG: {d.confidence_tier}
                      </span>
                    )}
                    <span className="text-[11px] font-mono text-slate-400 ml-auto flex items-center gap-1">
                      <Clock className="w-3 h-3" /> {d.latency_ms}ms
                    </span>
                  </div>

                  <div className="text-sm text-slate-800 whitespace-pre-line leading-relaxed">{d.answer}</div>

                  {d.hitl_requests?.length > 0 && (
                    <div className="mt-3 p-3 rounded-lg bg-amber-50 border border-amber-200 flex items-center justify-between gap-2 flex-wrap">
                      <div className="text-xs text-amber-900">
                        <span className="font-bold">Human-in-the-Loop Approval Triggered:</span>{' '}
                        {d.hitl_requests.map((h) => h.approval_id || h.summary).join(', ')}
                      </div>
                      {onOpenGovernance && (
                        <button
                          type="button"
                          onClick={onOpenGovernance}
                          className="text-xs font-semibold px-3 py-1 rounded-md bg-amber-600 text-white hover:bg-amber-700"
                        >
                          Review in Governance
                        </button>
                      )}
                    </div>
                  )}

                  {d.citation_details?.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {d.citation_details.map((c, idx) => (
                        <button
                          key={idx}
                          type="button"
                          onClick={() => setSelectedCitation(c)}
                          className="text-[11px] font-mono px-2.5 py-1 rounded-md bg-teal-50 hover:bg-teal-100 text-teal-800 border border-teal-200 flex items-center gap-1 transition"
                        >
                          <FileText className="w-3 h-3" />
                          {c.citation}
                        </button>
                      ))}
                    </div>
                  )}

                  <PipelineTraceCard trace={d.pipeline_trace} />
                </div>
              </div>
            );
          })}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="p-3 border-t border-slate-200 bg-slate-50 rounded-b-xl flex gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about ICU congestion, NEWS2 high-risk patients, Schedule H1 SOPs, or test an unauthorized query..."
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-tealmed-500"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="px-4 py-2.5 rounded-lg bg-tealmed-600 hover:bg-tealmed-700 disabled:opacity-50 text-white text-sm font-semibold flex items-center gap-1.5 transition"
          >
            <Send className="w-4 h-4" />
            {loading ? 'Running...' : 'Send'}
          </button>
        </form>
      </div>

      {selectedCitation && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-lg w-full p-5 shadow-xl border border-slate-200">
            <div className="flex items-start justify-between gap-3 mb-3">
              <div>
                <p className="text-xs font-mono text-tealmed-600">{selectedCitation.policy_code}</p>
                <h3 className="text-base font-bold text-navy-900">{selectedCitation.title}</h3>
              </div>
              <button onClick={() => setSelectedCitation(null)} className="p-1 text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>
            <p className="text-xs font-semibold text-slate-500 mb-2">Section: {selectedCitation.section}</p>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-800 whitespace-pre-line leading-relaxed">
              {selectedCitation.snippet}
            </div>
            <div className="mt-3 flex items-center justify-between text-[11px] font-mono text-slate-500">
              <span>RRF Score: {selectedCitation.score}</span>
              <span className="flex items-center gap-1 text-tealmed-600">
                <CheckCircle2 className="w-3.5 h-3.5" /> Grounded Hospital SOP
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

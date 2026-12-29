import React, { useState } from 'react';
import { Bot, CheckCircle2, Clock, FileText, Send, ShieldAlert, ShieldCheck, Sparkles, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { QUICK_PROMPTS } from '../data/quickPrompts';

export default function AiConsole({ onOpenGovernance }) {
  const { activeUser } = useAuth();
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [selectedCitation, setSelectedCitation] = useState(null);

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
        body: { message: clean, top_k: 3, rag_mode: 'hybrid_rrf' }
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
            <h2 className="font-semibold text-navy-900">Role-Aware Multi-Agent Console</h2>
          </div>
          <span className="text-xs font-mono px-2.5 py-1 rounded-full bg-navy-100 text-navy-900">
            Active Role: {activeUser?.role_name || 'LOADING'}
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {prompts.map((p) => (
            <button
              key={p}
              onClick={() => sendMessage(p)}
              className="text-left text-xs px-3 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-tealmed-50 hover:border-tealmed-500 text-slate-700 transition"
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl shadow-sm flex flex-col min-h-[420px]">
        <div className="flex-1 p-4 space-y-4 overflow-y-auto max-h-[540px]">
          {messages.length === 0 && (
            <div className="text-center py-12 text-slate-400">
              <Bot className="w-10 h-10 mx-auto mb-2 text-tealmed-600 opacity-70" />
              <p className="text-sm font-medium text-slate-600">
                Ask any clinical, operations, pharmacy, inventory, or SOP policy question.
              </p>
              <p className="text-xs mt-1">
                Every query passes through pre-tool RBAC, Hybrid RRF RAG, and deterministic numeric verification.
              </p>
            </div>
          )}

          {messages.map((m) => {
            if (m.sender === 'user') {
              return (
                <div key={m.id} className="flex justify-end">
                  <div className="bg-navy-900 text-white text-sm px-4 py-2.5 rounded-2xl rounded-br-sm max-w-2xl">
                    {m.text}
                  </div>
                </div>
              );
            }
            if (m.sender === 'error') {
              return (
                <div key={m.id} className="bg-rose-50 border border-rose-200 text-rose-700 text-sm px-4 py-3 rounded-xl">
                  {m.text}
                </div>
              );
            }
            const d = m.data;
            return (
              <div key={m.id} className="bg-slate-50 border border-slate-200 rounded-2xl p-4 space-y-3 max-w-3xl">
                <div className="flex flex-wrap items-center gap-2">
                  {(d.agents_used || []).map((ag) => (
                    <span
                      key={ag}
                      className={`text-xs font-medium px-2.5 py-0.5 rounded-full border ${
                        ag === 'RBAC Guard'
                          ? 'bg-rose-50 text-rose-700 border-rose-200'
                          : 'bg-sky-50 text-sky-700 border-sky-200'
                      }`}
                    >
                      {ag}
                    </span>
                  ))}
                  {d.rbac_blocked ? (
                    <span className="inline-flex items-center gap-1 text-xs font-medium px-2.5 py-0.5 rounded-full bg-rose-100 text-rose-800">
                      <ShieldAlert className="w-3.5 h-3.5" /> RBAC DENIED
                    </span>
                  ) : (
                    <span
                      className={`inline-flex items-center gap-1 text-xs font-medium px-2.5 py-0.5 rounded-full ${
                        d.factuality?.verified
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : 'bg-amber-50 text-amber-800 border border-amber-200'
                      }`}
                    >
                      {d.factuality?.verified ? (
                        <ShieldCheck className="w-3.5 h-3.5" />
                      ) : (
                        <ShieldAlert className="w-3.5 h-3.5" />
                      )}
                      Numeric Factuality: {Math.round((d.factuality?.factuality_score ?? 1) * 100)}%
                    </span>
                  )}
                  <span className="ml-auto inline-flex items-center gap-1 text-xs font-mono text-slate-500">
                    <Clock className="w-3.5 h-3.5" /> {d.latency_ms} ms
                  </span>
                </div>

                <div className="text-sm text-slate-800 whitespace-pre-line leading-relaxed">{d.answer}</div>

                {d.citation_details?.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {d.citation_details.map((c) => (
                      <button
                        key={c.citation}
                        onClick={() => setSelectedCitation(c)}
                        className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-lg bg-white border border-sky-200 text-sky-800 hover:bg-sky-50"
                      >
                        <FileText className="w-3.5 h-3.5" />
                        {c.citation}
                      </button>
                    ))}
                  </div>
                )}

                {d.hitl_requests?.length > 0 && (
                  <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="text-xs text-amber-900">
                      <p className="font-semibold">Human-in-the-Loop Governance Triggered</p>
                      <p className="mt-0.5">{d.hitl_requests[0].summary}</p>
                    </div>
                    <button
                      onClick={onOpenGovernance}
                      className="shrink-0 text-xs font-medium px-3 py-1.5 rounded-lg bg-amber-600 text-white hover:bg-amber-700"
                    >
                      Open Approval Inbox
                    </button>
                  </div>
                )}
              </div>
            );
          })}
          {loading && <div className="text-xs text-slate-500 animate-pulse">Orchestrating specialist agents...</div>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="border-t border-slate-200 p-3 flex gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask HospitalOS (e.g., Why is ICU congested and what does SOP-ICU-002 require?)"
            className="flex-1 text-sm px-3.5 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-tealmed-500"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-tealmed-600 text-white text-sm font-medium hover:bg-tealmed-700 disabled:opacity-50"
          >
            <Send className="w-4 h-4" /> Send
          </button>
        </form>
      </div>

      {selectedCitation && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 max-w-lg w-full p-5 shadow-xl space-y-3">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-xs font-mono text-tealmed-700">{selectedCitation.policy_code}</p>
                <h3 className="font-semibold text-navy-900">{selectedCitation.title}</h3>
                <p className="text-xs text-slate-500">Section: {selectedCitation.section}</p>
              </div>
              <button onClick={() => setSelectedCitation(null)} className="text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="text-sm text-slate-700 bg-slate-50 border border-slate-200 rounded-xl p-3.5 leading-relaxed">
              {selectedCitation.snippet}
            </div>
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>RRF Score: {selectedCitation.score}</span>
              <span>BM25: {selectedCitation.bm25_score} | Char-Cos: {selectedCitation.char_cosine}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

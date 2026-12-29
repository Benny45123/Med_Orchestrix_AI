import React, { useEffect, useState } from 'react';
import { HeartPulse, Search, Volume2, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function ClinicalWorkbench() {
  const { sessionEpoch } = useAuth();
  const [query, setQuery] = useState('');
  const [patients, setPatients] = useState([]);
  const [ewsList, setEwsList] = useState([]);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [lang, setLang] = useState('en');
  const [labSummary, setLabSummary] = useState(null);
  const [audioUrl, setAudioUrl] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function loadInitial() {
      setError(null);
      try {
        const pts = await apiRequest(`/api/v1/clinical/patients?limit=15${query ? `&q=${encodeURIComponent(query)}` : ''}`);
        setPatients(pts);
      } catch (err) {
        setError(err.message);
      }
      try {
        const ews = await apiRequest('/api/v1/clinical/inpatients/ews-ranking?limit=12');
        setEwsList(ews);
      } catch {
        setEwsList([]);
      }
    }
    loadInitial();
  }, [sessionEpoch, query]);

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl);
    };
  }, [audioUrl]);

  async function openPatient360(pid) {
    setLabSummary(null);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioUrl(null);
    try {
      const data = await apiRequest(`/api/v1/clinical/patients/${pid}/360`);
      setSelectedPatient(data);
    } catch (err) {
      setError(err.message);
    }
  }

  async function runLabExplainer(pid, targetLang) {
    setLang(targetLang);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioUrl(null);
    try {
      const summary = await apiRequest(`/api/v1/clinical/patients/${pid}/lab-summary?lang=${targetLang}`);
      setLabSummary(summary);
      const blob = await apiRequest(`/api/v1/clinical/patients/${pid}/lab-summary/audio?lang=${targetLang}`, {
        responseType: 'blob'
      });
      setAudioUrl(URL.createObjectURL(blob));
    } catch (err) {
      setLabSummary({ spoken_script: err.message });
    }
  }

  return (
    <div className="space-y-5">
      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-700 text-sm px-4 py-3 rounded-xl">
          {error}
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-semibold text-navy-900">Patient Directory & 360°</h3>
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-2.5 top-2" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search name or UHID..."
                className="text-xs pl-8 pr-3 py-1.5 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-tealmed-500"
              />
            </div>
          </div>
          <div className="divide-y divide-slate-100 max-h-[360px] overflow-y-auto">
            {patients.map((p) => (
              <div key={p.patient_id} className="py-2.5 flex items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium text-navy-900">{p.full_name}</p>
                  <p className="text-xs text-slate-500">{p.patient_id} · {p.uhid} · {p.blood_group} · {p.city}</p>
                </div>
                <button
                  onClick={() => openPatient360(p.patient_id)}
                  className="text-xs font-medium px-3 py-1.5 rounded-lg bg-tealmed-50 text-tealmed-700 hover:bg-tealmed-100"
                >
                  Open 360°
                </button>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm overflow-x-auto">
          <div className="flex items-center gap-2 mb-3">
            <HeartPulse className="w-5 h-5 text-rose-600" />
            <h3 className="font-semibold text-navy-900">Deterministic NEWS2 EWS Triage</h3>
          </div>
          {ewsList.length === 0 ? (
            <p className="text-xs text-slate-500">Switch to Doctor, Nurse, or Super Admin to view inpatient NEWS2 scores.</p>
          ) : (
            <table className="w-full text-xs text-left">
              <thead className="text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-2 pr-2">Patient</th>
                  <th className="py-2 pr-2">Ward</th>
                  <th className="py-2 pr-2">EWS</th>
                  <th className="py-2">Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {ewsList.map((row) => (
                  <tr key={row.admission_id || row.patient_id} className="hover:bg-slate-50 cursor-pointer" onClick={() => openPatient360(row.patient_id)}>
                    <td className="py-2 pr-2 font-medium text-slate-800">{row.patient_name}</td>
                    <td className="py-2 pr-2 text-slate-600">{row.ward_name}</td>
                    <td className="py-2 pr-2 font-mono font-bold text-navy-900">{row.ews?.total_score ?? row.ews_score}</td>
                    <td className="py-2">
                      <span className={`px-2 py-0.5 rounded-full font-semibold ${
                        (row.ews?.risk_level || row.risk_level) === 'HIGH'
                          ? 'bg-rose-100 text-rose-700'
                          : (row.ews?.risk_level || row.risk_level) === 'MEDIUM'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-emerald-100 text-emerald-700'
                      }`}>
                        {row.ews?.risk_level || row.risk_level}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {selectedPatient && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex justify-end">
          <div className="bg-white w-full max-w-xl h-full overflow-y-auto p-6 shadow-2xl space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-mono text-tealmed-700">{selectedPatient.demographics?.patient_id} · {selectedPatient.demographics?.uhid}</p>
                <h3 className="text-lg font-bold text-navy-900">{selectedPatient.demographics?.full_name}</h3>
                <p className="text-xs text-slate-500">
                  {selectedPatient.demographics?.gender} · Blood {selectedPatient.demographics?.blood_group} · {selectedPatient.demographics?.city}
                </p>
              </div>
              <button onClick={() => setSelectedPatient(null)} className="text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>

            {selectedPatient.allergies?.length > 0 && (
              <div className="bg-rose-50 border border-rose-200 rounded-xl p-3">
                <p className="text-xs font-semibold text-rose-800">Documented Allergies</p>
                <p className="text-xs text-rose-700 mt-0.5">
                  {selectedPatient.allergies.map((a) => `${a.allergen_name} (${a.severity})`).join(', ')}
                </p>
              </div>
            )}

            <div className="bg-tealmed-50 border border-tealmed-200 rounded-xl p-4 space-y-3">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div className="flex items-center gap-2">
                  <Volume2 className="w-4 h-4 text-tealmed-700" />
                  <h4 className="text-sm font-semibold text-navy-900">Multilingual Lab Explainer (edge-tts)</h4>
                </div>
                <div className="flex gap-1.5">
                  {[
                    { code: 'en', label: 'English' },
                    { code: 'te', label: 'తెలుగు' },
                    { code: 'hi', label: 'हिन्दी' }
                  ].map((item) => (
                    <button
                      key={item.code}
                      onClick={() => runLabExplainer(selectedPatient.demographics.patient_id, item.code)}
                      className={`text-xs px-2.5 py-1 rounded-lg font-medium ${
                        lang === item.code && labSummary
                          ? 'bg-tealmed-600 text-white'
                          : 'bg-white border border-tealmed-300 text-tealmed-800 hover:bg-tealmed-100'
                      }`}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>
              {labSummary && (
                <div className="space-y-2">
                  <p className="text-xs text-slate-700 bg-white rounded-lg p-3 border border-tealmed-100 leading-relaxed">
                    {labSummary.spoken_script || labSummary.summary || JSON.stringify(labSummary)}
                  </p>
                  {audioUrl && <audio controls src={audioUrl} className="w-full h-9" />}
                </div>
              )}
            </div>

            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">Recent Lab Results</h4>
              <div className="space-y-1.5">
                {(selectedPatient.recent_lab_results || []).slice(0, 6).map((lr) => (
                  <div key={lr.lab_result_id} className="flex items-center justify-between text-xs bg-slate-50 rounded-lg px-3 py-2 border border-slate-100">
                    <span className="font-medium text-slate-800">{lr.test_name}</span>
                    <span className="font-mono">
                      {lr.result_value} {lr.unit} ({lr.abnormal_flag})
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

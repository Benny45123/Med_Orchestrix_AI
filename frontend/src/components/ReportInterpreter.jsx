import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  Languages,
  Loader2,
  Play,
  ShieldCheck,
  Sparkles,
  Square,
  Upload,
  Volume2
} from 'lucide-react';
import { apiRequest, getApiBaseUrl } from '../api/client';
import { useAuth } from '../context/AuthContext';

const LANGUAGES = [
  { code: 'te', label: 'తెలుగు', sub: 'Telugu · ShrutiNeural' },
  { code: 'hi', label: 'हिन्दी', sub: 'Hindi · SwaraNeural' },
  { code: 'en', label: 'English', sub: 'English · NeerjaNeural' }
];

const STATUS_STYLES = {
  critical: 'bg-rose-50 text-rose-700 border-rose-300',
  high: 'bg-amber-50 text-amber-800 border-amber-200',
  low: 'bg-blue-50 text-blue-700 border-blue-200',
  normal: 'bg-teal-50 text-teal-700 border-teal-200'
};

function RangeBarSvg({ value, refLow, refHigh, status }) {
  const low = typeof refLow === 'number' ? refLow : 0;
  const high = typeof refHigh === 'number' ? refHigh : Math.max(value * 1.5, 10);
  const minDomain = Math.min(low * 0.5, value * 0.85);
  const maxDomain = Math.max(high * 1.35, value * 1.15, minDomain + 1);
  const toX = (v) => Math.max(6, Math.min(174, ((v - minDomain) / (maxDomain - minDomain)) * 168 + 6));

  const xLow = toX(low);
  const xHigh = toX(high);
  const xVal = toX(value);
  const pinColor =
    status === 'critical' ? '#DC2626' : status === 'high' ? '#D97706' : status === 'low' ? '#2563EB' : '#0D9488';

  return (
    <svg viewBox="0 0 180 26" className="w-36 h-6 shrink-0" aria-label={`Range bar ${value}`}>
      <rect x="6" y="10" width="168" height="6" rx="3" fill="#E2E8F0" />
      <rect x={xLow} y="10" width={Math.max(8, xHigh - xLow)} height="6" rx="3" fill="#99F6E4" />
      <circle cx={xVal} cy="13" r="5.5" fill={pinColor} stroke="#FFFFFF" strokeWidth="2" />
    </svg>
  );
}

export default function ReportInterpreter() {
  const { activeUser, sessionEpoch } = useAuth();
  const [samples, setSamples] = useState([]);
  const [language, setLanguage] = useState('te');
  const [mode, setMode] = useState('groq_verified');
  const [rawText, setRawText] = useState('');
  const [activeSampleId, setActiveSampleId] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);
  const [showFaithfulness, setShowFaithfulness] = useState(false);
  const [audioLoading, setAudioLoading] = useState(false);
  const [audioPlaying, setAudioPlaying] = useState(false);
  const audioRef = useRef(null);
  const audioUrlRef = useRef(null);

  useEffect(() => {
    let active = true;
    async function loadSamples() {
      try {
        const list = await apiRequest('/api/v1/reports/samples');
        if (active) setSamples(list);
      } catch {
        if (active) setSamples([]);
      }
    }
    if (activeUser) loadSamples();
    return () => {
      active = false;
    };
  }, [activeUser, sessionEpoch]);

  useEffect(() => {
    return () => {
      if (audioRef.current) audioRef.current.pause();
      if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
    };
  }, []);

  function stopAudio() {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
    }
    setAudioPlaying(false);
  }

  async function runInterpretation(overrideSampleId = null, overrideLang = null) {
    const lang = overrideLang || language;
    const sampleToUse = overrideSampleId !== null ? overrideSampleId : activeSampleId;
    stopAudio();
    setError('');
    setLoading(true);
    try {
      let data;
      if (selectedFile && !sampleToUse) {
        const formData = new FormData();
        formData.append('file', selectedFile);
        formData.append('target_language', lang);
        formData.append('mode', mode);
        const resp = await fetch(`${getApiBaseUrl()}/api/v1/reports/interpret-upload`, {
          method: 'POST',
          headers: activeUser ? { 'X-Username': activeUser.username } : {},
          body: formData
        });
        const payload = await resp.json();
        if (!resp.ok) throw new Error(payload.detail || `HTTP ${resp.status}`);
        data = payload;
      } else {
        data = await apiRequest('/api/v1/reports/interpret', {
          method: 'POST',
          body: {
            sample_id: sampleToUse || null,
            raw_text: sampleToUse ? null : rawText,
            target_language: lang,
            mode
          }
        });
      }
      setResult(data);
    } catch (err) {
      setError(err.message || 'Could not interpret report.');
    } finally {
      setLoading(false);
    }
  }

  async function handlePlayAudio() {
    if (!result?.tts_script) return;
    if (audioPlaying) {
      stopAudio();
      return;
    }
    setAudioLoading(true);
    setError('');
    try {
      const blob = await apiRequest('/api/v1/reports/tts', {
        method: 'POST',
        body: { text: result.tts_script, language: result.target_language },
        responseType: 'blob'
      });
      if (audioUrlRef.current) URL.revokeObjectURL(audioUrlRef.current);
      const url = URL.createObjectURL(blob);
      audioUrlRef.current = url;
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => setAudioPlaying(false);
      audio.onerror = () => setAudioPlaying(false);
      await audio.play();
      setAudioPlaying(true);
    } catch (err) {
      setError(err.message || 'Voice synthesis unavailable.');
    } finally {
      setAudioLoading(false);
    }
  }

  function handleLanguageSwitch(nextLang) {
    setLanguage(nextLang);
    stopAudio();
    if (result) {
      runInterpretation(activeSampleId, nextLang);
    }
  }

  return (
    <div className="space-y-5">
      <div className="bg-white border border-slate-200 rounded-xl p-4 sm:p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <div className="flex items-center gap-2">
              <Languages className="w-5 h-5 text-tealmed-600" />
              <h2 className="text-base font-bold text-navy-900">
                Patient Lab Report Interpreter (తెలుగు · हिन्दी · English)
              </h2>
            </div>
            <p className="text-xs text-slate-600 mt-0.5">
              Upload a lab report photo/text or pick an Indian clinical sample to get verified native-language explanation & voice readback.
            </p>
          </div>
          <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-lg">
            <button
              onClick={() => setMode('groq_verified')}
              className={`px-2.5 py-1 text-xs font-semibold rounded-md transition ${
                mode === 'groq_verified' ? 'bg-tealmed-600 text-white' : 'text-slate-600 hover:text-navy-900'
              }`}
            >
              Groq AI + Verified
            </button>
            <button
              onClick={() => setMode('deterministic_offline')}
              className={`px-2.5 py-1 text-xs font-semibold rounded-md transition ${
                mode === 'deterministic_offline' ? 'bg-navy-900 text-white' : 'text-slate-600 hover:text-navy-900'
              }`}
            >
              Offline Deterministic
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-5 space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">1. Choose Patient Language</label>
              <div className="grid grid-cols-3 gap-2">
                {LANGUAGES.map((l) => (
                  <button
                    key={l.code}
                    onClick={() => handleLanguageSwitch(l.code)}
                    className={`p-2.5 rounded-lg border text-left transition ${
                      language === l.code
                        ? 'border-tealmed-600 bg-teal-50/70 text-navy-900 shadow-sm'
                        : 'border-slate-200 bg-white text-slate-700 hover:border-slate-300'
                    }`}
                  >
                    <div className="text-sm font-bold">{l.label}</div>
                    <div className="text-[11px] text-slate-500 truncate">{l.sub}</div>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">
                2. One-Click Indian Clinical Demo Reports
              </label>
              <div className="space-y-2">
                {samples.map((s) => (
                  <button
                    key={s.id}
                    onClick={() => {
                      setSelectedFile(null);
                      setActiveSampleId(s.id);
                      setRawText(s.raw_text);
                      runInterpretation(s.id, language);
                    }}
                    className={`w-full text-left p-3 rounded-lg border transition ${
                      activeSampleId === s.id
                        ? 'border-tealmed-600 bg-teal-50/60'
                        : 'border-slate-200 hover:border-tealmed-500 bg-slate-50/60'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-navy-900">{s.label}</span>
                      <span
                        className={`text-[10px] font-mono uppercase px-2 py-0.5 rounded-full border ${
                          STATUS_STYLES[s.severity_hint] || STATUS_STYLES.normal
                        }`}
                      >
                        {s.severity_hint}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-600 mt-1">{s.subtitle}</p>
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-semibold text-slate-700">
                3. Or Upload Lab Image (Groq Vision) / Paste Report Text
              </label>
              <label className="flex items-center justify-center gap-2 border-2 border-dashed border-slate-300 hover:border-tealmed-500 rounded-lg p-3 cursor-pointer bg-slate-50 transition">
                <Upload className="w-4 h-4 text-tealmed-600" />
                <span className="text-xs font-medium text-slate-700">
                  {selectedFile ? `Selected: ${selectedFile.name}` : 'Upload JPG / PNG / TXT lab report'}
                </span>
                <input
                  type="file"
                  accept="image/jpeg,image/png,text/plain"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    setSelectedFile(f);
                    if (f) setActiveSampleId(null);
                  }}
                />
              </label>
              <textarea
                rows={4}
                value={rawText}
                onChange={(e) => {
                  setRawText(e.target.value);
                  setActiveSampleId(null);
                  setSelectedFile(null);
                }}
                placeholder="Paste lab lines e.g. Platelet Count: 48,000 /uL&#10;Serum Potassium: 6.4 mEq/L"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono focus:outline-none focus:ring-2 focus:ring-tealmed-500"
              />
              <button
                onClick={() => runInterpretation(activeSampleId, language)}
                disabled={loading || (!selectedFile && !rawText.trim() && !activeSampleId)}
                className="w-full py-2.5 px-4 rounded-lg bg-navy-900 hover:bg-navy-800 disabled:opacity-50 text-white text-xs font-semibold flex items-center justify-center gap-2 transition"
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
                {loading ? 'Analyzing & Verifying Numbers...' : 'Interpret Report in Selected Language'}
              </button>
            </div>

            {error && (
              <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700">{error}</div>
            )}
          </div>

          <div className="lg:col-span-7 space-y-4">
            {!result ? (
              <div className="h-full min-h-[320px] flex flex-col items-center justify-center text-center p-8 rounded-xl border border-dashed border-slate-300 bg-slate-50/70">
                <FileText className="w-10 h-10 text-slate-400 mb-3" />
                <p className="text-sm font-semibold text-navy-900">Select a sample report or upload a lab photo</p>
                <p className="text-xs text-slate-500 mt-1 max-w-md">
                  HospitalOS extracts biomarkers, runs deterministic NABH critical-value gating, explains results in Telugu/Hindi/English, verifies 100% cross-lingual numeric parity, and plays native voice audio.
                </p>
              </div>
            ) : (
              <>
                {result.overall_severity === 'critical' && (
                  <div className="p-3.5 rounded-xl bg-rose-50 border-l-4 border-rose-600 flex items-start gap-3">
                    <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
                    <div>
                      <p className="text-xs font-bold text-rose-800 uppercase tracking-wide">
                        Deterministic NABH Critical-Value Escalation Active
                      </p>
                      <p className="text-xs text-rose-700 mt-0.5">
                        One or more critical lab thresholds were breached. False-reassurance phrases are hard-blocked; immediate physician review is required.
                      </p>
                    </div>
                  </div>
                )}

                <div className="bg-navy-900 text-white rounded-xl p-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-lg bg-tealmed-600/20 border border-tealmed-500/40 flex items-center justify-center">
                      <Volume2 className="w-5 h-5 text-tealmed-500" />
                    </div>
                    <div>
                      <p className="text-xs font-bold">Native Voice Explanation ({result.voice_name})</p>
                      <p className="text-[11px] text-slate-300">
                        Built for patients & elders — listens in natural {result.target_language.toUpperCase()} with spoken lab units.
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={handlePlayAudio}
                    disabled={audioLoading}
                    className="px-4 py-2 rounded-lg bg-tealmed-600 hover:bg-tealmed-500 text-white text-xs font-semibold flex items-center gap-2 transition"
                  >
                    {audioLoading ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : audioPlaying ? (
                      <Square className="w-3.5 h-3.5" />
                    ) : (
                      <Play className="w-3.5 h-3.5" />
                    )}
                    {audioLoading ? 'Generating Audio...' : audioPlaying ? 'Stop Audio' : 'Listen in Native Voice'}
                  </button>
                </div>

                <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-xs font-bold text-navy-900 uppercase tracking-wider">
                      Cross-Lingual Numeric Faithfulness & Provenance
                    </h3>
                    <button
                      onClick={() => setShowFaithfulness((v) => !v)}
                      className={`text-xs font-semibold px-2.5 py-1 rounded-full border flex items-center gap-1.5 ${
                        result.faithfulness?.exact_parity
                          ? 'bg-teal-50 text-teal-800 border-teal-200'
                          : 'bg-amber-50 text-amber-800 border-amber-200'
                      }`}
                    >
                      <ShieldCheck className="w-3.5 h-3.5" />
                      CL-NFS: {Math.round((result.faithfulness?.score || 0) * 100)}% (
                      {result.faithfulness?.matched_numbers?.length || 0}/
                      {result.faithfulness?.total_numbers_checked || 0} Numbers Verified)
                    </button>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {(result.sop_citations || []).map((sop) => (
                      <span
                        key={sop.id}
                        className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 text-navy-900 border border-slate-200"
                      >
                        {sop.id} · {sop.title}
                      </span>
                    ))}
                    {result.pipeline_trace?.groq_model && (
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-teal-50 text-teal-800 border border-teal-200">
                        LLM: {result.pipeline_trace.groq_model} ({result.pipeline_trace.llm_latency_ms} ms)
                      </span>
                    )}
                    {result.faithfulness?.auto_repaired && (
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
                        Auto-Repaired by V&R Loop
                      </span>
                    )}
                  </div>

                  {showFaithfulness && (
                    <div className="pt-2 border-t border-slate-100 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                      <div className="p-2.5 rounded-lg bg-teal-50/60 border border-teal-100">
                        <p className="font-semibold text-teal-900 mb-1">Matched Source Numbers</p>
                        <div className="flex flex-wrap gap-1.5">
                          {(result.faithfulness?.matched_numbers || []).map((m, idx) => (
                            <span key={idx} className="px-2 py-0.5 rounded bg-white border border-teal-200 font-mono text-[11px]">
                              {m.biomarker}: {m.token}
                            </span>
                          ))}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                        <p className="font-semibold text-navy-900 mb-1">Verifier Telemetry</p>
                        <p className="text-[11px] text-slate-600">
                          Verifier latency: <span className="font-mono">{result.faithfulness?.verifier_latency_ms} ms</span> · Script leakage:{' '}
                          <span className="font-mono">{result.faithfulness?.script_leakage_detected ? 'FLAGGED' : 'NONE'}</span> · Flagged numbers:{' '}
                          <span className="font-mono">{result.faithfulness?.flagged_numbers?.length || 0}</span>
                        </p>
                      </div>
                    </div>
                  )}
                </div>

                <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
                  <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                    <h3 className="text-xs font-bold text-navy-900 uppercase tracking-wider">
                      Structured Biomarker Risk Panel
                    </h3>
                    <span className="text-[11px] text-slate-500 font-mono">{result.biomarkers?.length || 0} analytes</span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50/70 text-slate-500 border-b border-slate-200">
                        <tr>
                          <th className="py-2 px-3 font-semibold">Biomarker</th>
                          <th className="py-2 px-3 font-semibold">Value</th>
                          <th className="py-2 px-3 font-semibold">Range Visual</th>
                          <th className="py-2 px-3 font-semibold">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {(result.biomarkers || []).map((b) => (
                          <tr
                            key={b.code}
                            className={b.status === 'critical' ? 'bg-rose-50/40' : ''}
                          >
                            <td className="py-2.5 px-3">
                              <div className="font-semibold text-navy-900">{b.name}</div>
                              <div className="text-[11px] text-slate-500">
                                Ref: {b.ref_low} – {b.ref_high} {b.unit}
                              </div>
                            </td>
                            <td className="py-2.5 px-3 font-mono font-bold text-navy-900 whitespace-nowrap">
                              {b.value} <span className="font-normal text-slate-500">{b.unit}</span>
                            </td>
                            <td className="py-2.5 px-3">
                              <RangeBarSvg value={b.value} refLow={b.ref_low} refHigh={b.ref_high} status={b.status} />
                            </td>
                            <td className="py-2.5 px-3">
                              <span
                                className={`inline-block text-[10px] font-mono uppercase px-2 py-0.5 rounded-full border ${
                                  STATUS_STYLES[b.status] || STATUS_STYLES.normal
                                }`}
                              >
                                {b.status}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="bg-teal-50/40 border border-teal-200/80 rounded-xl p-4 space-y-3">
                  <div>
                    <h3 className="text-xs font-bold text-navy-900 uppercase tracking-wider mb-1">
                      Patient-Friendly Explanation
                    </h3>
                    <p className="text-sm leading-relaxed text-slate-800">{result.explanation?.what_it_means}</p>
                  </div>

                  {result.explanation?.red_flags?.length > 0 && (
                    <div className="p-3 rounded-lg bg-rose-50 border border-rose-200">
                      <h4 className="text-xs font-bold text-rose-800 mb-1">Urgent Red Flags</h4>
                      <ul className="list-disc pl-4 space-y-1 text-xs text-rose-800">
                        {result.explanation.red_flags.map((rf, i) => (
                          <li key={i}>{rf}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className="p-3 rounded-lg bg-white border border-slate-200">
                      <h4 className="text-xs font-bold text-navy-900 mb-1.5">Questions for Your Doctor</h4>
                      <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700">
                        {(result.explanation?.doctor_questions || []).map((q, i) => (
                          <li key={i}>{q}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="p-3 rounded-lg bg-white border border-slate-200">
                      <h4 className="text-xs font-bold text-navy-900 mb-1.5">Safe Next Steps</h4>
                      <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700">
                        {(result.explanation?.next_steps || []).map((s, i) => (
                          <li key={i}>{s}</li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  <p className="text-[11px] text-slate-500 flex items-center gap-1.5 pt-1">
                    <CheckCircle2 className="w-3.5 h-3.5 text-tealmed-600" />
                    Clinical AI Safety Disclaimer (SOP-DAT-015): Verified for educational clarity; always confirm treatment decisions with a licensed physician.
                  </p>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

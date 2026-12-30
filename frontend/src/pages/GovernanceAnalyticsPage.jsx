import { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, Bot, Filter, Info, Scale, Send, Sparkles } from 'lucide-react';
import { api } from '../lib/api';
import MandalDevelopmentExplorer from '../components/MandalDevelopmentExplorer';

const PIE_COLORS = ['#0f2744', '#0ea5e9', '#0d9488', '#d97706'];

const SAMPLE_PROMPTS = [
  'Which ward has the highest pending complaints?',
  'What are the most reported civic issues?',
  'What is the average complaint resolution time?',
  'How have resolution rates changed over time?',
  'Which areas have recurring drainage problems?',
  'How many government projects have been completed?',
];

const UNRELATED_SAMPLE_WARDS = [
  'Central Civic Core',
  'Indiranagar East',
  'Koramangala South',
  'Malleshwaram North',
  'Jayanagar West',
];

export default function GovernanceAnalyticsPage() {
  const [refData, setRefData] = useState({
    municipalities: [],
    wards: [],
    categories: [],
    administration_periods: [],
  });
  const [ulbData, setUlbData] = useState({ districts: [], ulbs_by_district: {} });
  const [selectedUlb, setSelectedUlb] = useState('');
  const [ulbWards, setUlbWards] = useState({ loaded: false, data_available: false, wards: [], message: '' });
  const [filters, setFilters] = useState({
    district: '',
    municipality_id: '',
    ward_id: '',
    ward_name: '',
    category: '',
    date_from: '',
    date_to: '',
    period_id: '',
  });
  const [analytics, setAnalytics] = useState(null);
  const [periodCompare, setPeriodCompare] = useState(null);
  const [periodAId, setPeriodAId] = useState('');
  const [periodBId, setPeriodBId] = useState('');
  const [loading, setLoading] = useState(true);

  // Governance AI Assistant state
  const [question, setQuestion] = useState('');
  const [assistantBusy, setAssistantBusy] = useState(false);
  const [messages, setMessages] = useState([]);

  useEffect(() => {
    Promise.all([api.referenceData(), api.telanganaUlbs()]).then(([res, ulbs]) => {
      setRefData(res);
      setUlbData(ulbs || { districts: [], ulbs_by_district: {} });
      if (res.administration_periods?.length >= 2) {
        setPeriodAId(res.administration_periods[0].id);
        setPeriodBId(res.administration_periods[1].id);
      }
    });
  }, []);

  useEffect(() => {
    setLoading(true);
    api
      .analyticsOverview(filters)
      .then((res) => setAnalytics(res))
      .finally(() => setLoading(false));
  }, [filters]);

  useEffect(() => {
    api.comparePeriods(periodAId, periodBId).then((res) => setPeriodCompare(res));
  }, [periodAId, periodBId]);

  const askAssistant = async (qText) => {
    const q = (qText ?? question).trim();
    if (!q || q.length < 3) return;
    setMessages((prev) => [...prev, { role: 'user', text: q }]);
    if (!qText) setQuestion('');
    setAssistantBusy(true);
    try {
      const res = await api.askAssistant({
        question: q,
        ward_id: filters.ward_id || null,
        category: filters.category || null,
        period_id: filters.period_id || null,
      });
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          llm_mode: res.llm_mode,
          supporting_data: res.supporting_data,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', text: `Error: ${err.message}` }]);
    } finally {
      setAssistantBusy(false);
    }
  };

  const s = analytics?.summary;
  const periodChartData = (periodCompare?.comparison || []).map((p) => ({
    name: p.label,
    Received: p.complaints_received_in_period,
    'Resolved (Same Term)': p.resolved_from_same_period,
    'Resolved (Carried Over)': p.resolved_carried_over_from_prior,
    'Pending Backlog': p.pending_backlog_from_period,
  }));

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-navy-50 px-3 py-1 text-xs font-semibold text-navy-800">
            <Scale className="h-3.5 w-3.5 text-teal-600" aria-hidden="true" />
            Politically Neutral Public Transparency Dashboard
          </span>
          <h1 className="mt-2 font-display text-2xl font-bold text-navy-900 sm:text-3xl">
            Civic Governance Analytics
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Track real-time complaint resolution performance across wards, issue categories, and historical
            administration periods.
          </p>
        </div>

        {s && s.sample_records_count > 0 && (
          <div className="max-w-sm rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <div className="flex items-center gap-1.5 font-semibold">
              <Info className="h-4 w-4 shrink-0" aria-hidden="true" />
              Data Transparency Disclosure
            </div>
            <p className="mt-1 leading-relaxed">
              Showing <strong>{s.live_records_count}</strong> live submission(s) and{' '}
              <strong>{s.sample_records_count}</strong> clearly labeled sample baseline record(s).
            </p>
          </div>
        )}
      </div>

      {/* Filters Bar (Hierarchical Telangana District -> Municipality/Corporation -> Ward) */}
      <search className="mt-6 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-7">
          <div>
            <label htmlFor="f-dist" className="block text-[11px] font-semibold text-slate-500">
              Telangana District
            </label>
            <select
              id="f-dist"
              value={filters.district}
              onChange={(e) => {
                setSelectedUlb('');
                setUlbWards({ loaded: false, data_available: false, wards: [], message: '' });
                setFilters({ ...filters, district: e.target.value, municipality_id: '', ward_id: '', ward_name: '' });
              }}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All Districts</option>
              {(ulbData.districts || []).map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="f-muni" className="block text-[11px] font-semibold text-slate-500">
              Municipality / Corporation
            </label>
            <select
              id="f-muni"
              value={selectedUlb || filters.municipality_id}
              onChange={async (e) => {
                const val = e.target.value;
                setSelectedUlb(val);
                const dbMuni = refData.municipalities.find(
                  (m) => m.id === val || m.name.toLowerCase() === val.toLowerCase()
                );
                setFilters({ ...filters, municipality_id: dbMuni ? dbMuni.id : '', ward_id: '', ward_name: '' });
                if (!val) {
                  setUlbWards({ loaded: false, data_available: false, wards: [], message: '' });
                  return;
                }
                try {
                  const res = await api.ulbWards(val, filters.district);
                  setUlbWards({
                    loaded: true,
                    data_available: Boolean(res.data_available),
                    wards: res.wards || [],
                    message: res.message || '',
                  });
                } catch {
                  setUlbWards({ loaded: true, data_available: false, wards: [], message: 'Ward data unavailable' });
                }
              }}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All Municipalities</option>
              {filters.district
                ? (ulbData.ulbs_by_district?.[filters.district] || []).map((u) => (
                    <option key={u.name} value={u.name}>
                      {u.name} ({u.type})
                    </option>
                  ))
                : Object.entries(ulbData.ulbs_by_district || {}).flatMap(([d, ulbs]) =>
                    ulbs.map((u) => (
                      <option key={`${d}-${u.name}`} value={u.name}>
                        {u.name} — {d}
                      </option>
                    ))
                  )}
            </select>
          </div>

          <div>
            <label htmlFor="f-ward" className="block text-[11px] font-semibold text-slate-500">
              Ward {selectedUlb && ulbWards.loaded && ulbWards.wards.length > 0 ? `(${ulbWards.wards.length})` : ''}
            </label>
            <select
              id="f-ward"
              disabled={Boolean(selectedUlb && ulbWards.loaded && !ulbWards.data_available)}
              value={selectedUlb ? filters.ward_name : filters.ward_id}
              onChange={(e) => {
                const val = e.target.value;
                if (selectedUlb) {
                  setFilters({ ...filters, ward_id: '', ward_name: val });
                } else {
                  setFilters({ ...filters, ward_id: val, ward_name: '' });
                }
              }}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs disabled:opacity-60"
            >
              {selectedUlb ? (
                ulbWards.loaded && !ulbWards.data_available ? (
                  <option value="">Ward data unavailable</option>
                ) : (
                  <>
                    <option value="">All Wards</option>
                    {ulbWards.wards.map((w) => (
                      <option key={`${w.ward_number}-${w.name}`} value={w.name}>
                        Ward {w.ward_number} — {w.name}
                      </option>
                    ))}
                  </>
                )
              ) : (
                <option value="">All Wards (select Municipality first)</option>
              )}
            </select>
          </div>

          <div>
            <label htmlFor="f-cat" className="block text-[11px] font-semibold text-slate-500">
              Issue Category
            </label>
            <select
              id="f-cat"
              value={filters.category}
              onChange={(e) => setFilters({ ...filters, category: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All Categories</option>
              {refData.categories.map((c) => (
                <option key={c.id} value={c.name}>
                  {c.name}
                </option>
              ))}
              {!refData.categories.some((c) => c.name === 'Other') && <option value="Other">Other</option>}
            </select>
          </div>

          <div>
            <label htmlFor="f-period" className="block text-[11px] font-semibold text-slate-500">
              Administration Period
            </label>
            <select
              id="f-period"
              value={filters.period_id}
              onChange={(e) => setFilters({ ...filters, period_id: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">All Periods</option>
              {refData.administration_periods.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="f-from" className="block text-[11px] font-semibold text-slate-500">
              From Date
            </label>
            <input
              id="f-from"
              type="date"
              value={filters.date_from}
              onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>

          <div className="flex items-end gap-2">
            <div className="flex-1">
              <label htmlFor="f-to" className="block text-[11px] font-semibold text-slate-500">
                To Date
              </label>
              <input
                id="f-to"
                type="date"
                value={filters.date_to}
                onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <button
              type="button"
              onClick={() => {
                setSelectedUlb('');
                setUlbWards({ loaded: false, data_available: false, wards: [], message: '' });
                setFilters({
                  district: '',
                  municipality_id: '',
                  ward_id: '',
                  ward_name: '',
                  category: '',
                  date_from: '',
                  date_to: '',
                  period_id: '',
                });
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <Filter className="h-3.5 w-3.5" aria-hidden="true" />
              Reset
            </button>
          </div>
        </div>
      </search>

      {/* Core Metrics Grid */}
      <section className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-7">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Received</p>
          <p className="mt-1 font-display text-2xl font-bold text-navy-900">{s ? s.total_received : '—'}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Resolved</p>
          <p className="mt-1 font-display text-2xl font-bold text-emerald-600">{s ? s.total_resolved : '—'}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Ongoing</p>
          <p className="mt-1 font-display text-2xl font-bold text-indigo-600">{s ? s.total_ongoing : '—'}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Pending</p>
          <p className="mt-1 font-display text-2xl font-bold text-amber-600">{s ? s.total_pending : '—'}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Resolution %</p>
          <p className="mt-1 font-display text-2xl font-bold text-sky-600">
            {s ? `${s.resolution_percentage}%` : '—'}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Avg Resolution</p>
          <p className="mt-1 font-display text-2xl font-bold text-navy-900">
            {s?.avg_resolution_hours ? `${s.avg_resolution_hours}h` : '—'}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-[11px] font-semibold uppercase text-slate-500">Median Resolution</p>
          <p className="mt-1 font-display text-2xl font-bold text-teal-600">
            {s?.median_resolution_hours ? `${s.median_resolution_hours}h` : '—'}
          </p>
        </div>
      </section>

      {/* Civic Governance AI Assistant */}
      <section className="mt-8 rounded-2xl border border-sky-200 bg-gradient-to-br from-navy-900 to-navy-800 p-6 text-white shadow-md">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-civic-sky text-navy-900">
              <Bot className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h2 className="font-display text-lg font-bold">Civic Governance AI Assistant</h2>
              <p className="text-xs text-slate-300">
                Queries live Supabase/SQL statistics before responding—never invents figures.
              </p>
            </div>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-white/10 px-3 py-1 text-[11px] text-sky-200">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Grounded Analytics RAG
          </span>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((p) => (
            <button
              key={p}
              type="button"
              disabled={assistantBusy}
              onClick={() => askAssistant(p)}
              className="rounded-full border border-slate-600 bg-navy-900/60 px-3 py-1 text-xs text-slate-200 hover:border-sky-400 hover:text-white"
            >
              {p}
            </button>
          ))}
        </div>

        {messages.length > 0 && (
          <div className="mt-4 max-h-72 space-y-3 overflow-y-auto rounded-xl bg-navy-900/70 p-4">
            {messages.map((m, idx) => (
              <div key={idx} className={m.role === 'user' ? 'text-right' : 'text-left'}>
                <div
                  className={`inline-block max-w-3xl rounded-xl px-4 py-2.5 text-xs leading-relaxed ${
                    m.role === 'user' ? 'bg-civic-sky text-navy-900 font-semibold' : 'bg-white text-slate-800'
                  }`}
                >
                  <p className="whitespace-pre-line">{m.text}</p>
                  {m.llm_mode && (
                    <p className="mt-1.5 border-t border-slate-200 pt-1 text-[10px] text-slate-500">
                      Source: {m.llm_mode}
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            askAssistant();
          }}
          className="mt-4 flex gap-2"
        >
          <label htmlFor="ai-assistant-input" className="sr-only">
            Ask a governance analytics question
          </label>
          <input
            id="ai-assistant-input"
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about ward backlogs, resolution trends, recurring drainage problems..."
            className="flex-1 rounded-xl border border-slate-600 bg-navy-900/80 px-4 py-2.5 text-sm text-white placeholder-slate-400 focus:border-sky-400 focus:outline-none"
          />
          <button
            type="submit"
            disabled={assistantBusy}
            className="inline-flex items-center gap-1.5 rounded-xl bg-civic-sky px-5 py-2.5 text-sm font-semibold text-navy-900 hover:bg-sky-400 disabled:opacity-60"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            {assistantBusy ? 'Querying...' : 'Ask'}
          </button>
        </form>
      </section>

      {/* 6 Interactive Recharts Visualizations */}
      {!loading && analytics && (
        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          {/* Chart 1: Monthly Received vs Resolved */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-display text-base font-bold text-navy-900">
              1. Monthly Complaints Received vs. Resolved
            </h2>
            <div className="mt-4 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.monthly_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="received" name="Received" fill="#0f2744" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="resolved" name="Resolved" fill="#0d9488" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* Chart 2: Complaint Resolution Rate Trend */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-display text-base font-bold text-navy-900">2. Complaint Resolution Rate Trends (%)</h2>
            <div className="mt-4 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={analytics.monthly_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="resolution_rate"
                    name="Resolution Rate (%)"
                    stroke="#0ea5e9"
                    strokeWidth={2.5}
                    dot={{ r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* Chart 3: Issue Category Distribution */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-display text-base font-bold text-navy-900">3. Issue Category Distribution</h2>
            <div className="mt-4 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={analytics.category_distribution}
                    dataKey="total"
                    nameKey="category"
                    cx="50%"
                    cy="50%"
                    outerRadius={88}
                    label={({ category, total }) => `${category} (${total})`}
                  >
                    {analytics.category_distribution.map((entry, idx) => (
                      <Cell key={entry.category} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* Chart 4: Ward-wise Resolution Comparison */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-display text-base font-bold text-navy-900">4. Ward-Wise Resolution Comparison</h2>
            <div className="mt-4 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.ward_statistics} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="ward_name" type="category" width={120} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="resolved" name="Resolved" stackId="a" fill="#16a34a" />
                  <Bar dataKey="pending" name="Pending" stackId="a" fill="#d97706" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* Chart 5: Pending Complaint Backlog Trend */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-display text-base font-bold text-navy-900">5. Pending Complaint Backlog Trend</h2>
            <div className="mt-4 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={analytics.monthly_trends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="pending_backlog"
                    name="Cumulative Backlog"
                    stroke="#d97706"
                    fill="#fef3c7"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* Chart 6: Administration-Period Comparison */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="font-display text-base font-bold text-navy-900">6. Administration-Period Comparison</h2>
            <div className="mt-4 h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={periodChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="Received" fill="#0f2744" />
                  <Bar dataKey="Resolved (Same Term)" fill="#16a34a" />
                  <Bar dataKey="Resolved (Carried Over)" fill="#0ea5e9" />
                  <Bar dataKey="Pending Backlog" fill="#d97706" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
        </div>
      )}

      {/* Historical Administration Comparison Table & Methodology */}
      {periodCompare && (
        <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="font-display text-xl font-bold text-navy-900">
                Historical Administration Period Comparison
              </h2>
              <p className="mt-1 text-xs text-slate-600">{periodCompare.methodology_note}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <select
                aria-label="Compare administration period A"
                value={periodAId}
                onChange={(e) => setPeriodAId(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5"
              >
                {refData.administration_periods.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
              <span className="font-semibold text-slate-400">vs.</span>
              <select
                aria-label="Compare administration period B"
                value={periodBId}
                onChange={(e) => setPeriodBId(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5"
              >
                {refData.administration_periods.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="mt-5 grid gap-5 md:grid-cols-2">
            {(periodCompare.comparison || []).map((p) => (
              <div key={p.period_id} className="rounded-xl border border-slate-200 bg-slate-50 p-5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-display text-base font-bold text-navy-900">{p.term_name}</h3>
                  {p.is_sample_data && (
                    <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                      Includes Sample Data
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-xs text-slate-500">
                  {p.start_date} to {p.end_date} &bull; {p.data_completeness_note}
                </p>
                <dl className="mt-4 grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-lg bg-white p-3">
                    <dt className="text-slate-500">Complaints Received</dt>
                    <dd className="mt-1 font-display text-lg font-bold text-navy-900">
                      {p.complaints_received_in_period}
                    </dd>
                  </div>
                  <div className="rounded-lg bg-white p-3">
                    <dt className="text-slate-500">Total Resolved During Period</dt>
                    <dd className="mt-1 font-display text-lg font-bold text-emerald-700">
                      {p.complaints_resolved_during_period}
                    </dd>
                  </div>
                  <div className="rounded-lg bg-white p-3">
                    <dt className="text-slate-500">Same-Period Resolution Rate</dt>
                    <dd className="mt-1 font-display text-lg font-bold text-sky-700">
                      {p.period_resolution_rate_pct}%
                    </dd>
                  </div>
                  <div className="rounded-lg bg-white p-3">
                    <dt className="text-slate-500">Carried Over &amp; Resolved</dt>
                    <dd className="mt-1 font-display text-lg font-bold text-teal-700">
                      {p.resolved_carried_over_from_prior}
                    </dd>
                  </div>
                  <div className="rounded-lg bg-white p-3">
                    <dt className="text-slate-500">Avg Resolution Time</dt>
                    <dd className="mt-1 font-semibold text-slate-800">
                      {p.avg_resolution_hours ? `${p.avg_resolution_hours} hrs` : 'N/A'}
                    </dd>
                  </div>
                  <div className="rounded-lg bg-white p-3">
                    <dt className="text-slate-500">Pending Backlog</dt>
                    <dd className="mt-1 font-semibold text-amber-700">{p.pending_backlog_from_period}</dd>
                  </div>
                </dl>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Recurring Civic Issues & Ward Table */}
      {analytics && (
        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-navy-900">
              <AlertTriangle className="h-5 w-5 text-amber-600" aria-hidden="true" />
              Recurring Civic Issue Hotspots
            </h2>
            <div className="mt-4 space-y-2.5">
              {analytics.recurring_issues.map((item, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-4 py-3 text-xs"
                >
                  <div>
                    <p className="font-semibold text-navy-900">
                      {item.ward_name} &bull; {item.category}
                    </p>
                    <p className="text-slate-500">{item.pending} pending out of {item.count} total reports</p>
                  </div>
                  <span className="rounded-full bg-amber-100 px-2.5 py-1 font-semibold text-amber-800">
                    {item.count} Reports
                  </span>
                </div>
              ))}
            </div>
          </section>

          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="font-display text-lg font-bold text-navy-900">Ward-Wise Breakdown</h2>
            <div className="mt-4 overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <caption className="sr-only">Ward-wise complaint statistics</caption>
                <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                  <tr>
                    <th scope="col" className="px-3 py-2">Ward</th>
                    <th scope="col" className="px-3 py-2">Total</th>
                    <th scope="col" className="px-3 py-2">Resolved</th>
                    <th scope="col" className="px-3 py-2">Pending</th>
                    <th scope="col" className="px-3 py-2">Rate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {analytics.ward_statistics.map((w) => (
                    <tr key={w.ward_id}>
                      <td className="px-3 py-2.5 font-semibold text-slate-900">{w.ward_name}</td>
                      <td className="px-3 py-2.5">{w.total}</td>
                      <td className="px-3 py-2.5 text-emerald-700">{w.resolved}</td>
                      <td className="px-3 py-2.5 text-amber-700">{w.pending}</td>
                      <td className="px-3 py-2.5 font-semibold">{w.resolution_rate}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {/* Telangana -> District -> Mandal -> Government Development Dashboard */}
      <MandalDevelopmentExplorer />
    </div>
  );
}

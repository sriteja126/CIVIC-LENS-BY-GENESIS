import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ArrowLeft, Building2, Info, MapPin } from 'lucide-react';
import { api } from '../lib/api';

const PIE_COLORS = ['#16a34a', '#0ea5e9', '#d97706'];

export default function MandalDevelopmentExplorer() {
  const [tgData, setTgData] = useState({ districts: [], mandals_by_district: {} });
  const [selectedDistrict, setSelectedDistrict] = useState('');
  const [selectedMandal, setSelectedMandal] = useState('');
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api
      .telanganaDistricts()
      .then((res) => setTgData(res || { districts: [], mandals_by_district: {} }))
      .catch(() => {});
  }, []);

  const openMandalDashboard = async (district, mandal) => {
    setSelectedDistrict(district);
    setSelectedMandal(mandal);
    setLoading(true);
    try {
      const res = await api.mandalDevelopment(district, mandal);
      setDashboard(res);
    } finally {
      setLoading(false);
    }
  };

  const resetToDistricts = () => {
    setSelectedDistrict('');
    setSelectedMandal('');
    setDashboard(null);
  };

  const resetToMandals = () => {
    setSelectedMandal('');
    setDashboard(null);
  };

  return (
    <section className="mt-10 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-navy-50 px-3 py-1 text-xs font-semibold text-navy-800">
            <Building2 className="h-3.5 w-3.5 text-teal-600" />
            Telangana &rarr; District &rarr; Mandal &rarr; Development Dashboard
          </span>
          <h2 className="mt-2 font-display text-xl font-bold text-navy-900">
            Mandal-Wise Government Development Works
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Reuses the canonical 33-district Telangana master mapping from Municipal Officer Management. Shows
            verified records honestly—never fabricated budgets or fake projects.
          </p>
        </div>

        {/* Breadcrumb navigation */}
        <div className="flex flex-wrap items-center gap-1.5 text-xs font-semibold">
          <button
            type="button"
            onClick={resetToDistricts}
            className="text-sky-700 hover:underline"
          >
            Telangana ({tgData.districts.length} Districts)
          </button>
          {selectedDistrict && (
            <>
              <span className="text-slate-400">/</span>
              <button type="button" onClick={resetToMandals} className="text-sky-700 hover:underline">
                {selectedDistrict}
              </button>
            </>
          )}
          {selectedMandal && (
            <>
              <span className="text-slate-400">/</span>
              <span className="text-navy-900">{selectedMandal} Mandal</span>
            </>
          )}
        </div>
      </div>

      {/* Step 1: District Selection */}
      {!selectedDistrict && (
        <div className="mt-5 grid gap-2.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
          {tgData.districts.map((dist) => {
            const mandalCount = (tgData.mandals_by_district?.[dist] || []).length;
            return (
              <button
                key={dist}
                type="button"
                onClick={() => setSelectedDistrict(dist)}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-left transition hover:border-sky-400 hover:bg-sky-50/50"
              >
                <div>
                  <p className="text-sm font-semibold text-navy-900">{dist}</p>
                  <p className="text-[11px] text-slate-500">{mandalCount} mandals</p>
                </div>
                <MapPin className="h-4 w-4 shrink-0 text-sky-600" />
              </button>
            );
          })}
        </div>
      )}

      {/* Step 2: Mandal Selection */}
      {selectedDistrict && !selectedMandal && (
        <div className="mt-5">
          <button
            type="button"
            onClick={resetToDistricts}
            className="mb-4 inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to all Telangana districts
          </button>
          <div className="grid gap-2.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
            {(tgData.mandals_by_district?.[selectedDistrict] || []).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => openMandalDashboard(selectedDistrict, m)}
                className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-left text-sm font-semibold text-navy-900 shadow-sm transition hover:border-teal-400 hover:bg-teal-50/40"
              >
                {m} Mandal
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Step 3: Mandal Government Development Dashboard */}
      {selectedMandal && (
        <div className="mt-5 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <button
              type="button"
              onClick={resetToMandals}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Back to {selectedDistrict} mandals
            </button>
            {dashboard?.government_projects && (
              <div className="text-[11px] text-slate-500">
                Source: <strong>{dashboard.government_projects.source}</strong> &bull; Last Updated:{' '}
                <strong>{dashboard.government_projects.last_updated || 'Data unavailable'}</strong>
              </div>
            )}
          </div>

          {loading ? (
            <p className="py-8 text-center text-sm text-slate-500">Loading mandal dashboard...</p>
          ) : (
            dashboard && (
              <>
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                  <div className="flex items-center gap-1.5 font-bold">
                    <Info className="h-4 w-4 shrink-0" />
                    Official Government Data Transparency Notice
                  </div>
                  <p className="mt-1 leading-relaxed">{dashboard.data_transparency_note}</p>
                </div>

                {/* Official Government Project KPI Cards (honest Data unavailable) */}
                <div>
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Official Government Development Projects ({selectedMandal} Mandal, {selectedDistrict})
                  </h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
                    {[
                      { label: 'Total Projects', val: dashboard.government_projects.summary.total_projects },
                      { label: 'Completed', val: dashboard.government_projects.summary.completed },
                      { label: 'Ongoing', val: dashboard.government_projects.summary.ongoing },
                      { label: 'Pending', val: dashboard.government_projects.summary.pending },
                      { label: 'Allocated Funds', val: dashboard.government_projects.summary.allocated_funds },
                      { label: 'Expenditure', val: dashboard.government_projects.summary.expenditure },
                    ].map((card) => (
                      <div key={card.label} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                        <p className="text-[10px] font-semibold uppercase text-slate-500">{card.label}</p>
                        <p className="mt-1 text-sm font-bold text-slate-700">
                          {card.val !== null && card.val !== undefined ? card.val : 'Data unavailable'}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Category Matrix */}
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  {dashboard.government_projects.category_metrics.map((cat) => (
                    <div key={cat.category} className="rounded-xl border border-slate-200 p-3.5 text-xs">
                      <p className="font-semibold text-navy-900">{cat.category}</p>
                      <p className="mt-1.5 text-slate-500">
                        Projects: <strong>{cat.projects ?? 'Data unavailable'}</strong>
                      </p>
                      <p className="mt-0.5 text-slate-500">
                        Expenditure: <strong>{cat.expenditure ?? 'Data unavailable'}</strong>
                      </p>
                    </div>
                  ))}
                </div>

                {/* Visual Analytics from REAL CivicLens Live DB records in this Mandal */}
                <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-display text-base font-bold text-navy-900">
                      CivicLens Live Verified Records in {selectedMandal} Mandal (
                      {dashboard.civiclens_verified_records.total} Reports)
                    </h3>
                    <span className="text-[11px] text-slate-500">
                      Source: {dashboard.civiclens_verified_records.source}
                    </span>
                  </div>

                  {dashboard.civiclens_verified_records.total === 0 ? (
                    <p className="mt-4 rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center text-xs text-slate-500">
                      No citizen-reported CivicLens records logged for {selectedMandal} Mandal yet.
                    </p>
                  ) : (
                    <div className="mt-4 grid gap-6 lg:grid-cols-2">
                      <div className="rounded-xl border border-slate-200 bg-white p-4">
                        <p className="text-xs font-bold text-navy-900">Status Distribution (Completed / Ongoing / Pending)</p>
                        <div className="mt-2 h-56">
                          <ResponsiveContainer width="100%" height="100%">
                            <PieChart>
                              <Pie
                                data={dashboard.civiclens_verified_records.status_distribution.filter((d) => d.value > 0)}
                                dataKey="value"
                                nameKey="name"
                                cx="50%"
                                cy="50%"
                                outerRadius={78}
                                label={({ name, value }) => `${name}: ${value}`}
                              >
                                {dashboard.civiclens_verified_records.status_distribution
                                  .filter((d) => d.value > 0)
                                  .map((entry, idx) => (
                                    <Cell key={entry.name} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                                  ))}
                              </Pie>
                              <Tooltip />
                            </PieChart>
                          </ResponsiveContainer>
                        </div>
                      </div>

                      <div className="rounded-xl border border-slate-200 bg-white p-4">
                        <p className="text-xs font-bold text-navy-900">Civic Issue Categories in {selectedMandal} Mandal</p>
                        <div className="mt-2 h-56">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={dashboard.civiclens_verified_records.category_distribution}>
                              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                              <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                              <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                              <Tooltip />
                              <Bar dataKey="count" name="Reports" fill="#0f2744" radius={[4, 4, 0, 0]} />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    </div>
                  )}
                </div>

                {/* Detailed Official Government Projects Table */}
                <div className="overflow-hidden rounded-xl border border-slate-200">
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                      <caption className="bg-slate-50 px-4 py-3 text-left font-bold text-navy-900">
                        Detailed Official Government Project List — {selectedMandal} Mandal
                      </caption>
                      <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                        <tr>
                          <th className="px-4 py-2.5">Project Name</th>
                          <th className="px-4 py-2.5">Department</th>
                          <th className="px-4 py-2.5">Status</th>
                          <th className="px-4 py-2.5">Location</th>
                          <th className="px-4 py-2.5">Expenditure</th>
                          <th className="px-4 py-2.5">Completion Details</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {dashboard.government_projects.projects.length === 0 ? (
                          <tr>
                            <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                              Data unavailable — No verified official government project dataset is connected for{' '}
                              {selectedMandal} Mandal yet.
                            </td>
                          </tr>
                        ) : (
                          dashboard.government_projects.projects.map((p, i) => (
                            <tr key={i}>
                              <td className="px-4 py-2.5 font-semibold text-slate-900">{p.name}</td>
                              <td className="px-4 py-2.5">{p.department}</td>
                              <td className="px-4 py-2.5">{p.status}</td>
                              <td className="px-4 py-2.5">{p.location}</td>
                              <td className="px-4 py-2.5">{p.expenditure ?? 'Data unavailable'}</td>
                              <td className="px-4 py-2.5">{p.completion_details ?? 'Data unavailable'}</td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </>
            )
          )}
        </div>
      )}
    </section>
  );
}

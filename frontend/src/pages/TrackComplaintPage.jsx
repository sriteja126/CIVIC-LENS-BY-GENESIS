import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Search } from 'lucide-react';
import { api } from '../lib/api';
import { PriorityBadge, SampleDataBadge, StatusBadge } from '../components/StatusBadge';

export default function TrackComplaintPage() {
  const [trackingId, setTrackingId] = useState('');
  const [result, setResult] = useState(null);
  const [recent, setRecent] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api
      .listComplaints({ limit: 8 })
      .then((res) => setRecent(res.complaints || []))
      .catch(() => setRecent([]));
  }, []);

  const handleTrack = async (e) => {
    e.preventDefault();
    if (!trackingId.trim()) return;
    setError('');
    setResult(null);
    setLoading(true);
    try {
      const data = await api.trackComplaint(trackingId.trim());
      setResult(data);
    } catch (err) {
      setError(err.message || 'Complaint not found.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="font-display text-2xl font-bold text-navy-900 sm:text-3xl">Track a Civic Complaint</h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Enter a CivicLens tracking ID (for example <code className="rounded bg-slate-100 px-1.5 py-0.5">CL-2026-1038</code>) to
          inspect live status history and resolution verification.
        </p>

        <search className="mt-6">
          <form onSubmit={handleTrack} className="flex flex-col gap-3 sm:flex-row">
            <label htmlFor="track-input" className="sr-only">
              Complaint Tracking ID
            </label>
            <input
              id="track-input"
              type="search"
              value={trackingId}
              onChange={(e) => setTrackingId(e.target.value)}
              placeholder="Enter tracking ID (e.g., CL-2026-...)"
              className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 font-mono text-sm focus:border-sky-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-navy-900 px-6 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
            >
              <Search className="h-4 w-4" aria-hidden="true" />
              {loading ? 'Searching...' : 'Track Status'}
            </button>
          </form>
        </search>

        {error && (
          <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        {result && (
          <div className="mt-6 rounded-xl border border-sky-200 bg-sky-50/40 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <span className="font-mono text-base font-bold text-navy-900">{result.tracking_id}</span>
                <StatusBadge status={result.status} />
                <PriorityBadge priority={result.priority} score={result.priority_score} />
                <SampleDataBadge isSample={result.is_sample_data} />
              </div>
              <Link
                to={`/complaints/${result.id}`}
                className="inline-flex items-center gap-1 text-sm font-semibold text-sky-700 hover:underline"
              >
                Open Full Timeline
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
            <p className="mt-2 text-sm font-semibold text-slate-900">
              {result.category} &bull; {result.ward_name || 'Civic Ward'}
            </p>
            <p className="mt-1 text-sm text-slate-700">{result.description}</p>
          </div>
        )}
      </div>

      <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="font-display text-lg font-bold text-navy-900">Recent Public Complaints</h2>
        <div className="mt-4 divide-y divide-slate-100">
          {recent.map((c) => (
            <div key={c.id} className="flex flex-col justify-between gap-2 py-3 sm:flex-row sm:items-center">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold text-navy-900">{c.tracking_id}</span>
                  <span className="text-xs font-semibold text-slate-700">{c.category}</span>
                  <StatusBadge status={c.status} />
                  <SampleDataBadge isSample={c.is_sample_data} />
                </div>
                <p className="mt-1 line-clamp-1 text-xs text-slate-600">{c.description}</p>
              </div>
              <Link
                to={`/complaints/${c.id}`}
                className="shrink-0 text-xs font-semibold text-sky-700 hover:underline"
              >
                Inspect &rarr;
              </Link>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

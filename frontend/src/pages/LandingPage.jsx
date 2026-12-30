import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Bot,
  Camera,
  CheckCircle2,
  Compass,
  Layers,
  MapPin,
  Scale,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { api } from '../lib/api';

const CATEGORIES = [
  {
    name: 'Pothole & Road Damage',
    desc: 'Asphalt cavities, sunken utility cuts, and damaged pedestrian edges.',
    color: 'border-red-200 bg-red-50/70 text-red-800',
  },
  {
    name: 'Garbage Overflow',
    desc: 'Overflowing community bins, roadside dumping, and missed pickups.',
    color: 'border-amber-200 bg-amber-50/70 text-amber-800',
  },
  {
    name: 'Damaged Streetlight',
    desc: 'Dark stretches, broken poles, flickering lamps, and exposed wiring.',
    color: 'border-sky-200 bg-sky-50/70 text-sky-800',
  },
  {
    name: 'Drainage Problem',
    desc: 'Clogged stormwater grates, waterlogging, and broken drain covers.',
    color: 'border-teal-200 bg-teal-50/70 text-teal-800',
  },
];

const WORKFLOW_STEPS = [
  {
    step: '01',
    title: 'Capture & Geo-Tag',
    desc: 'Upload a site photo and capture GPS coordinates or drop a pin on the OpenStreetMap ward view.',
    icon: Camera,
  },
  {
    step: '02',
    title: 'AI Triage & Deduplication',
    desc: 'FastAPI computer vision classifies the issue, checks nearby duplicates, and scores public-safety priority.',
    icon: Sparkles,
  },
  {
    step: '03',
    title: 'Municipal Action & Proof',
    desc: 'Authorities assign departments, update progress, and upload after-resolution photos for AI comparison.',
    icon: CheckCircle2,
  },
  {
    step: '04',
    title: 'Public Accountability',
    desc: 'Live database metrics feed Civic Governance Analytics across wards and historical administration periods.',
    icon: BarChart3,
  },
];

export default function LandingPage() {
  const [stats, setStats] = useState(null);

  useEffect(() => {
    api
      .analyticsOverview()
      .then((res) => setStats(res.summary))
      .catch(() => setStats(null));
  }, []);

  return (
    <div>
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-navy-900 text-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-24 lg:px-8">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-sky-400/30 bg-sky-500/10 px-3.5 py-1 text-xs font-semibold text-sky-300">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                AI-Powered Civic Intelligence &amp; Governance Transparency
              </div>
              <h1 className="mt-5 font-display text-4xl font-extrabold tracking-tight text-white sm:text-5xl lg:text-6xl">
                Change is just a <span className="text-civic-sky">Picture Away.</span>
              </h1>
              <p className="mt-6 max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg">
                CivicLens connects citizens and municipal engineers through real-time computer vision triage,
                geospatial complaint tracking, before-and-after verification, and politically neutral governance
                analytics across administration periods.
              </p>
              <div className="mt-8 flex flex-wrap gap-3.5">
                <Link
                  to="/citizen"
                  className="inline-flex items-center gap-2 rounded-xl bg-civic-sky px-6 py-3 text-sm font-semibold text-navy-900 shadow-sm transition hover:bg-sky-400"
                >
                  Report a Civic Issue
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/analytics"
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-600 bg-navy-800/80 px-6 py-3 text-sm font-semibold text-white transition hover:bg-navy-700"
                >
                  Explore Governance Analytics
                </Link>
                <Link
                  to="/track"
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-700 px-5 py-3 text-sm font-medium text-slate-200 hover:bg-navy-800"
                >
                  Track ID
                </Link>
              </div>
            </div>

            {/* Live Database Stats Panel */}
            <div className="lg:col-span-5">
              <div className="rounded-2xl border border-slate-700/80 bg-navy-800/70 p-6 shadow-xl">
                <div className="flex items-center justify-between border-b border-slate-700 pb-3">
                  <span className="text-xs font-semibold uppercase tracking-wider text-sky-300">
                    Live Database Snapshot
                  </span>
                  <span className="rounded-full bg-teal-500/20 px-2.5 py-0.5 text-[11px] font-medium text-teal-300">
                    Connected to API
                  </span>
                </div>
                <div className="mt-5 grid grid-cols-2 gap-4">
                  <div className="rounded-xl bg-navy-900/80 p-4">
                    <p className="text-xs text-slate-400">Complaints Received</p>
                    <p className="mt-1 font-display text-2xl font-bold text-white">
                      {stats ? stats.total_received : '—'}
                    </p>
                  </div>
                  <div className="rounded-xl bg-navy-900/80 p-4">
                    <p className="text-xs text-slate-400">Resolution Rate</p>
                    <p className="mt-1 font-display text-2xl font-bold text-emerald-400">
                      {stats ? `${stats.resolution_percentage}%` : '—'}
                    </p>
                  </div>
                  <div className="rounded-xl bg-navy-900/80 p-4">
                    <p className="text-xs text-slate-400">Pending Backlog</p>
                    <p className="mt-1 font-display text-2xl font-bold text-amber-400">
                      {stats ? stats.total_pending : '—'}
                    </p>
                  </div>
                  <div className="rounded-xl bg-navy-900/80 p-4">
                    <p className="text-xs text-slate-400">Avg Resolution Time</p>
                    <p className="mt-1 font-display text-2xl font-bold text-sky-300">
                      {stats?.avg_resolution_hours ? `${stats.avg_resolution_hours}h` : '—'}
                    </p>
                  </div>
                </div>
                {stats && (
                  <p className="mt-4 text-[11px] text-slate-400">
                    Includes {stats.live_records_count} live submission(s) and {stats.sample_records_count} clearly
                    labeled sample historical record(s).
                  </p>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Civic Issue Reporting Introduction */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">Issue Coverage</p>
          <h2 className="mt-2 font-display text-3xl font-bold text-navy-900">
            Four Core Urban Infrastructure Categories
          </h2>
          <p className="mt-3 text-slate-600">
            Upload a photograph from your phone or desktop. Our FastAPI computer vision pipeline predicts the issue
            category with a transparent confidence score, which you can confirm or adjust before submission.
          </p>
        </div>

        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {CATEGORIES.map((cat) => (
            <div key={cat.name} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <span className={`inline-block rounded-lg border px-2.5 py-1 text-xs font-semibold ${cat.color}`}>
                Supported AI Class
              </span>
              <h3 className="mt-4 font-display text-lg font-bold text-navy-900">{cat.name}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{cat.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How CivicLens Works */}
      <section className="border-y border-slate-200 bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <p className="text-xs font-semibold uppercase tracking-wider text-sky-700">End-to-End Workflow</p>
            <h2 className="mt-2 font-display text-3xl font-bold text-navy-900">How CivicLens Works</h2>
          </div>
          <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {WORKFLOW_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.step} className="rounded-2xl border border-slate-200 bg-slate-50 p-6">
                  <div className="flex items-center justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-900 text-white">
                      <Icon className="h-5 w-5 text-civic-sky" aria-hidden="true" />
                    </div>
                    <span className="font-mono text-sm font-bold text-slate-400">{item.step}</span>
                  </div>
                  <h3 className="mt-4 font-display text-lg font-bold text-navy-900">{item.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-600">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* AI-Powered Features */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">Real Backend Intelligence</p>
          <h2 className="mt-2 font-display text-3xl font-bold text-navy-900">
            Five Integrated AI Capabilities
          </h2>
          <p className="mt-3 text-slate-600">
            Every AI capability executes on the Python FastAPI backend with transparent model-status reporting—never
            mocked predictions or fabricated statistics.
          </p>
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <Camera className="h-6 w-6 text-sky-600" aria-hidden="true" />
            <h3 className="mt-3 font-display text-lg font-bold text-navy-900">1. Image Classification</h3>
            <p className="mt-2 text-sm text-slate-600">
              Supports custom YOLOv8 weights, Gemini/OpenAI Vision, or deterministic OpenCV visual feature analysis
              with honest confidence reporting.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <Layers className="h-6 w-6 text-teal-600" aria-hidden="true" />
            <h3 className="mt-3 font-display text-lg font-bold text-navy-900">2. Duplicate Detection</h3>
            <p className="mt-2 text-sm text-slate-600">
              Combines Haversine GPS proximity, category match, TF-IDF description similarity, and OpenCV image
              embeddings—requiring officer confirmation before merging.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <AlertTriangle className="h-6 w-6 text-amber-600" aria-hidden="true" />
            <h3 className="mt-3 font-display text-lg font-bold text-navy-900">3. Priority Recommendation</h3>
            <p className="mt-2 text-sm text-slate-600">
              Transparent rule-based 0–100 scoring using severity, public-safety keywords, nearby cluster density, and
              ward context.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <ShieldCheck className="h-6 w-6 text-emerald-600" aria-hidden="true" />
            <h3 className="mt-3 font-display text-lg font-bold text-navy-900">4. Resolution Verification</h3>
            <p className="mt-2 text-sm text-slate-600">
              Compares before-and-after site photographs using SSIM, histogram correlation, and edge-clutter delta,
              requiring human officer sign-off.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm md:col-span-2 lg:col-span-2">
            <Bot className="h-6 w-6 text-navy-700" aria-hidden="true" />
            <h3 className="mt-3 font-display text-lg font-bold text-navy-900">
              5. Grounded Civic Governance AI Assistant
            </h3>
            <p className="mt-2 text-sm text-slate-600">
              Retrieves live aggregated metrics directly from the database before invoking an LLM (or deterministic data
              summarizer) so answers about ward backlogs, recurring drainage hotspots, or resolution trends never invent
              statistics.
            </p>
          </div>
        </div>
      </section>

      {/* Governance Transparency Section */}
      <section className="border-t border-slate-200 bg-navy-50 py-16">
        <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 sm:px-6 lg:grid-cols-12 lg:px-8">
          <div className="lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full bg-white px-3 py-1 text-xs font-semibold text-navy-800 shadow-sm">
              <Scale className="h-3.5 w-3.5 text-teal-600" aria-hidden="true" />
              Politically Neutral Public Accountability
            </div>
            <h2 className="mt-4 font-display text-3xl font-bold text-navy-900">
              Compare Civic Performance Across Administration Periods
            </h2>
            <p className="mt-3 text-slate-600">
              CivicLens separates complaints <strong>received during</strong> a term from complaints{' '}
              <strong>resolved during</strong> that term—explicitly tracking carried-over issues across transitions
              without attributing blame or ranking political parties.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link
                to="/analytics"
                className="inline-flex items-center gap-2 rounded-xl bg-navy-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-navy-800"
              >
                Open Governance Analytics
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                to="/map"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-800 hover:bg-slate-50"
              >
                <MapPin className="h-4 w-4 text-sky-600" aria-hidden="true" />
                View Ward Issue Map
              </Link>
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:col-span-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <Activity className="h-5 w-5 text-sky-600" aria-hidden="true" />
              <h3 className="mt-3 font-display text-base font-bold text-navy-900">Mean &amp; Median SLA</h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">
                Tracks both average and median resolution hours so extreme outliers never distort ward performance.
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <Compass className="h-5 w-5 text-teal-600" aria-hidden="true" />
              <h3 className="mt-3 font-display text-base font-bold text-navy-900">Ward Hotspots</h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">
                Surfaces recurring drainage, pothole, waste, and lighting clusters across GeoJSON ward boundaries.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="flex flex-col items-start justify-between gap-6 rounded-2xl bg-navy-900 p-8 text-white sm:flex-row sm:items-center sm:p-10">
          <div>
            <h2 className="font-display text-2xl font-bold sm:text-3xl">Ready to test the full CivicLens workflow?</h2>
            <p className="mt-2 text-sm text-slate-300">
              Sign in as a Citizen, Municipal Authority, or Administrator using the live demo accounts or register your
              own account.
            </p>
          </div>
          <Link
            to="/login"
            className="shrink-0 rounded-xl bg-civic-sky px-6 py-3 text-sm font-semibold text-navy-900 hover:bg-sky-400"
          >
            Launch Portal
          </Link>
        </div>
      </section>
    </div>
  );
}

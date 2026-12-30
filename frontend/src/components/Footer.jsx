import { Link } from 'react-router-dom';
import { Building2 } from 'lucide-react';

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-navy-900 text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-8 md:grid-cols-4">
          <div className="md:col-span-2">
            <div className="flex items-center gap-2.5 text-white">
              <Building2 className="h-5 w-5 text-civic-sky" aria-hidden="true" />
              <span className="font-display text-lg font-bold">CivicLens</span>
            </div>
            <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-300">
              Change is just a Picture Away. An AI-assisted civic issue reporting and
              politically neutral governance transparency platform.
            </p>
          </div>
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Platform</h2>
            <ul className="mt-3 space-y-2 text-sm">
              <li>
                <Link to="/citizen" className="hover:text-white">
                  Report an Issue
                </Link>
              </li>
              <li>
                <Link to="/track" className="hover:text-white">
                  Track Complaint
                </Link>
              </li>
              <li>
                <Link to="/map" className="hover:text-white">
                  Interactive Map
                </Link>
              </li>
              <li>
                <Link to="/analytics" className="hover:text-white">
                  Governance Analytics
                </Link>
              </li>
            </ul>
          </div>
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Transparency Notice</h2>
            <p className="mt-3 text-xs leading-relaxed text-slate-400">
              Historical administration metrics distinguish complaints received vs. resolved per period, account for
              carried-over cases, and clearly label sample baseline records.
            </p>
          </div>
        </div>
        <div className="mt-10 flex flex-col items-center justify-between gap-2 border-t border-slate-800 pt-6 text-xs text-slate-400 sm:flex-row">
          <p>&copy; {new Date().getFullYear()} CivicLens Civic Intelligence Platform.</p>
          <p>Built with FastAPI, React, Leaflet, OpenStreetMap &amp; Supabase Architecture.</p>
        </div>
      </div>
    </footer>
  );
}

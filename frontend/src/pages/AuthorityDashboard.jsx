import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, ClipboardCheck, Filter, Layers, MapPin, Upload, X } from 'lucide-react';
import { api, resolveAssetUrl } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import CivicMap from '../components/CivicMap';
import { PriorityBadge, SampleDataBadge, StatusBadge } from '../components/StatusBadge';

const STATUSES = ['Submitted', 'Under Verification', 'Assigned', 'In Progress', 'Resolved', 'Rejected'];
const CATEGORIES = ['Pothole', 'Garbage Overflow', 'Damaged Streetlight', 'Drainage Problem', 'Other'];
const PRIORITIES = ['Low', 'Medium', 'High', 'Critical'];

export default function AuthorityDashboard() {
  const { user } = useAuth();
  const [complaints, setComplaints] = useState([]);
  const [wards, setWards] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [authDash, setAuthDash] = useState(null);
  const [selectedJurisdictionWard, setSelectedJurisdictionWard] = useState('');
  const [loading, setLoading] = useState(true);
  const [scopeToMyLocation, setScopeToMyLocation] = useState(user?.role === 'authority');

  const [filters, setFilters] = useState({ category: '', ward_id: '', priority: '', status: '', search: '' });
  const [selected, setSelected] = useState(null);
  const dialogRef = useRef(null);

  // Modal action states
  const [newStatus, setNewStatus] = useState('');
  const [statusNote, setStatusNote] = useState('');
  const [assignDeptId, setAssignDeptId] = useState('');
  const [assignNote, setAssignNote] = useState('');
  const [verificationResult, setVerificationResult] = useState(null);
  const [humanConfirmed, setHumanConfirmed] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);
  const [actionMsg, setActionMsg] = useState('');

  const loadAll = async () => {
    setLoading(true);
    try {
      const effectiveWard = selectedJurisdictionWard || filters.ward_id;
      const [cRes, refRes, aRes, dashRes] = await Promise.all([
        api.listComplaints({
          ...filters,
          ward_id: effectiveWard || '',
          my_location: user?.role === 'authority' ? true : undefined,
          limit: 150,
        }),
        api.referenceData(),
        api.analyticsOverview(),
        api.authorityDashboard(effectiveWard || undefined),
      ]);
      setComplaints(cRes.complaints || []);
      setWards(refRes.wards || []);
      setDepartments(refRes.departments || []);
      setAnalytics(aRes);
      setAuthDash(dashRes);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [filters.category, filters.ward_id, filters.priority, filters.status, selectedJurisdictionWard]);

  const openManageDialog = async (complaint) => {
    setActionMsg('');
    setVerificationResult(null);
    setHumanConfirmed(false);
    try {
      const detail = await api.getComplaint(complaint.id);
      setSelected(detail);
      setNewStatus(detail.status);
      setAssignDeptId(detail.assigned_department_id || departments[0]?.id || '');
      dialogRef.current?.showModal();
    } catch (err) {
      alert(err.message);
    }
  };

  const closeDialog = () => {
    dialogRef.current?.close();
    setSelected(null);
  };

  const handleStatusUpdate = async (e) => {
    e.preventDefault();
    if (!selected) return;
    setActionBusy(true);
    setActionMsg('');
    try {
      const updated = await api.updateStatus(selected.id, { status: newStatus, note: statusNote });
      setSelected(updated);
      setStatusNote('');
      setActionMsg(`Status updated to ${updated.status}.`);
      await loadAll();
    } catch (err) {
      setActionMsg(err.message);
    } finally {
      setActionBusy(false);
    }
  };

  const handleAssignDept = async (e) => {
    e.preventDefault();
    if (!selected || !assignDeptId) return;
    setActionBusy(true);
    setActionMsg('');
    try {
      const updated = await api.assignDepartment(selected.id, { department_id: assignDeptId, notes: assignNote });
      setSelected(updated);
      setAssignNote('');
      setActionMsg(`Assigned to ${updated.assigned_department_name}.`);
      await loadAll();
    } catch (err) {
      setActionMsg(err.message);
    } finally {
      setActionBusy(false);
    }
  };

  const handleConfirmDuplicate = async (dupId) => {
    if (!selected) return;
    setActionBusy(true);
    try {
      const updated = await api.confirmDuplicate(selected.id, { duplicate_of_id: dupId });
      setSelected(updated);
      setActionMsg(dupId ? 'Duplicate confirmed by officer.' : 'Duplicate flag cleared.');
      await loadAll();
    } catch (err) {
      setActionMsg(err.message);
    } finally {
      setActionBusy(false);
    }
  };

  const handleAfterImageUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file || !selected) return;
    setActionBusy(true);
    setActionMsg('');
    try {
      const res = await api.verifyResolution(selected.id, file);
      setVerificationResult(res);
      const updated = await api.getComplaint(selected.id);
      setSelected(updated);
      setActionMsg(`AI Verification Verdict: ${res.ai_verdict} (SSIM ${res.ssim_score}).`);
    } catch (err) {
      setActionMsg(err.message);
    } finally {
      setActionBusy(false);
    }
  };

  const handleConfirmResolution = async () => {
    if (!selected) return;
    const afterUrl = verificationResult?.after_image_url || selected.after_image_url;
    if (!afterUrl) {
      setActionMsg('Please upload an after-resolution photograph first.');
      return;
    }
    if (!humanConfirmed) {
      setActionMsg('Check the human officer confirmation box before closing.');
      return;
    }
    setActionBusy(true);
    try {
      const updated = await api.confirmResolution(selected.id, {
        after_image_url: afterUrl,
        human_confirmed: true,
        note: 'Verified with before/after photo comparison and officer sign-off.',
      });
      setSelected(updated);
      setActionMsg('Complaint marked as Resolved!');
      await loadAll();
    } catch (err) {
      setActionMsg(err.message);
    } finally {
      setActionBusy(false);
    }
  };

  const openCount = complaints.filter((c) => !['Resolved', 'Rejected'].includes(c.status)).length;
  const criticalCount = complaints.filter((c) => c.priority === 'Critical' && c.status !== 'Resolved').length;
  const allocatedWard = wards.find((w) => w.id === user?.ward_id);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900 sm:text-3xl">Municipal Authority Portal</h1>
          <p className="mt-1 text-sm text-slate-600">
            Verify complaints, assign municipal departments, upload resolution proof, and manage SLAs.
          </p>
        </div>

        {user?.role === 'authority' && (
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-2 shadow-sm">
            <span className="inline-flex items-center gap-1.5 px-2 text-xs font-semibold text-navy-900">
              <MapPin className="h-3.5 w-3.5 text-sky-600" aria-hidden="true" />
              {allocatedWard
                ? `Allocated: ${allocatedWard.ward_number} — ${allocatedWard.name}`
                : 'Allocated: Municipality-wide'}
            </span>
            <button
              type="button"
              onClick={() => setScopeToMyLocation(true)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                scopeToMyLocation ? 'bg-navy-900 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              My Location
            </button>
            <button
              type="button"
              onClick={() => setScopeToMyLocation(false)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                !scopeToMyLocation ? 'bg-navy-900 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              All Locations
            </button>
          </div>
        )}
      </div>

      {/* Operational KPIs & Department Stats */}
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Filtered Complaints</p>
          <p className="mt-2 font-display text-3xl font-bold text-navy-900">{complaints.length}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Active Open Queue</p>
          <p className="mt-2 font-display text-3xl font-bold text-amber-600">{openCount}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Critical Priority Open</p>
          <p className="mt-2 font-display text-3xl font-bold text-red-600">{criticalCount}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Overall Resolution Rate</p>
          <p className="mt-2 font-display text-3xl font-bold text-emerald-600">
            {analytics?.summary ? `${analytics.summary.resolution_percentage}%` : '—'}
          </p>
        </div>
      </div>

      {/* Your Jurisdiction Card (Strict Assigned Wards) */}
      {authDash?.jurisdiction && (
        <section className="mt-6 rounded-2xl border border-sky-200 bg-gradient-to-r from-navy-900 to-navy-800 p-5 text-white shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-sky-300">Your Jurisdiction</p>
              <h2 className="mt-1 font-display text-lg font-bold">{authDash.jurisdiction.municipality_name}</h2>
              <p className="mt-0.5 text-xs text-slate-300">
                {authDash.jurisdiction.designation} &bull; {authDash.jurisdiction.department_name}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setSelectedJurisdictionWard('')}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  !selectedJurisdictionWard ? 'bg-civic-sky text-navy-900' : 'bg-white/10 text-white hover:bg-white/20'
                }`}
              >
                All Assigned Wards ({authDash.jurisdiction.assigned_wards.length})
              </button>
              {authDash.jurisdiction.assigned_wards.map((w) => (
                <button
                  key={w.id}
                  type="button"
                  onClick={() => setSelectedJurisdictionWard(w.id)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                    selectedJurisdictionWard === w.id
                      ? 'bg-civic-sky text-navy-900'
                      : 'bg-white/10 text-white hover:bg-white/20'
                  }`}
                >
                  {w.ward_number}: {w.name}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
            <div className="rounded-xl bg-white/10 p-3">
              <p className="text-[10px] uppercase text-slate-300">Total</p>
              <p className="mt-0.5 font-display text-xl font-bold">{authDash.summary.total}</p>
            </div>
            <div className="rounded-xl bg-white/10 p-3">
              <p className="text-[10px] uppercase text-slate-300">Awaiting</p>
              <p className="mt-0.5 font-display text-xl font-bold text-sky-300">{authDash.summary.awaiting_verification}</p>
            </div>
            <div className="rounded-xl bg-white/10 p-3">
              <p className="text-[10px] uppercase text-slate-300">Verified</p>
              <p className="mt-0.5 font-display text-xl font-bold text-cyan-300">{authDash.summary.verified}</p>
            </div>
            <div className="rounded-xl bg-white/10 p-3">
              <p className="text-[10px] uppercase text-slate-300">Assigned</p>
              <p className="mt-0.5 font-display text-xl font-bold text-indigo-300">{authDash.summary.assigned}</p>
            </div>
            <div className="rounded-xl bg-white/10 p-3">
              <p className="text-[10px] uppercase text-slate-300">In Progress</p>
              <p className="mt-0.5 font-display text-xl font-bold text-amber-300">{authDash.summary.in_progress}</p>
            </div>
            <div className="rounded-xl bg-white/10 p-3">
              <p className="text-[10px] uppercase text-slate-300">Resolved</p>
              <p className="mt-0.5 font-display text-xl font-bold text-emerald-300">{authDash.summary.resolved}</p>
            </div>
            <div className="rounded-xl bg-red-500/20 p-3 border border-red-400/30">
              <p className="text-[10px] uppercase text-red-200">Overdue</p>
              <p className="mt-0.5 font-display text-xl font-bold text-red-300">{authDash.summary.overdue}</p>
            </div>
          </div>
        </section>
      )}

      {/* Department-level Workload Summary */}
      {analytics?.department_statistics && (
        <section className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {analytics.department_statistics.map((d) => (
            <div key={d.department_name} className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs shadow-sm">
              <p className="truncate font-semibold text-navy-900">{d.department_name}</p>
              <div className="mt-2 flex items-center justify-between text-slate-600">
                <span>Total: {d.total}</span>
                <span className="text-emerald-700">Res: {d.resolved}</span>
                <span className="text-amber-700">Open: {d.pending}</span>
              </div>
            </div>
          ))}
        </section>
      )}

      {/* Filters */}
      <search className="mt-6 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600">
            <Filter className="h-4 w-4" aria-hidden="true" />
            Filters:
          </span>
          <select
            aria-label="Filter by category"
            value={filters.category}
            onChange={(e) => setFilters({ ...filters, category: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
          >
            <option value="">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by ward"
            value={filters.ward_id}
            onChange={(e) => setFilters({ ...filters, ward_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
          >
            <option value="">All Wards</option>
            {wards.map((w) => (
              <option key={w.id} value={w.id}>
                {w.ward_number} — {w.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by priority"
            value={filters.priority}
            onChange={(e) => setFilters({ ...filters, priority: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
          >
            <option value="">All Priorities</option>
            {PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by status"
            value={filters.status}
            onChange={(e) => setFilters({ ...filters, status: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
          >
            <option value="">All Statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <input
            type="search"
            aria-label="Search tracking ID or description"
            value={filters.search}
            onChange={(e) => setFilters({ ...filters, search: e.target.value })}
            onKeyDown={(e) => e.key === 'Enter' && loadAll()}
            placeholder="Search ID or keyword..."
            className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          />
          <button
            type="button"
            onClick={loadAll}
            className="rounded-lg bg-navy-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-navy-800"
          >
            Apply
          </button>
        </div>
      </search>

      {/* Interactive Map View */}
      <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-navy-900">
            <MapPin className="h-5 w-5 text-sky-600" aria-hidden="true" />
            Municipal Complaint Map
            {authDash?.jurisdiction?.municipality_name && (
              <span className="text-sm font-normal text-slate-500">
                — {authDash.jurisdiction.municipality_name}
              </span>
            )}
          </h2>
          <span className="text-xs text-slate-500">Click any marker to manage complaint</span>
        </div>
        {(() => {
          const validComplaints = complaints.filter((c) => Number.isFinite(c.latitude) && Number.isFinite(c.longitude));
          const assignedWardIds = new Set((authDash?.jurisdiction?.assigned_wards || []).map((w) => w.id));
          const jurisdictionWards = assignedWardIds.size > 0
            ? wards.filter((w) => assignedWardIds.has(w.id))
            : [];

          let mapCenter = [17.4508, 78.6815];
          if (validComplaints.length > 0) {
            const avgLat = validComplaints.reduce((s, c) => s + c.latitude, 0) / validComplaints.length;
            const avgLng = validComplaints.reduce((s, c) => s + c.longitude, 0) / validComplaints.length;
            mapCenter = [avgLat, avgLng];
          } else if (jurisdictionWards.length > 0) {
            mapCenter = [jurisdictionWards[0].center_lat, jurisdictionWards[0].center_lng];
          }

          return (
            <CivicMap
              complaints={validComplaints}
              wards={jurisdictionWards}
              center={mapCenter}
              zoom={validComplaints.length > 0 ? 14 : 13}
              height="340px"
              onSelectComplaint={(c) => openManageDialog(c)}
            />
          );
        })()}
      </div>

      {/* Complaint Management Table */}
      <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
            <caption className="px-6 py-4 text-left font-display text-lg font-bold text-navy-900">
              Assigned &amp; Reported Municipal Complaints
            </caption>
            <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <tr>
                <th scope="col" className="px-4 py-3">Tracking ID</th>
                <th scope="col" className="px-4 py-3">Category &amp; Ward</th>
                <th scope="col" className="px-4 py-3">Priority</th>
                <th scope="col" className="px-4 py-3">Status</th>
                <th scope="col" className="px-4 py-3">Department</th>
                <th scope="col" className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    Loading municipal queue...
                  </td>
                </tr>
              ) : complaints.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                    No complaints match the current filters.
                  </td>
                </tr>
              ) : (
                complaints.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs font-bold text-navy-900">
                      <div>{c.tracking_id}</div>
                      <SampleDataBadge isSample={c.is_sample_data} />
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{c.category}</p>
                      <p className="text-xs text-slate-500">{c.ward_name || 'Civic Ward'}</p>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <PriorityBadge priority={c.priority} score={c.priority_score} />
                        {c.report_count > 1 && (
                          <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-800">
                            {c.report_count} Reports
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={c.status} />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {c.assigned_department_name || <span className="text-slate-400">Unassigned</span>}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => openManageDialog(c)}
                          className="rounded-lg bg-navy-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-800"
                        >
                          Manage
                        </button>
                        <Link
                          to={`/complaints/${c.id}`}
                          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          View
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Native Accessible Modal Dialog for Complaint Management */}
      <dialog
        ref={dialogRef}
        aria-labelledby="manage-dialog-title"
        closedby="any"
        className="w-full max-w-3xl rounded-2xl border border-slate-200 bg-white p-0 shadow-2xl"
      >
        {selected && (
          <div className="max-h-[88vh] overflow-y-auto p-6">
            <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-bold text-navy-900">{selected.tracking_id}</span>
                  <StatusBadge status={selected.status} />
                  <PriorityBadge priority={selected.priority} score={selected.priority_score} />
                </div>
                <h1 id="manage-dialog-title" className="mt-1 font-display text-xl font-bold text-navy-900">
                  {selected.category} — {selected.ward_name || 'Civic Ward'}
                </h1>
              </div>
              <button
                type="button"
                onClick={closeDialog}
                aria-label="Close management dialog"
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {actionMsg && (
              <div role="status" className="mt-4 rounded-xl border border-sky-200 bg-sky-50 p-3 text-xs font-medium text-navy-900">
                {actionMsg}
              </div>
            )}

            <p className="mt-4 rounded-xl bg-slate-50 p-3.5 text-sm text-slate-700">{selected.description}</p>

            {/* Potential Duplicate Review */}
            {selected.duplicate_reference && (
              <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 font-semibold text-amber-900">
                    <Layers className="h-4 w-4" aria-hidden="true" />
                    Flagged Duplicate Candidate: {selected.duplicate_reference.tracking_id} (
                    {selected.duplicate_reference.status})
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={() => handleConfirmDuplicate(selected.duplicate_reference.id)}
                      className="rounded-lg bg-amber-700 px-2.5 py-1 font-semibold text-white hover:bg-amber-800"
                    >
                      Confirm Duplicate
                    </button>
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={() => handleConfirmDuplicate(null)}
                      className="rounded-lg border border-amber-300 bg-white px-2.5 py-1 font-semibold text-amber-900"
                    >
                      Not Duplicate
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* Status & Department Assignment */}
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <form onSubmit={handleStatusUpdate} className="rounded-xl border border-slate-200 p-4 space-y-3">
                <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">Update Status</h2>
                <select
                  aria-label="New complaint status"
                  value={newStatus}
                  onChange={(e) => setNewStatus(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
                >
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  value={statusNote}
                  onChange={(e) => setStatusNote(e.target.value)}
                  placeholder="Progress note for audit timeline..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
                <button
                  type="submit"
                  disabled={actionBusy}
                  className="w-full rounded-lg bg-navy-900 py-2 text-xs font-semibold text-white hover:bg-navy-800"
                >
                  Save Status Update
                </button>
              </form>

              <form onSubmit={handleAssignDept} className="rounded-xl border border-slate-200 p-4 space-y-3">
                <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500">Assign Department</h2>
                <select
                  aria-label="Assign municipal department"
                  value={assignDeptId}
                  onChange={(e) => setAssignDeptId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
                >
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} (SLA {d.sla_hours}h)
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  value={assignNote}
                  onChange={(e) => setAssignNote(e.target.value)}
                  placeholder="Dispatch instructions..."
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
                <button
                  type="submit"
                  disabled={actionBusy}
                  className="w-full rounded-lg border border-navy-900 bg-white py-2 text-xs font-semibold text-navy-900 hover:bg-navy-50"
                >
                  Assign Department
                </button>
              </form>
            </div>

            {/* AI Resolution Verification (Before / After Comparison) */}
            <div className="mt-5 rounded-xl border border-slate-200 p-4">
              <h2 className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
                <ClipboardCheck className="h-4 w-4 text-teal-600" aria-hidden="true" />
                Resolution Photograph &amp; AI Verification
              </h2>
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                <div>
                  <p className="mb-1 text-[11px] font-semibold text-slate-500">Before Image</p>
                  {selected.before_image_url ? (
                    <img
                      src={resolveAssetUrl(selected.before_image_url)}
                      alt="Before resolution"
                      className="h-36 w-full rounded-lg border border-slate-200 object-cover"
                    />
                  ) : (
                    <div className="flex h-36 items-center justify-center rounded-lg border border-dashed border-slate-300 text-xs text-slate-400">
                      No before-image
                    </div>
                  )}
                </div>
                <div>
                  <p className="mb-1 text-[11px] font-semibold text-slate-500">After Image</p>
                  {selected.after_image_url ? (
                    <img
                      src={resolveAssetUrl(selected.after_image_url)}
                      alt="After resolution"
                      className="h-36 w-full rounded-lg border border-slate-200 object-cover"
                    />
                  ) : (
                    <div className="flex h-36 items-center justify-center rounded-lg border border-dashed border-slate-300 text-xs text-slate-400">
                      Upload resolution photo below
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-sky-300 bg-sky-50 px-3.5 py-2 text-xs font-semibold text-sky-900 hover:bg-sky-100">
                  <Upload className="h-4 w-4" aria-hidden="true" />
                  Upload After-Resolution Photo (Run AI Comparison)
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={handleAfterImageUpload}
                    className="sr-only"
                  />
                </label>

                {(verificationResult || selected.after_image_url) && (
                  <div className="flex flex-wrap items-center gap-3">
                    <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700">
                      <input
                        type="checkbox"
                        checked={humanConfirmed}
                        onChange={(e) => setHumanConfirmed(e.target.checked)}
                      />
                      Officer confirms issue is resolved on site
                    </label>
                    <button
                      type="button"
                      disabled={actionBusy || !humanConfirmed}
                      onClick={handleConfirmResolution}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                      Confirm &amp; Close Resolved
                    </button>
                  </div>
                )}
              </div>

              {(verificationResult || selected.verifications?.[0]) && (
                <div className="mt-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
                  <strong>AI Verdict:</strong>{' '}
                  {verificationResult?.ai_verdict || selected.verifications[0].ai_verdict} &bull;{' '}
                  <strong>SSIM:</strong> {verificationResult?.ssim_score ?? selected.verifications[0].ssim_score} &bull;{' '}
                  <strong>Change:</strong>{' '}
                  {verificationResult?.visual_change_score ?? selected.verifications[0].visual_change_score}
                  <p className="mt-1 text-slate-600">
                    {verificationResult?.ai_notes || selected.verifications[0].ai_notes}
                  </p>
                </div>
              )}
            </div>
          </div>
        )}
      </dialog>
    </div>
  );
}

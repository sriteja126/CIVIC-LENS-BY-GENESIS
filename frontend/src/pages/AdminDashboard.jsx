import { useEffect, useState } from 'react';
import {
  Activity,
  Building,
  CalendarClock,
  CheckCircle2,
  FolderPlus,
  Search,
  ShieldCheck,
  UserPlus,
  Users,
  XCircle,
} from 'lucide-react';
import { api } from '../lib/api';
import { validateIndianPhone } from '../lib/phone';

export default function AdminDashboard() {
  const [users, setUsers] = useState([]);
  const [tgData, setTgData] = useState({ districts: [], mandals_by_district: {} });
  const [refData, setRefData] = useState({
    municipalities: [],
    wards: [],
    departments: [],
    categories: [],
    administration_periods: [],
  });
  const [logs, setLogs] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  // User search & filter
  const [userFilters, setUserFilters] = useState({
    search: '',
    role: '',
    status: '',
    municipality_id: '',
    ward_id: '',
  });

  // Authority Registration Form
  const [authForm, setAuthForm] = useState({
    full_name: '',
    phone: '',
    email: '',
    password: '',
    employee_id: '',
    assigned_district: 'Medchal-Malkajgiri',
    assigned_mandal: 'Ghatkesar',
    municipality_id: '',
    ward_ids: [],
    department_id: '',
    designation: 'Municipal Engineer',
    allow_shared_wards: false,
    approve_immediately: true,
  });

  // Deactivation Modal / Confirm state
  const [deactivateTarget, setDeactivateTarget] = useState(null);
  const [deactivateReason, setDeactivateReason] = useState('');

  // Other entity forms
  const [deptForm, setDeptForm] = useState({ name: '', code: '', sla_hours: 48, description: '' });
  const [catForm, setCatForm] = useState({ name: '', slug: '', base_severity_score: 60, default_department_code: 'ROADS' });
  const [periodForm, setPeriodForm] = useState({
    label: '',
    term_name: '',
    start_date: '',
    end_date: '',
    is_current: false,
    data_completeness_note: 'Verified municipal record',
  });

  const loadAdminData = async (filtersOverride) => {
    const f = filtersOverride || userFilters;
    const [uRes, rRes, lRes, aRes, tRes] = await Promise.all([
      api.adminUsers(f),
      api.referenceData(),
      api.adminActivityLogs(),
      api.analyticsOverview(),
      api.telanganaDistricts(),
    ]);
    setUsers(uRes.users || []);
    setRefData(rRes);
    setLogs(lRes.logs || []);
    setAnalytics(aRes);
    setTgData(tRes || { districts: [], mandals_by_district: {} });
    if (!authForm.municipality_id && rRes.municipalities?.length) {
      setAuthForm((prev) => ({
        ...prev,
        municipality_id: rRes.municipalities[0].id,
        department_id: prev.department_id || rRes.departments?.[0]?.id || '',
      }));
    }
  };

  useEffect(() => {
    loadAdminData().catch((err) => setError(err.message));
  }, []);

  const handleFilterUsers = async (e) => {
    e?.preventDefault();
    setError('');
    try {
      const res = await api.adminUsers(userFilters);
      setUsers(res.users || []);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleStatusAction = async (targetUser, action, reason = '') => {
    setMessage('');
    setError('');
    try {
      await api.adminUpdateUserStatus(targetUser.id, { action, reason });
      setMessage(`Account ${targetUser.phone} ${action === 'deactivate' ? 'deactivated' : action === 'approve' ? 'approved & activated' : 'reactivated'}.`);
      setDeactivateTarget(null);
      setDeactivateReason('');
      await loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleUserWardChange = async (targetUser, wardId) => {
    setMessage('');
    setError('');
    try {
      if (targetUser.role === 'authority' && wardId) {
        const w = refData.wards.find((item) => item.id === wardId);
        await api.adminUpdateAuthorityJurisdiction(targetUser.id, {
          municipality_id: w.municipality_id,
          ward_ids: [wardId],
          department_id: targetUser.department_id || null,
          designation: targetUser.designation || null,
          allow_shared_wards: true,
        });
      } else {
        await api.adminUpdateUser(targetUser.id, { ward_id: wardId });
      }
      setMessage(`Updated allocated location for ${targetUser.full_name}.`);
      await loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRegisterAuthority = async (e) => {
    e.preventDefault();
    setMessage('');
    setError('');
    const phoneCheck = validateIndianPhone(authForm.phone);
    if (!phoneCheck.valid) {
      setError(phoneCheck.error);
      return;
    }
    if (!authForm.assigned_district || !authForm.assigned_mandal) {
      setError('Please select both a Telangana District and a Mandal.');
      return;
    }
    try {
      await api.adminRegisterAuthority({
        full_name: authForm.full_name,
        phone: phoneCheck.normalized,
        email: authForm.email.trim() || null,
        password: authForm.password,
        employee_id: authForm.employee_id.trim() || null,
        assigned_district: authForm.assigned_district,
        assigned_mandal: authForm.assigned_mandal,
        municipality_id: authForm.municipality_id || null,
        ward_ids: authForm.ward_ids,
        department_id: authForm.department_id || null,
        designation: authForm.designation,
        allow_shared_wards: authForm.allow_shared_wards,
        approve_immediately: authForm.approve_immediately,
      });
      setMessage(
        `Registered municipal officer ${authForm.full_name} for ${authForm.assigned_mandal} Mandal, ${authForm.assigned_district}.`
      );
      setAuthForm((prev) => ({
        ...prev,
        full_name: '',
        phone: '',
        email: '',
        password: '',
        employee_id: '',
        ward_ids: [],
        allow_shared_wards: false,
      }));
      await loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  const toggleWardSelection = (wardId) => {
    setAuthForm((prev) => {
      const exists = prev.ward_ids.includes(wardId);
      return {
        ...prev,
        ward_ids: exists ? prev.ward_ids.filter((id) => id !== wardId) : [...prev.ward_ids, wardId],
      };
    });
  };

  const muniWards = (refData.wards || []).filter((w) => w.municipality_id === authForm.municipality_id);

  const handleCreateDept = async (e) => {
    e.preventDefault();
    try {
      await api.adminCreateDepartment({ ...deptForm, sla_hours: Number(deptForm.sla_hours) });
      setDeptForm({ name: '', code: '', sla_hours: 48, description: '' });
      setMessage('Department created.');
      await loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreateCategory = async (e) => {
    e.preventDefault();
    try {
      await api.adminCreateCategory({ ...catForm, base_severity_score: Number(catForm.base_severity_score) });
      setCatForm({ name: '', slug: '', base_severity_score: 60, default_department_code: 'ROADS' });
      setMessage('Issue category created.');
      await loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreatePeriod = async (e) => {
    e.preventDefault();
    try {
      await api.adminCreatePeriod({ ...periodForm, end_date: periodForm.end_date || null });
      setPeriodForm({
        label: '',
        term_name: '',
        start_date: '',
        end_date: '',
        is_current: false,
        data_completeness_note: 'Verified municipal record',
      });
      setMessage('Administration period added.');
      await loadAdminData();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div>
        <h1 className="font-display text-2xl font-bold text-navy-900 sm:text-3xl">
          System Administrator Console
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage citizen &amp; authority accounts, phone-based activation/deactivation, jurisdiction assignments, and
          security audit logs.
        </p>
      </div>

      {message && (
        <div role="status" className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm font-medium text-emerald-900">
          {message}
        </div>
      )}
      {error && (
        <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm font-medium text-red-700">
          {error}
        </div>
      )}

      {/* Overview Stats */}
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase text-slate-500">Users Shown</p>
          <p className="mt-2 font-display text-3xl font-bold text-navy-900">{users.length}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase text-slate-500">Municipalities / Wards</p>
          <p className="mt-2 font-display text-3xl font-bold text-sky-600">
            {refData.municipalities.length} / {refData.wards.length}
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase text-slate-500">Departments</p>
          <p className="mt-2 font-display text-3xl font-bold text-teal-600">{refData.departments.length}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase text-slate-500">Total Complaints</p>
          <p className="mt-2 font-display text-3xl font-bold text-navy-900">
            {analytics?.summary?.total_received ?? '—'}
          </p>
        </div>
      </div>

      {/* Register Municipal Authority Panel */}
      <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
          <UserPlus className="h-5 w-5 text-teal-600" aria-hidden="true" />
          <h2 className="font-display text-lg font-bold text-navy-900">
            Register Municipal Authority &amp; Assign Ward Jurisdiction
          </h2>
        </div>

        <form onSubmit={handleRegisterAuthority} autoComplete="off" className="mt-4 grid gap-4 md:grid-cols-3">
          <div>
            <label htmlFor="admin-reg-name" className="block text-xs font-semibold text-slate-700">Full Name *</label>
            <input
              id="admin-reg-name"
              name="officer_full_name"
              autoComplete="off"
              required
              value={authForm.full_name}
              onChange={(e) => setAuthForm({ ...authForm, full_name: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              placeholder="Officer Full Name"
            />
          </div>
          <div>
            <label htmlFor="admin-reg-phone" className="block text-xs font-semibold text-slate-700">Official Mobile Number *</label>
            <input
              id="admin-reg-phone"
              name="officer_mobile"
              autoComplete="off"
              required
              type="tel"
              value={authForm.phone}
              onChange={(e) => setAuthForm({ ...authForm, phone: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              placeholder="+91 9876500001"
            />
          </div>
          <div>
            <label htmlFor="admin-reg-email" className="block text-xs font-semibold text-slate-700">Email (optional)</label>
            <input
              id="admin-reg-email"
              name="officer_email"
              autoComplete="off"
              type="email"
              value={authForm.email}
              onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              placeholder="officer@municipality.gov"
            />
          </div>

          <div>
            <label htmlFor="admin-reg-password" className="block text-xs font-semibold text-slate-700">Temporary Password *</label>
            <input
              id="admin-reg-password"
              name="officer_temp_password"
              autoComplete="new-password"
              required
              type="password"
              minLength={6}
              value={authForm.password}
              onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              placeholder="Min 6 characters"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Department</label>
            <select
              value={authForm.department_id}
              onChange={(e) => setAuthForm({ ...authForm, department_id: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
            >
              <option value="">Select Department</option>
              {refData.departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Designation</label>
            <input
              value={authForm.designation}
              onChange={(e) => setAuthForm({ ...authForm, designation: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              placeholder="Assistant Executive Engineer"
            />
          </div>

          <div className="md:col-span-3 grid gap-4 rounded-xl border border-sky-200 bg-sky-50/50 p-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-800">
                Step 1: Select Telangana District *
              </label>
              <select
                required
                value={authForm.assigned_district}
                onChange={(e) => {
                  const dist = e.target.value;
                  const firstMandal = tgData.mandals_by_district?.[dist]?.[0] || '';
                  setAuthForm({
                    ...authForm,
                    assigned_district: dist,
                    assigned_mandal: firstMandal,
                  });
                }}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
              >
                <option value="">Select District</option>
                {(tgData.districts || []).map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-800">
                Step 2: Select Mandal (under {authForm.assigned_district || 'District'}) *
              </label>
              <select
                required
                disabled={!authForm.assigned_district}
                value={authForm.assigned_mandal}
                onChange={(e) => setAuthForm({ ...authForm, assigned_mandal: e.target.value })}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium disabled:opacity-60"
              >
                <option value="">Select Mandal</option>
                {(tgData.mandals_by_district?.[authForm.assigned_district] || []).map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-5 md:col-span-3 text-xs">
            <label className="flex items-center gap-2 text-slate-700">
              <input
                type="checkbox"
                checked={authForm.allow_shared_wards}
                onChange={(e) => setAuthForm({ ...authForm, allow_shared_wards: e.target.checked })}
              />
              Allow shared ward responsibility (overlapping ownership)
            </label>
            <label className="flex items-center gap-2 text-slate-700">
              <input
                type="checkbox"
                checked={authForm.approve_immediately}
                onChange={(e) => setAuthForm({ ...authForm, approve_immediately: e.target.checked })}
              />
              Approve account immediately (OTP verification still required)
            </label>
            <button
              type="submit"
              className="ml-auto rounded-xl bg-navy-900 px-5 py-2 text-xs font-semibold text-white hover:bg-navy-800"
            >
              Register Authority Officer
            </button>
          </div>
        </form>
      </section>

      {/* User Search, Filter & Activation / Deactivation Table */}
      <section className="mt-8 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-sky-600" aria-hidden="true" />
            <h2 className="font-display text-lg font-bold text-navy-900">
              User Management (Activate / Deactivate by Phone)
            </h2>
          </div>

          <form onSubmit={handleFilterUsers} className="flex flex-wrap items-center gap-2 text-xs">
            <input
              type="search"
              placeholder="Search phone, name, or email..."
              value={userFilters.search}
              onChange={(e) => setUserFilters({ ...userFilters, search: e.target.value })}
              className="rounded-lg border border-slate-300 px-3 py-1.5"
            />
            <select
              value={userFilters.role}
              onChange={(e) => setUserFilters({ ...userFilters, role: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5"
            >
              <option value="">All Roles</option>
              <option value="citizen">Citizen</option>
              <option value="authority">Authority</option>
              <option value="admin">Admin</option>
            </select>
            <select
              value={userFilters.status}
              onChange={(e) => setUserFilters({ ...userFilters, status: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5"
            >
              <option value="">All Statuses</option>
              <option value="active">Active</option>
              <option value="pending_approval">Pending Approval</option>
              <option value="deactivated">Deactivated</option>
            </select>
            <button
              type="submit"
              className="inline-flex items-center gap-1 rounded-lg bg-navy-900 px-3 py-1.5 font-semibold text-white"
            >
              <Search className="h-3.5 w-3.5" /> Filter
            </button>
          </form>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <caption className="sr-only">Users table with role, jurisdiction, OTP verification, and status actions</caption>
            <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">User &amp; Phone</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Assigned Jurisdiction</th>
                <th className="px-4 py-3">Verification &amp; Status</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900">{u.full_name}</p>
                    <p className="font-mono text-[11px] text-slate-700">{u.phone}</p>
                    {u.email && <p className="text-[11px] text-slate-400">{u.email}</p>}
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold uppercase text-navy-900">
                      {u.role}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {u.role === 'authority' ? (
                      <div className="space-y-1">
                        {u.assigned_mandal ? (
                          <p className="font-semibold text-navy-900">
                            {u.assigned_mandal} Mandal, {u.assigned_district}
                          </p>
                        ) : (
                          <p className="font-medium text-slate-700">{u.municipality_name || 'Unassigned'}</p>
                        )}
                        <div className="flex flex-wrap gap-1">
                          {(u.assigned_wards || []).map((w) => (
                            <span key={w.id} className="rounded border border-sky-200 bg-sky-50 px-1.5 py-0.5 text-[10px] font-medium text-sky-900">
                              {w.ward_number}: {w.name}
                            </span>
                          ))}
                        </div>
                        <select
                          aria-label={`Quick assign ward for ${u.full_name}`}
                          value={u.ward_id || ''}
                          onChange={(e) => handleUserWardChange(u, e.target.value)}
                          className="mt-1 rounded border border-slate-300 bg-white px-2 py-1 text-[11px]"
                        >
                          <option value="">Quick-set primary ward...</option>
                          {refData.wards.map((w) => (
                            <option key={w.id} value={w.id}>
                              {w.ward_number} — {w.name}
                            </option>
                          ))}
                        </select>
                      </div>
                    ) : (
                      <span className="text-slate-600">{u.ward_name || '—'}</span>
                    )}
                  </td>
                  <td className="px-4 py-3 space-y-1">
                    <div>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold capitalize ${
                          u.account_status === 'active'
                            ? 'bg-emerald-50 text-emerald-700'
                            : u.account_status === 'pending_approval'
                              ? 'bg-amber-50 text-amber-800'
                              : 'bg-rose-50 text-rose-700'
                        }`}
                      >
                        {u.account_status?.replace('_', ' ')}
                      </span>
                    </div>
                    <div className="text-[10px] text-slate-500">
                      OTP: <strong>{u.phone_verified ? 'Verified' : 'Pending'}</strong>
                    </div>
                    {u.deactivation_reason && (
                      <p className="max-w-[180px] text-[10px] text-rose-700">Reason: {u.deactivation_reason}</p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1.5">
                      {u.account_status === 'pending_approval' && (
                        <button
                          type="button"
                          onClick={() => handleStatusAction(u, 'approve')}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 font-semibold text-white hover:bg-emerald-700"
                        >
                          <CheckCircle2 className="h-3 w-3" /> Approve
                        </button>
                      )}
                      {u.account_status !== 'deactivated' ? (
                        <button
                          type="button"
                          onClick={() => {
                            setDeactivateTarget(u);
                            setDeactivateReason('');
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 font-semibold text-rose-700 hover:bg-rose-100"
                        >
                          <XCircle className="h-3 w-3" /> Deactivate
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={() => handleStatusAction(u, 'activate')}
                          className="inline-flex items-center gap-1 rounded-lg bg-navy-900 px-2.5 py-1 font-semibold text-white hover:bg-navy-800"
                        >
                          <CheckCircle2 className="h-3 w-3" /> Reactivate
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Deactivation Reason Confirmation Box */}
      {deactivateTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <h3 className="font-display text-lg font-bold text-navy-900">
              Confirm Account Deactivation
            </h3>
            <p className="mt-1 text-xs text-slate-600">
              Deactivating <strong>{deactivateTarget.full_name}</strong> ({deactivateTarget.phone}) will immediately
              revoke all active sessions. Historical complaints are preserved.
            </p>
            <textarea
              rows={3}
              required
              value={deactivateReason}
              onChange={(e) => setDeactivateReason(e.target.value)}
              placeholder="Enter mandatory deactivation reason for audit log..."
              className="mt-3 w-full rounded-xl border border-slate-300 p-3 text-xs"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeactivateTarget(null)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!deactivateReason.trim()}
                onClick={() => handleStatusAction(deactivateTarget, 'deactivate', deactivateReason.trim())}
                className="rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
              >
                Deactivate Account
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Departments, Categories & Administration Periods */}
      <div className="mt-8 grid gap-6 lg:grid-cols-3">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2">
            <Building className="h-5 w-5 text-navy-700" aria-hidden="true" />
            <h2 className="font-display text-base font-bold text-navy-900">Departments</h2>
          </div>
          <ul className="mt-3 space-y-2 text-xs">
            {refData.departments.map((d) => (
              <li key={d.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                <span className="font-semibold text-slate-800">{d.name}</span>
                <span className="font-mono text-slate-500">{d.code}</span>
              </li>
            ))}
          </ul>
          <form onSubmit={handleCreateDept} className="mt-4 space-y-2.5 border-t border-slate-100 pt-4 text-xs">
            <input
              required
              placeholder="Department Name"
              value={deptForm.name}
              onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                placeholder="Code"
                value={deptForm.code}
                onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2"
              />
              <input
                type="number"
                required
                placeholder="SLA Hours"
                value={deptForm.sla_hours}
                onChange={(e) => setDeptForm({ ...deptForm, sla_hours: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2"
              />
            </div>
            <button type="submit" className="w-full rounded-lg bg-navy-900 py-2 font-semibold text-white">
              Add Department
            </button>
          </form>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2">
            <FolderPlus className="h-5 w-5 text-teal-600" aria-hidden="true" />
            <h2 className="font-display text-base font-bold text-navy-900">Issue Categories</h2>
          </div>
          <ul className="mt-3 space-y-2 text-xs">
            {refData.categories.map((c) => (
              <li key={c.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                <span className="font-semibold text-slate-800">{c.name}</span>
                <span className="text-slate-500">Severity {c.base_severity_score}</span>
              </li>
            ))}
          </ul>
          <form onSubmit={handleCreateCategory} className="mt-4 space-y-2.5 border-t border-slate-100 pt-4 text-xs">
            <input
              required
              placeholder="Category Name"
              value={catForm.name}
              onChange={(e) => setCatForm({ ...catForm, name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                placeholder="Slug"
                value={catForm.slug}
                onChange={(e) => setCatForm({ ...catForm, slug: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2"
              />
              <input
                type="number"
                required
                placeholder="Base Severity"
                value={catForm.base_severity_score}
                onChange={(e) => setCatForm({ ...catForm, base_severity_score: e.target.value })}
                className="rounded-lg border border-slate-300 px-3 py-2"
              />
            </div>
            <button type="submit" className="w-full rounded-lg bg-navy-900 py-2 font-semibold text-white">
              Add Category
            </button>
          </form>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2">
            <CalendarClock className="h-5 w-5 text-sky-600" aria-hidden="true" />
            <h2 className="font-display text-base font-bold text-navy-900">Administration Periods</h2>
          </div>
          <ul className="mt-3 space-y-2 text-xs">
            {refData.administration_periods.map((p) => (
              <li key={p.id} className="rounded-lg bg-slate-50 px-3 py-2">
                <div className="flex items-center justify-between font-semibold text-slate-800">
                  <span>{p.label}</span>
                  {p.is_current && <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] text-emerald-700">Active</span>}
                </div>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {p.start_date} &rarr; {p.end_date || 'Present'}
                </p>
              </li>
            ))}
          </ul>
          <form onSubmit={handleCreatePeriod} className="mt-4 space-y-2.5 border-t border-slate-100 pt-4 text-xs">
            <input
              required
              placeholder="Period Label"
              value={periodForm.label}
              onChange={(e) => setPeriodForm({ ...periodForm, label: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2"
            />
            <input
              required
              placeholder="Neutral Term Name"
              value={periodForm.term_name}
              onChange={(e) => setPeriodForm({ ...periodForm, term_name: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="date"
                required
                value={periodForm.start_date}
                onChange={(e) => setPeriodForm({ ...periodForm, start_date: e.target.value })}
                className="rounded-lg border border-slate-300 px-2.5 py-2"
              />
              <input
                type="date"
                value={periodForm.end_date}
                onChange={(e) => setPeriodForm({ ...periodForm, end_date: e.target.value })}
                className="rounded-lg border border-slate-300 px-2.5 py-2"
              />
            </div>
            <button type="submit" className="w-full rounded-lg bg-navy-900 py-2 font-semibold text-white">
              Add Administration Period
            </button>
          </form>
        </section>
      </div>

      {/* Security & Activity Audit Log */}
      <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2">
          <Activity className="h-5 w-5 text-navy-700" aria-hidden="true" />
          <h2 className="font-display text-lg font-bold text-navy-900">Security &amp; Activity Audit Log</h2>
        </div>
        <div className="mt-4 max-h-80 divide-y divide-slate-100 overflow-y-auto text-xs">
          {logs.map((log) => (
            <div key={log.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-teal-600" aria-hidden="true" />
                <span className="font-mono font-semibold text-navy-900">{log.action}</span>
                <span className="text-slate-600">{log.actor_email || 'system'}</span>
                {log.details?.reason && (
                  <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[10px] text-rose-700">
                    {log.details.reason}
                  </span>
                )}
              </div>
              <span className="text-slate-400">{new Date(log.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

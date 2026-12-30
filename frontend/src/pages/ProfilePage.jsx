import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BadgeCheck,
  Building2,
  CheckCircle2,
  KeyRound,
  LogOut,
  Mail,
  MapPin,
  Pencil,
  Phone,
  ShieldAlert,
  ShieldCheck,
  User,
} from 'lucide-react';
import { api, setStoredToken } from '../lib/api';
import { useAuth } from '../context/AuthContext';

export default function ProfilePage() {
  const { user, setUser, logout } = useAuth();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('overview'); // overview | edit | password | otp
  const [editForm, setEditForm] = useState({
    full_name: '',
    email: '',
    address: '',
  });
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' });
  const [otpCode, setOtpCode] = useState('');
  const [emailOtpInfo, setEmailOtpInfo] = useState(null);
  const [phoneOtpInfo, setPhoneOtpInfo] = useState(null);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  const refreshProfile = async () => {
    try {
      const me = await api.me();
      setUser(me);
      setEditForm({
        full_name: me.full_name || '',
        email: me.email || '',
        address: me.address || '',
      });
    } catch {
      // ignore if session expired
    }
  };

  useEffect(() => {
    refreshProfile();
  }, []);

  if (!user) return null;

  const initials = (user.full_name || 'U')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const statusClasses =
    user.account_status === 'active'
      ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
      : user.account_status === 'pending_approval'
        ? 'border-amber-200 bg-amber-50 text-amber-800'
        : 'border-rose-200 bg-rose-50 text-rose-700';

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    setBusy(true);
    try {
      const updated = await api.updateProfile({
        full_name: editForm.full_name,
        email: editForm.email.trim() || null,
        address: editForm.address.trim() || null,
      });
      setUser(updated);
      setMsg('Profile updated successfully.');
      setActiveTab('overview');
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    setBusy(true);
    try {
      const res = await api.changePassword(pwForm);
      if (res.access_token) setStoredToken(res.access_token);
      setPwForm({ current_password: '', new_password: '' });
      setMsg('Password changed successfully.');
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSendEmailOtp = async () => {
    setMsg('');
    setErr('');
    setBusy(true);
    try {
      const res = await api.sendEmailOtp();
      setEmailOtpInfo(res);
      setMsg(res.message);
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyEmailOtp = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    setBusy(true);
    try {
      const res = await api.verifyEmailOtp({ otp_code: otpCode, purpose: 'email_verify' });
      setUser(res.user);
      setOtpCode('');
      setEmailOtpInfo(null);
      setMsg(res.message);
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSendPhoneOtp = async () => {
    setMsg('');
    setErr('');
    setBusy(true);
    try {
      const res = await api.sendOtp({ purpose: 'authority_verify' });
      setPhoneOtpInfo(res);
      setMsg(res.message);
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyPhoneOtp = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    setBusy(true);
    try {
      const res = await api.verifyOtp({ otp_code: otpCode, purpose: 'authority_verify' });
      setUser(res.user);
      setOtpCode('');
      setPhoneOtpInfo(null);
      setMsg(res.message);
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Large Profile Hero Card */}
      <section className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
        <div className="bg-navy-900 px-6 py-8 text-white sm:px-10">
          <div className="flex flex-col items-start justify-between gap-6 sm:flex-row sm:items-center">
            <div className="flex items-center gap-5">
              <div className="flex h-24 w-24 shrink-0 items-center justify-center rounded-3xl border-4 border-white/20 bg-civic-sky text-3xl font-extrabold text-navy-900 shadow-lg">
                {initials}
              </div>
              <div>
                <h1 className="font-display text-2xl font-bold sm:text-3xl">{user.full_name}</h1>
                <p className="mt-1 font-mono text-sm text-sky-200">{user.email || user.phone}</p>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold uppercase tracking-wider">
                    {user.role === 'admin' ? <ShieldCheck className="h-3.5 w-3.5" /> : <User className="h-3.5 w-3.5" />}
                    {user.role}
                  </span>
                  <span className="rounded-full bg-white/10 px-3 py-1 text-xs font-semibold capitalize text-sky-100">
                    Status: {(user.account_status || 'active').replace('_', ' ')}
                  </span>
                  {user.employee_id && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-teal-500/20 px-3 py-1 font-mono text-xs font-semibold text-teal-200">
                      <BadgeCheck className="h-3.5 w-3.5" /> ID: {user.employee_id}
                    </span>
                  )}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={() => {
                  setActiveTab('edit');
                  setMsg('');
                  setErr('');
                }}
                className="inline-flex items-center gap-1.5 rounded-xl bg-white px-4 py-2 text-xs font-semibold text-navy-900 hover:bg-slate-100"
              >
                <Pencil className="h-3.5 w-3.5" /> Edit Profile
              </button>
              <button
                type="button"
                onClick={() => {
                  setActiveTab('password');
                  setMsg('');
                  setErr('');
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/25 bg-white/10 px-4 py-2 text-xs font-semibold text-white hover:bg-white/20"
              >
                <KeyRound className="h-3.5 w-3.5" /> Change Password
              </button>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-xl border border-red-400/40 bg-red-500/20 px-4 py-2 text-xs font-semibold text-red-100 hover:bg-red-500/30"
              >
                <LogOut className="h-3.5 w-3.5" /> Logout
              </button>
            </div>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="flex flex-wrap border-b border-slate-200 bg-slate-50 px-6 text-sm font-semibold sm:px-10">
          {[
            { id: 'overview', label: 'Profile Details' },
            { id: 'edit', label: 'Edit Profile' },
            { id: 'password', label: 'Change Password' },
            { id: 'otp', label: 'OTP Verification' },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => {
                setActiveTab(t.id);
                setMsg('');
                setErr('');
              }}
              className={`mr-6 border-b-2 py-4 transition ${
                activeTab === t.id
                  ? 'border-navy-900 text-navy-900'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="p-6 sm:p-10">
          {msg && (
            <div role="status" className="mb-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
              {msg}
            </div>
          )}
          {err && (
            <div role="alert" className="mb-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              {err}
            </div>
          )}

          {activeTab === 'overview' && (
            <div className="space-y-8">
              {/* Verification & Account Status Badges */}
              <div className="flex flex-wrap gap-3">
                <span className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1 text-xs font-semibold capitalize ${statusClasses}`}>
                  Account Status: {(user.account_status || 'active').replace('_', ' ')}
                </span>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1 text-xs font-semibold ${
                    user.email_verified
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                      : 'border-amber-200 bg-amber-50 text-amber-800'
                  }`}
                >
                  {user.email_verified ? <CheckCircle2 className="h-3.5 w-3.5" /> : <ShieldAlert className="h-3.5 w-3.5" />}
                  Email: {user.email_verified ? 'Verified' : 'Not Verified'}
                </span>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1 text-xs font-semibold ${
                    user.phone_verified
                      ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                      : 'border-amber-200 bg-amber-50 text-amber-800'
                  }`}
                >
                  {user.phone_verified ? <CheckCircle2 className="h-3.5 w-3.5" /> : <ShieldAlert className="h-3.5 w-3.5" />}
                  Phone: {user.phone_verified ? 'Verified' : 'Pending Verification'}
                </span>
              </div>

              {/* Core Profile Details Grid */}
              <dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Full Name</dt>
                  <dd className="mt-1.5 text-base font-bold text-slate-900">{user.full_name}</dd>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <Mail className="h-3.5 w-3.5" /> Email Address
                  </dt>
                  <dd className="mt-1.5 break-all text-sm font-semibold text-slate-900">
                    {user.email || <span className="font-normal italic text-slate-400">Not provided</span>}
                  </dd>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <Phone className="h-3.5 w-3.5" /> Phone Number
                  </dt>
                  <dd className="mt-1.5 font-mono text-base font-bold text-navy-900">{user.phone}</dd>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Role</dt>
                  <dd className="mt-1.5 text-base font-bold uppercase text-navy-900">{user.role}</dd>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <BadgeCheck className="h-3.5 w-3.5" /> Employee ID
                  </dt>
                  <dd className="mt-1.5 font-mono text-base font-bold text-slate-900">
                    {user.employee_id || <span className="font-sans text-sm font-normal text-slate-400">N/A (Citizen)</span>}
                  </dd>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <Building2 className="h-3.5 w-3.5" /> Department
                  </dt>
                  <dd className="mt-1.5 text-sm font-bold text-slate-900">
                    {user.department_name || <span className="font-normal text-slate-400">Not assigned</span>}
                  </dd>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5 sm:col-span-2">
                  <dt className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <MapPin className="h-3.5 w-3.5 text-sky-600" /> Municipality &amp; Location
                  </dt>
                  <dd className="mt-1.5 text-sm font-bold text-navy-900">
                    {user.municipality_name || 'Not assigned'}
                    {user.municipality_state ? ` — ${user.municipality_state}` : ''}
                  </dd>
                  {user.ward_name && user.role === 'citizen' && (
                    <p className="mt-1 text-xs text-slate-600">
                      Home Ward: {user.ward_number} — {user.ward_name}
                    </p>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5">
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Designation</dt>
                  <dd className="mt-1.5 text-sm font-bold text-slate-900">
                    {user.designation || (user.role === 'citizen' ? 'Citizen' : 'Municipal Officer')}
                  </dd>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-5 sm:col-span-3">
                  <dt className="text-xs font-semibold uppercase tracking-wider text-slate-500">Full Address</dt>
                  <dd className="mt-1.5 text-sm text-slate-800">
                    {user.address || <span className="italic text-slate-400">No address recorded yet. Click Edit Profile to add your address.</span>}
                  </dd>
                </div>
              </dl>

              {/* Assigned Wards for Authority */}
              {user.role === 'authority' && (
                <div className="rounded-2xl border border-sky-200 bg-sky-50/50 p-6">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-navy-900">
                    Assigned Municipal Wards (Admin-Managed)
                  </h2>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {(user.assigned_wards || []).length === 0 ? (
                      <p className="text-sm text-amber-800">No wards assigned yet. Waiting for Super Admin assignment.</p>
                    ) : (
                      user.assigned_wards.map((w) => (
                        <span key={w.id} className="rounded-lg border border-sky-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-navy-900">
                          {w.ward_number}: {w.name}
                        </span>
                      ))
                    )}
                  </div>
                </div>
              )}

              {/* Citizen Complaint Stats */}
              {user.role === 'citizen' && user.stats && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm">
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Complaints Submitted</p>
                    <p className="mt-2 font-display text-4xl font-bold text-navy-900">{user.stats.total_submitted}</p>
                  </div>
                  <div className="rounded-2xl border border-emerald-200 bg-emerald-50/60 p-6 text-center shadow-sm">
                    <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700">Resolved Complaints</p>
                    <p className="mt-2 font-display text-4xl font-bold text-emerald-700">{user.stats.total_resolved}</p>
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === 'edit' && (
            <form onSubmit={handleSaveProfile} className="max-w-xl space-y-5">
              <p className="rounded-xl bg-slate-50 p-3.5 text-xs text-slate-600">
                Protected fields (role, employee ID, municipality, assigned wards, department, and account status) can
                only be changed by a Super Admin.
              </p>
              <div>
                <label className="block text-sm font-semibold text-slate-700">Full Name</label>
                <input
                  type="text"
                  required
                  value={editForm.full_name}
                  onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-semibold text-slate-700">Email Address</label>
                <input
                  type="email"
                  value={editForm.email}
                  onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-semibold text-slate-700">Full Address</label>
                <textarea
                  rows={3}
                  value={editForm.address}
                  onChange={(e) => setEditForm({ ...editForm, address: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-navy-900 px-6 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
              >
                {busy ? 'Saving...' : 'Save Changes'}
              </button>
            </form>
          )}

          {activeTab === 'password' && (
            <form onSubmit={handleChangePassword} className="max-w-md space-y-4">
              <div>
                <label className="block text-sm font-semibold text-slate-700">Current Password</label>
                <input
                  type="password"
                  required
                  value={pwForm.current_password}
                  onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-semibold text-slate-700">New Password (minimum 6 characters)</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={pwForm.new_password}
                  onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-navy-900 px-6 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
              >
                {busy ? 'Updating...' : 'Update Password'}
              </button>
            </form>
          )}

          {activeTab === 'otp' && (
            <div className="grid gap-6 md:grid-cols-2">
              <div className="space-y-3 rounded-2xl border border-slate-200 p-5">
                <h2 className="flex items-center gap-2 text-base font-bold text-navy-900">
                  <Mail className="h-5 w-5 text-sky-600" /> Email OTP Verification
                </h2>
                <p className="text-xs text-slate-600">
                  Registered Email: <strong>{user.email || 'None'}</strong> —{' '}
                  <span className={user.email_verified ? 'text-emerald-700 font-semibold' : 'text-amber-700 font-semibold'}>
                    {user.email_verified ? 'Verified' : 'Pending Verification'}
                  </span>
                </p>
                {!user.email_verified && user.email && (
                  <>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={handleSendEmailOtp}
                      className="w-full rounded-xl border border-sky-300 bg-sky-50 py-2 text-xs font-semibold text-sky-900 hover:bg-sky-100"
                    >
                      Send 6-Digit Email OTP (5-min expiry)
                    </button>
                    {emailOtpInfo?.dev_otp_preview && (
                      <p className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
                        <strong>DEV-ONLY EMAIL OTP:</strong>{' '}
                        <span className="font-mono text-sm font-bold">{emailOtpInfo.dev_otp_preview}</span>
                      </p>
                    )}
                    <form onSubmit={handleVerifyEmailOtp} className="flex gap-2">
                      <input
                        type="text"
                        inputMode="numeric"
                        maxLength={6}
                        required
                        value={otpCode}
                        onChange={(e) => setOtpCode(e.target.value)}
                        placeholder="6-digit OTP"
                        className="flex-1 rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm"
                      />
                      <button type="submit" disabled={busy} className="rounded-xl bg-teal-600 px-4 py-2 text-xs font-semibold text-white">
                        Verify
                      </button>
                    </form>
                  </>
                )}
              </div>

              <div className="space-y-3 rounded-2xl border border-slate-200 p-5">
                <h2 className="flex items-center gap-2 text-base font-bold text-navy-900">
                  <Phone className="h-5 w-5 text-teal-600" /> Phone OTP Verification
                </h2>
                <p className="text-xs text-slate-600">
                  Registered Phone: <strong className="font-mono">{user.phone}</strong> —{' '}
                  <span className={user.phone_verified ? 'text-emerald-700 font-semibold' : 'text-amber-700 font-semibold'}>
                    {user.phone_verified ? 'Verified' : 'Pending Verification'}
                  </span>
                </p>
                {!user.phone_verified && (
                  <>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={handleSendPhoneOtp}
                      className="w-full rounded-xl border border-sky-300 bg-sky-50 py-2 text-xs font-semibold text-sky-900 hover:bg-sky-100"
                    >
                      Send OTP to {user.phone}
                    </button>
                    {phoneOtpInfo?.dev_otp_preview && (
                      <p className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
                        <strong>DEV-ONLY SMS OTP:</strong>{' '}
                        <span className="font-mono text-sm font-bold">{phoneOtpInfo.dev_otp_preview}</span>
                      </p>
                    )}
                    <form onSubmit={handleVerifyPhoneOtp} className="flex gap-2">
                      <input
                        type="text"
                        inputMode="numeric"
                        maxLength={6}
                        required
                        value={otpCode}
                        onChange={(e) => setOtpCode(e.target.value)}
                        placeholder="6-digit OTP"
                        className="flex-1 rounded-xl border border-slate-300 px-3 py-2 font-mono text-sm"
                      />
                      <button type="submit" disabled={busy} className="rounded-xl bg-teal-600 px-4 py-2 text-xs font-semibold text-white">
                        Verify
                      </button>
                    </form>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

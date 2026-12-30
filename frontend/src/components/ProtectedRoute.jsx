import { useState } from 'react';
import { Navigate } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';

export default function ProtectedRoute({ roles, children }) {
  const { user, loading, setUser } = useAuth();
  const [otpCode, setOtpCode] = useState('');
  const [otpInfo, setOtpInfo] = useState(null);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-navy-900 border-t-transparent" />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (roles && !roles.includes(user.role)) {
    const fallback = user.role === 'admin' ? '/admin' : user.role === 'authority' ? '/authority' : '/citizen';
    return <Navigate to={fallback} replace />;
  }

  // Gate for pending or OTP-unverified municipal authority accounts
  if (user.role === 'authority' && (user.account_status !== 'active' || !user.phone_verified)) {
    const handleSendOtp = async () => {
      setErr('');
      setMsg('');
      setBusy(true);
      try {
        const res = await api.sendOtp({ purpose: 'authority_verify' });
        setOtpInfo(res);
        setMsg(res.message);
      } catch (e) {
        setErr(e.message);
      } finally {
        setBusy(false);
      }
    };

    const handleVerifyOtp = async (e) => {
      e.preventDefault();
      setErr('');
      setMsg('');
      setBusy(true);
      try {
        const res = await api.verifyOtp({ otp_code: otpCode, purpose: 'authority_verify' });
        setUser(res.user);
      } catch (error) {
        setErr(error.message);
      } finally {
        setBusy(false);
      }
    };

    return (
      <div className="mx-auto max-w-lg px-4 py-16">
        <div className="rounded-2xl border border-amber-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2.5 text-amber-800">
            <ShieldAlert className="h-6 w-6 shrink-0" />
            <h1 className="font-display text-xl font-bold">Municipal Authority Verification Required</h1>
          </div>
          <p className="mt-2 text-sm text-slate-600">
            Access to the Municipal Authority Portal requires both <strong>Admin Approval</strong> and{' '}
            <strong>Phone OTP Verification</strong>.
          </p>

          <div className="mt-4 space-y-2 rounded-xl bg-slate-50 p-4 text-xs">
            <p>
              <strong>Admin Approval Status:</strong>{' '}
              <span className="capitalize">{user.account_status?.replace('_', ' ')}</span>
            </p>
            <p>
              <strong>Phone OTP Verification ({user.phone}):</strong>{' '}
              {user.phone_verified ? 'Verified' : 'Pending Verification'}
            </p>
          </div>

          {msg && <div className="mt-3 rounded-lg bg-emerald-50 p-2.5 text-xs text-emerald-800">{msg}</div>}
          {err && <div className="mt-3 rounded-lg bg-red-50 p-2.5 text-xs text-red-700">{err}</div>}

          {!user.phone_verified && (
            <div className="mt-5 space-y-3">
              <button
                type="button"
                disabled={busy}
                onClick={handleSendOtp}
                className="w-full rounded-xl bg-navy-900 py-2.5 text-sm font-semibold text-white hover:bg-navy-800"
              >
                {busy ? 'Sending...' : 'Send OTP to Registered Mobile'}
              </button>
              {otpInfo?.dev_otp_preview && (
                <p className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
                  <strong>DEV-ONLY OTP:</strong> <span className="font-mono text-sm font-bold">{otpInfo.dev_otp_preview}</span>
                </p>
              )}
              <form onSubmit={handleVerifyOtp} className="flex gap-2">
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  required
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="Enter 6-digit OTP"
                  className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2 font-mono text-sm"
                />
                <button
                  type="submit"
                  disabled={busy}
                  className="rounded-xl bg-teal-600 px-5 py-2 text-sm font-semibold text-white hover:bg-teal-700"
                >
                  Verify
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    );
  }

  return children;
}

import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Mail, ShieldCheck } from 'lucide-react';
import { api, setStoredToken } from '../lib/api';
import { validateIndianPhone } from '../lib/phone';
import { useAuth } from '../context/AuthContext';

export default function AuthorityRegisterPage() {
  const { setUser } = useAuth();
  const [refData, setRefData] = useState({ municipalities: [], departments: [] });
  const [step, setStep] = useState('form'); // form | otp | pending
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    employee_id: '',
    password: '',
    municipality_id: '',
    department_id: '',
    designation: 'Municipal Engineer',
  });
  const [otpCode, setOtpCode] = useState('');
  const [otpInfo, setOtpInfo] = useState(null);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.referenceData().then((res) => {
      setRefData(res);
      if (res.municipalities?.length) {
        setForm((prev) => ({
          ...prev,
          municipality_id: prev.municipality_id || res.municipalities[0].id,
          department_id: prev.department_id || res.departments?.[0]?.id || '',
        }));
      }
    });
  }, []);

  const handleRegister = async (e) => {
    e.preventDefault();
    setErr('');
    setMsg('');
    const phoneCheck = validateIndianPhone(form.phone);
    if (!phoneCheck.valid) {
      setErr(phoneCheck.error);
      return;
    }
    setBusy(true);
    try {
      const res = await api.registerAuthoritySelf({ ...form, phone: phoneCheck.normalized });
      setStoredToken(res.access_token);
      setUser(res.user);
      setOtpInfo(res.email_otp);
      setMsg(res.email_otp?.message || '6-digit OTP sent to your email address.');
      setStep('otp');
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const handleResendOtp = async () => {
    setErr('');
    setMsg('');
    setBusy(true);
    try {
      const res = await api.sendEmailOtp();
      setOtpInfo(res);
      setMsg(res.message);
    } catch (error) {
      setErr(error.message);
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
      const res = await api.verifyEmailOtp({ otp_code: otpCode, purpose: 'email_verify' });
      setUser(res.user);
      setMsg(res.message);
      setStep('pending');
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex items-center gap-2 text-navy-800">
          <ShieldCheck className="h-5 w-5 text-teal-600" />
          <span className="text-xs font-semibold uppercase tracking-wider">Municipal Authority Registration</span>
        </div>
        <h1 className="mt-2 font-display text-2xl font-bold text-navy-900">
          Official Municipal Admin Registration
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Verify your official email with a 6-digit OTP (5-minute expiry). Super Admin approval is required before
          dashboard access is granted.
        </p>

        {msg && <div role="status" className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">{msg}</div>}
        {err && <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">{err}</div>}

        {step === 'form' && (
          <form onSubmit={handleRegister} className="mt-6 grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700">Full Name *</label>
              <input
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Employee ID *</label>
              <input
                required
                value={form.employee_id}
                onChange={(e) => setForm({ ...form, employee_id: e.target.value })}
                placeholder="e.g. MUN-ENG-2045"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 font-mono text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Official Email Address *</label>
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Phone Number *</label>
              <input
                type="tel"
                required
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="+91 9876543210"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Municipality *</label>
              <select
                required
                value={form.municipality_id}
                onChange={(e) => setForm({ ...form, municipality_id: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm"
              >
                {refData.municipalities.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} ({m.state})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Department</label>
              <select
                value={form.department_id}
                onChange={(e) => setForm({ ...form, department_id: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm"
              >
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
                value={form.designation}
                onChange={(e) => setForm({ ...form, designation: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Password (min 6 chars) *</label>
              <input
                type="password"
                minLength={6}
                required
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>
            <div className="sm:col-span-2">
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-navy-900 py-3 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
              >
                {busy ? 'Registering & Sending OTP...' : 'Register & Send 6-Digit Email OTP'}
              </button>
            </div>
          </form>
        )}

        {step === 'otp' && (
          <div className="mt-6 space-y-4">
            <div className="flex items-center gap-2 rounded-xl bg-sky-50 p-4 text-sm text-navy-900">
              <Mail className="h-5 w-5 text-sky-600" />
              Enter the 6-digit OTP sent to <strong>{form.email}</strong> (expires in 5 minutes).
            </div>
            {otpInfo?.dev_otp_preview && (
              <p className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <strong>DEV-ONLY EMAIL OTP:</strong>{' '}
                <span className="font-mono text-base font-bold">{otpInfo.dev_otp_preview}</span> (configure SMTP in
                <code> backend/.env</code> for real email delivery)
              </p>
            )}
            <form onSubmit={handleVerifyOtp} className="flex gap-3">
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                required
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value)}
                placeholder="6-digit OTP"
                className="flex-1 rounded-xl border border-slate-300 px-4 py-2.5 font-mono text-base tracking-widest"
              />
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-teal-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-teal-700"
              >
                Verify OTP
              </button>
            </form>
            <button
              type="button"
              disabled={busy}
              onClick={handleResendOtp}
              className="text-xs font-semibold text-sky-700 hover:underline"
            >
              Resend OTP
            </button>
          </div>
        )}

        {step === 'pending' && (
          <div className="mt-6 space-y-4 rounded-xl border border-emerald-200 bg-emerald-50 p-5 text-sm text-emerald-900">
            <div className="flex items-center gap-2 font-bold">
              <CheckCircle2 className="h-5 w-5 text-emerald-600" />
              Email Verified — Awaiting Super Admin Approval
            </div>
            <p className="text-xs leading-relaxed">
              Your municipal authority registration and email OTP verification are complete. A Super Admin must approve
              your account and assign ward jurisdiction before you can access the Municipal Authority Dashboard.
            </p>
            <div className="flex gap-3">
              <Link to="/profile" className="rounded-xl bg-navy-900 px-4 py-2 text-xs font-semibold text-white">
                View Full Profile
              </Link>
              <Link to="/" className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700">
                Return Home
              </Link>
            </div>
          </div>
        )}

        <p className="mt-6 text-center text-xs text-slate-500">
          Already registered?{' '}
          <Link to="/login" className="font-semibold text-sky-700 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

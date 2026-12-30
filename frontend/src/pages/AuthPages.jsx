import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, KeyRound, Loader2, MapPin, ShieldCheck, UserCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import { validateIndianPhone } from '../lib/phone';

function roleHome(role) {
  if (role === 'admin') return '/admin';
  if (role === 'authority') return '/authority';
  return '/citizen';
}

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState([]);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api
      .demoAccounts()
      .then((res) => setDemoAccounts(res.accounts || []))
      .catch(() => setDemoAccounts([]));
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user = await login(identifier, password);
      navigate(roleHome(user.role));
    } catch (err) {
      setError(err.message || 'Sign in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (acc) => {
    const loginId = acc.phone || acc.email;
    setIdentifier(loginId);
    setPassword(acc.password);
    setError('');
    setSubmitting(true);
    try {
      const user = await login(loginId, acc.password);
      navigate(roleHome(user.role));
    } catch (err) {
      setError(err.message || 'Sign in failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
      <div className="grid gap-8 md:grid-cols-12">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm md:col-span-7 sm:p-8">
          <h1 className="font-display text-2xl font-bold text-navy-900">Sign in to CivicLens</h1>
          <p className="mt-1.5 text-sm text-slate-600">
            Sign in using your registered phone number or email address.
          </p>

          {error && (
            <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="login-identifier" className="block text-sm font-medium text-slate-700">
                Phone Number or Email Address
              </label>
              <input
                id="login-identifier"
                type="text"
                autoComplete="username"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20"
                placeholder="Enter registered phone number or email"
              />
            </div>

            <div>
              <label htmlFor="login-password" className="block text-sm font-medium text-slate-700">
                Password
              </label>
              <div className="relative mt-1">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 py-2.5 pl-3.5 pr-11 text-sm focus:border-sky-500 focus:outline-none focus:ring-2 focus:ring-sky-500/20"
                  placeholder="Enter your password"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                  className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-500 hover:text-slate-800"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-navy-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
            >
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-slate-600">
            New citizen?{' '}
            <Link to="/register" className="font-semibold text-sky-700 hover:underline">
              Create a Citizen Account
            </Link>
          </p>
          <p className="mt-2 text-center text-xs text-slate-500">
            Municipal official?{' '}
            <Link to="/register-authority" className="font-semibold text-teal-700 hover:underline">
              Register as Municipal Authority
            </Link>
          </p>
        </div>

        <aside className="rounded-2xl border border-slate-200 bg-navy-50 p-6 md:col-span-5">
          <div className="flex items-center gap-2 text-navy-900">
            <KeyRound className="h-5 w-5 text-teal-600" aria-hidden="true" />
            <h2 className="font-display text-base font-bold">Hackathon Demo Accounts</h2>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-600">
            Use one-click role sign-in to test RBAC workflows across Citizens, Municipal Authorities, and Administrators.
          </p>
          <div className="mt-4 space-y-2.5">
            {demoAccounts.map((acc) => (
              <button
                key={acc.email}
                type="button"
                disabled={submitting}
                onClick={() => quickLogin(acc)}
                className="w-full rounded-xl border border-slate-200 bg-white p-3 text-left transition hover:border-sky-400 hover:shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-navy-800">{acc.role}</span>
                  <UserCheck className="h-4 w-4 text-teal-600" aria-hidden="true" />
                </div>
                <p className="mt-1 text-sm font-semibold text-slate-900">{acc.label}</p>
                <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                  {acc.phone} &bull; {acc.email}
                </p>
              </button>
            ))}
          </div>
        </aside>
      </div>
    </div>
  );
}

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [wards, setWards] = useState([]);
  const [form, setForm] = useState({
    full_name: '',
    phone: '',
    email: '',
    ward_id: '',
    ward_name: '',
    address: '',
    password: '',
  });
  const [showPassword, setShowPassword] = useState(false);
  const [manualWardMode, setManualWardMode] = useState(false);
  const [gpsCoords, setGpsCoords] = useState(null);
  const [gpsLoading, setGpsLoading] = useState(false);
  const [gpsResult, setGpsResult] = useState(null);
  const [gpsError, setGpsError] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    api
      .referenceData()
      .then((res) => setWards(res.wards || []))
      .catch(() => setWards([]));
  }, []);

  const handleDetectWardByGps = () => {
    setGpsError('');
    if (!navigator.geolocation) {
      setGpsError('Geolocation is not supported by your browser. Please enter your ward and address manually.');
      setManualWardMode(true);
      return;
    }

    setGpsLoading(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lng = Number(pos.coords.longitude.toFixed(6));
        setGpsCoords({ lat, lng });
        try {
          const resolved = await api.resolveWard({ latitude: lat, longitude: lng });
          setGpsResult(resolved);
          const resolvedWard = resolved.ward;
          const detectedAddress = resolved.full_address || resolved.osm_display_name || resolved.address_label || '';
          if (resolvedWard) {
            setWards((prev) => (prev.some((w) => w.id === resolvedWard.id) ? prev : [resolvedWard, ...prev]));
            setForm((prev) => ({
              ...prev,
              ward_id: resolvedWard.id,
              ward_name: '',
              address: detectedAddress || prev.address,
            }));
            setManualWardMode(false);
          } else if (detectedAddress) {
            setForm((prev) => ({ ...prev, address: detectedAddress }));
          }
        } catch (err) {
          setGpsError(err.message || 'Could not resolve address from GPS coordinates.');
          setManualWardMode(true);
        } finally {
          setGpsLoading(false);
        }
      },
      (err) => {
        setGpsLoading(false);
        setGpsError(`GPS permission unavailable (${err.message}). Enter your ward and address manually.`);
        setManualWardMode(true);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const phoneCheck = validateIndianPhone(form.phone);
    if (!phoneCheck.valid) {
      setError(phoneCheck.error);
      return;
    }
    setSubmitting(true);
    try {
      await register({
        full_name: form.full_name,
        phone: phoneCheck.normalized,
        email: form.email.trim() || null,
        ward_id: manualWardMode ? null : form.ward_id || null,
        ward_name: manualWardMode ? form.ward_name.trim() || null : null,
        address: form.address.trim() || null,
        latitude: gpsCoords?.lat ?? null,
        longitude: gpsCoords?.lng ?? null,
        password: form.password,
      });
      navigate('/citizen');
    } catch (err) {
      setError(err.message || 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-lg px-4 py-12 sm:px-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex items-center gap-2 text-teal-700">
          <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          <span className="text-xs font-semibold uppercase tracking-wider">Citizen Registration</span>
        </div>
        <h1 className="mt-2 font-display text-2xl font-bold text-navy-900">Create your CivicLens account</h1>
        <p className="mt-1 text-sm text-slate-600">
          Register with your mobile phone number, optional email, and GPS-detected or written address.
        </p>

        {error && (
          <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="reg-name" className="block text-sm font-medium text-slate-700">
              Full Name <span className="text-red-600">*</span>
            </label>
            <input
              id="reg-name"
              type="text"
              autoComplete="name"
              required
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none"
              placeholder="Enter your full name"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-phone" className="block text-sm font-medium text-slate-700">
                Phone Number <span className="text-red-600">*</span>
              </label>
              <input
                id="reg-phone"
                type="tel"
                inputMode="tel"
                autoComplete="tel"
                required
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none"
                placeholder="+91 9876543210"
              />
            </div>

            <div>
              <label htmlFor="reg-email" className="block text-sm font-medium text-slate-700">
                Email Address <span className="text-xs font-normal text-slate-500">(optional)</span>
              </label>
              <input
                id="reg-email"
                type="email"
                inputMode="email"
                autoComplete="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none"
                placeholder="Optional email address"
              />
            </div>
          </div>

          {/* Home Ward & Full Address with Real GPS Detection */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label htmlFor="reg-ward" className="block text-sm font-medium text-slate-800">
                Home Ward &amp; Address
              </label>
              <button
                type="button"
                onClick={handleDetectWardByGps}
                disabled={gpsLoading}
                className="inline-flex items-center gap-1.5 rounded-lg border border-sky-300 bg-sky-50 px-3 py-1.5 text-xs font-semibold text-sky-900 hover:bg-sky-100 disabled:opacity-60"
              >
                {gpsLoading ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                {gpsLoading ? 'Detecting Location...' : 'Detect Address & Ward via GPS'}
              </button>
            </div>

            {gpsResult && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-900">
                <p className="font-semibold">
                  Ward: {gpsResult.ward?.name}
                  {gpsResult.municipality ? ` — ${gpsResult.municipality.name}, ${gpsResult.municipality.state}` : ''}
                </p>
                {gpsResult.full_address && (
                  <p className="mt-1 text-emerald-800">{gpsResult.full_address}</p>
                )}
                <p className="mt-0.5 text-[11px] text-emerald-700">
                  Source: {gpsResult.resolution_source} ({gpsCoords?.lat}, {gpsCoords?.lng})
                </p>
              </div>
            )}

            {gpsError && (
              <p role="alert" className="text-xs text-amber-800">
                {gpsError}
              </p>
            )}

            <div>
              <label htmlFor="reg-ward" className="block text-xs font-medium text-slate-600">
                Ward / Locality
              </label>
              {!manualWardMode ? (
                <select
                  id="reg-ward"
                  value={form.ward_id}
                  onChange={(e) => setForm({ ...form, ward_id: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm focus:border-sky-500 focus:outline-none"
                >
                  <option value="">Select or detect ward via GPS</option>
                  {wards.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.ward_number} — {w.name}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  id="reg-ward"
                  type="text"
                  value={form.ward_name}
                  onChange={(e) => setForm({ ...form, ward_name: e.target.value })}
                  placeholder="Enter your actual ward or locality name"
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm focus:border-sky-500 focus:outline-none"
                />
              )}
              <button
                type="button"
                onClick={() => setManualWardMode((prev) => !prev)}
                className="mt-1.5 text-xs font-medium text-sky-700 hover:underline"
              >
                {manualWardMode ? 'Choose from existing wards instead' : 'My ward is not listed — enter manually'}
              </button>
            </div>

            <div>
              <label htmlFor="reg-address" className="block text-xs font-medium text-slate-600">
                Full Address (auto-filled by GPS or write/edit manually)
              </label>
              <textarea
                id="reg-address"
                rows={2}
                autoComplete="street-address"
                value={form.address}
                onChange={(e) => setForm({ ...form, address: e.target.value })}
                placeholder="House/Flat No., Street, Colony, Mandal/City, State, PIN code"
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="reg-password" className="block text-sm font-medium text-slate-700">
              Password (minimum 6 characters) <span className="text-red-600">*</span>
            </label>
            <div className="relative mt-1">
              <input
                id="reg-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                minLength={6}
                required
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                className="w-full rounded-xl border border-slate-300 py-2.5 pl-3.5 pr-11 text-sm focus:border-sky-500 focus:outline-none"
                placeholder="Minimum 6 characters"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                aria-pressed={showPassword}
                className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-500 hover:text-slate-800"
              >
                {showPassword ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-navy-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
          >
            {submitting ? 'Creating account...' : 'Create Citizen Account'}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-slate-600">
          Already registered?{' '}
          <Link to="/login" className="font-semibold text-sky-700 hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

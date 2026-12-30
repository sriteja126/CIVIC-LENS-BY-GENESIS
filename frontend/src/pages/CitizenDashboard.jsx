import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  Clock,
  Compass,
  FileText,
  Layers,
  Loader2,
  MapPin,
  Sparkles,
} from 'lucide-react';
import { api, resolveAssetUrl } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import CivicMap from '../components/CivicMap';
import { PriorityBadge, StatusBadge } from '../components/StatusBadge';

const CATEGORIES = ['Pothole', 'Garbage Overflow', 'Damaged Streetlight', 'Drainage Problem', 'Other'];

export default function CitizenDashboard() {
  const { user } = useAuth();
  const [myComplaints, setMyComplaints] = useState([]);
  const [nearbyComplaints, setNearbyComplaints] = useState([]);
  const [wards, setWards] = useState([]);
  const [loading, setLoading] = useState(true);

  // Submission form state
  const [imagePreview, setImagePreview] = useState('');
  const [uploadedImageUrl, setUploadedImageUrl] = useState('');
  const [imageEmbedding, setImageEmbedding] = useState(null);
  const [classifying, setClassifying] = useState(false);
  const [aiResult, setAiResult] = useState(null);

  const [category, setCategory] = useState('Pothole');
  const [customCategory, setCustomCategory] = useState('');
  const [description, setDescription] = useState('');
  const [wardId, setWardId] = useState(user?.ward_id || '');
  const [district, setDistrict] = useState('');
  const [mandal, setMandal] = useState('');
  const [tgData, setTgData] = useState({ districts: [], mandals_by_district: {}, localities_by_mandal: {} });
  const [localityName, setLocalityName] = useState('');
  const [locValidation, setLocValidation] = useState(null); // { status: 'verified' | 'mismatch' | 'uncertain', message }
  const [addressLabel, setAddressLabel] = useState(user?.address || '');
  const [coords, setCoords] = useState(null);
  const [mapCenter, setMapCenter] = useState([17.4508, 78.6815]);
  const [userGps, setUserGps] = useState(null);
  const [gpsStatus, setGpsStatus] = useState('');
  const [gpsLoading, setGpsLoading] = useState(false);

  const [duplicates, setDuplicates] = useState([]);
  const [selectedDuplicateId, setSelectedDuplicateId] = useState('');
  const [checkingDup, setCheckingDup] = useState(false);
  const [priorityPreview, setPriorityPreview] = useState(null);

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');
  const [submittedTicket, setSubmittedTicket] = useState(null);

  const loadDashboard = async () => {
    setLoading(true);
    try {
      const [mineRes, allRes, refRes, tRes] = await Promise.all([
        api.listComplaints({ mine: true, limit: 100 }),
        api.listComplaints({ limit: 40 }),
        api.referenceData(),
        api.telanganaDistricts(),
      ]);
      setMyComplaints(mineRes.complaints || []);
      setNearbyComplaints(allRes.complaints || []);
      setWards(refRes.wards || []);
      setTgData(tRes || { districts: [], mandals_by_district: {}, localities_by_mandal: {} });
      const defaultWard =
        refRes.wards?.find((w) => w.id === (wardId || user?.ward_id)) || refRes.wards?.[0];
      if (defaultWard) {
        if (!wardId) setWardId(user?.ward_id || defaultWard.id);
        if (!coords) setMapCenter([defaultWard.center_lat, defaultWard.center_lng]);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleImageChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSubmitError('');
    setImagePreview(URL.createObjectURL(file));
    setClassifying(true);
    try {
      const res = await api.classifyImage(file);
      setAiResult(res);
      setCategory(res.predicted_category);
      setUploadedImageUrl(res.uploaded_image_url || '');
      setImageEmbedding(res.image_embedding || null);
    } catch (err) {
      setSubmitError(err.message || 'Image classification failed.');
    } finally {
      setClassifying(false);
    }
  };

  const applyResolvedLocation = async (lat, lng, sourceLabel = 'Map pin') => {
    const next = {
      lat: Number(lat.toFixed(6)),
      lng: Number(lng.toFixed(6)),
    };
    setCoords(next);
    setMapCenter([next.lat, next.lng]);
    setGpsStatus(`${sourceLabel} set (${next.lat}, ${next.lng}). Detecting District, Mandal, Ward & Address...`);
    try {
      const resolved = await api.resolveWard({ latitude: next.lat, longitude: next.lng });
      if (resolved?.ward) {
        setWards((prev) => (prev.some((w) => w.id === resolved.ward.id) ? prev : [resolved.ward, ...prev]));
        setWardId(resolved.ward.id);
        setLocalityName(resolved.ward.name || '');
      }
      if (resolved?.district) setDistrict(resolved.district);
      if (resolved?.mandal) setMandal(resolved.mandal);
      const detectedAddr = resolved?.full_address || resolved?.osm_display_name || resolved?.address_label;
      if (detectedAddr) setAddressLabel(detectedAddr);

      setLocValidation({
        status: resolved?.validation_status || 'uncertain',
        message:
          resolved?.validation_message ||
          'Administrative boundary validation could not be completed automatically.',
      });
      setGpsStatus(
        `${sourceLabel} locked (${next.lat}, ${next.lng})${
          resolved?.mandal ? ` — ${resolved.mandal} Mandal, ${resolved.district}` : ''
        }${resolved?.ward?.name ? ` (${resolved.ward.name})` : ''}`
      );
    } catch (err) {
      setLocValidation({
        status: 'uncertain',
        message: `Could not auto-verify administrative boundaries (${err.message}). Please confirm District, Mandal & Ward manually.`,
      });
      setGpsStatus(`${sourceLabel} locked (${next.lat}, ${next.lng}), automatic lookup unavailable.`);
    }
  };

  const handleValidateSelectedLocation = async (nextDistrict, nextMandal, nextWardId) => {
    if (!coords) return;
    try {
      const res = await api.validateLocation({
        latitude: coords.lat,
        longitude: coords.lng,
        district: nextDistrict || null,
        mandal: nextMandal || null,
        ward_id: nextWardId || null,
      });
      setLocValidation({ status: res.status, message: res.message });
    } catch {
      setLocValidation({
        status: 'uncertain',
        message: 'Could not reach location validation service.',
      });
    }
  };

  const handleDetectGps = () => {
    if (!navigator.geolocation) {
      setGpsStatus('Geolocation is not supported by your browser. Please click on the map or enter manually.');
      return;
    }
    setGpsLoading(true);
    setGpsStatus('Requesting GPS permission and detecting your location...');
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const next = {
          lat: Number(pos.coords.latitude.toFixed(6)),
          lng: Number(pos.coords.longitude.toFixed(6)),
        };
        setUserGps(next);
        await applyResolvedLocation(next.lat, next.lng, 'GPS');
        setGpsLoading(false);
      },
      (err) => {
        setGpsLoading(false);
        const msg =
          err.code === 1
            ? 'GPS permission denied. Retry GPS after allowing permission, or click the map manually.'
            : err.code === 3
              ? 'GPS request timed out. Please retry or click the map to place a pin.'
              : `GPS unavailable (${err.message}). Click the map to select a location pin.`;
        setGpsStatus(msg);
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
  };

  const runPreSubmitChecks = async () => {
    if (!coords) {
      setSubmitError('Please detect your GPS location or click on the map to set exact issue coordinates first.');
      return;
    }
    if (!description.trim() || description.trim().length < 10) {
      setSubmitError('Please enter at least 10 characters describing the issue before checking duplicates/priority.');
      return;
    }
    setSubmitError('');
    setCheckingDup(true);
    const finalCategory =
      category === 'Other' ? (customCategory.trim() ? `Other: ${customCategory.trim()}` : 'Other') : category;
    try {
      const [dupRes, prioRes] = await Promise.all([
        api.checkDuplicates({
          category: finalCategory,
          description,
          latitude: coords.lat,
          longitude: coords.lng,
          image_embedding: imageEmbedding,
        }),
        api.recommendPriority({
          category: finalCategory,
          description,
          latitude: coords.lat,
          longitude: coords.lng,
          ward_id: wardId || null,
        }),
      ]);
      setDuplicates(dupRes.matches || []);
      setPriorityPreview(prioRes);
    } catch (err) {
      setSubmitError(err.message || 'Pre-submission AI check failed.');
    } finally {
      setCheckingDup(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitError('');
    if (!coords) {
      setSubmitError('Please detect your location via GPS or click on the map to select the exact issue location.');
      return;
    }
    if (locValidation?.status === 'mismatch') {
      setSubmitError(locValidation.message || 'Location mismatch detected. Please fix district, mandal, or map pin before submitting.');
      return;
    }
    if (description.trim().length < 10) {
      setSubmitError('Please provide a clear description (minimum 10 characters).');
      return;
    }
    if (category === 'Other' && !customCategory.trim()) {
      setSubmitError('Please specify your complaint category when selecting "Other".');
      return;
    }
    const finalCategory = category === 'Other' ? `Other: ${customCategory.trim()}` : category;
    setSubmitting(true);
    try {
      const created = await api.createComplaint({
        category: finalCategory,
        ai_predicted_category: aiResult?.predicted_category || null,
        ai_confidence: aiResult?.confidence ?? null,
        ai_model_mode: aiResult?.model_mode || 'manual_citizen_entry',
        user_corrected_category: Boolean(aiResult && aiResult.predicted_category !== finalCategory),
        description: description.trim(),
        before_image_url: uploadedImageUrl || null,
        image_embedding: imageEmbedding,
        latitude: coords.lat,
        longitude: coords.lng,
        address_label:
          addressLabel.trim() ||
          [localityName, mandal ? `${mandal} mandal` : '', district, 'Telangana'].filter(Boolean).join(', ') ||
          null,
        ward_id: wardId || null,
        district: district || null,
        mandal: mandal || null,
        potential_duplicate_of: selectedDuplicateId || (duplicates[0]?.complaint_id || null),
        duplicate_similarity_score: duplicates[0]?.combined_score ?? null,
      });
      setSubmittedTicket(created);
      setCustomCategory('');
      setDescription('');
      setAddressLabel('');
      setImagePreview('');
      setUploadedImageUrl('');
      setImageEmbedding(null);
      setAiResult(null);
      setDuplicates([]);
      setSelectedDuplicateId('');
      setPriorityPreview(null);
      await loadDashboard();
    } catch (err) {
      setSubmitError(err.message || 'Failed to submit complaint.');
    } finally {
      setSubmitting(false);
    }
  };

  const totalCount = myComplaints.length;
  const resolvedCount = myComplaints.filter((c) => c.status === 'Resolved').length;
  const inProgressCount = myComplaints.filter((c) => ['Assigned', 'In Progress'].includes(c.status)).length;
  const pendingCount = myComplaints.filter((c) => !['Resolved', 'Rejected'].includes(c.status)).length;

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900 sm:text-3xl">Citizen Civic Dashboard</h1>
          <p className="mt-1 text-sm text-slate-600">
            Welcome, {user?.full_name}. Report civic infrastructure issues and track municipal progress.
          </p>
        </div>
        <Link
          to="/analytics"
          className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-navy-900 hover:bg-slate-50"
        >
          View Governance Analytics
        </Link>
      </div>

      {/* Citizen KPI Cards */}
      <section aria-label="Complaint summary statistics" className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">Total Submitted</span>
            <FileText className="h-4 w-4 text-navy-700" aria-hidden="true" />
          </div>
          <p className="mt-2 font-display text-3xl font-bold text-navy-900">{totalCount}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">Resolved</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
          </div>
          <p className="mt-2 font-display text-3xl font-bold text-emerald-600">{resolvedCount}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">Pending</span>
            <Clock className="h-4 w-4 text-amber-600" aria-hidden="true" />
          </div>
          <p className="mt-2 font-display text-3xl font-bold text-amber-600">{pendingCount}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">In Progress</span>
            <Compass className="h-4 w-4 text-sky-600" aria-hidden="true" />
          </div>
          <p className="mt-2 font-display text-3xl font-bold text-sky-600">{inProgressCount}</p>
        </div>
      </section>

      {submittedTicket && (
        <div role="status" className="mt-6 rounded-2xl border border-emerald-300 bg-emerald-50 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-bold text-emerald-900">
                Complaint Registered Successfully! Tracking ID:{' '}
                <span className="font-mono text-base underline">{submittedTicket.tracking_id}</span>
              </p>
              <p className="mt-1 text-xs text-emerald-800">
                Priority scored as <strong>{submittedTicket.priority}</strong> ({submittedTicket.priority_score}/100) in{' '}
                {submittedTicket.ward_name || 'assigned ward'}.
              </p>
            </div>
            <Link
              to={`/complaints/${submittedTicket.id}`}
              className="rounded-xl bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800"
            >
              Open Complaint Timeline
            </Link>
          </div>
        </div>
      )}

      {/* Main Workspace: Submission Form + Map / Nearby Issues */}
      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-7">
          <h2 className="font-display text-xl font-bold text-navy-900">Report a New Civic Issue</h2>
          <p className="mt-1 text-xs text-slate-500">
            Upload a photograph for AI categorization, verify GPS coordinates on the map, and check nearby duplicates.
          </p>

          {submitError && (
            <div role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {submitError}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-5">
            {/* 1. Image Upload & AI Prediction */}
            <div>
              <label htmlFor="issue-photo" className="block text-sm font-semibold text-slate-800">
                1. Issue Photograph (AI Analysis)
              </label>
              <div className="mt-2 flex flex-col gap-4 sm:flex-row sm:items-center">
                <label
                  htmlFor="issue-photo"
                  className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-5 py-4 text-sm font-medium text-slate-700 transition hover:border-sky-500 hover:bg-sky-50/40"
                >
                  <Camera className="h-5 w-5 text-sky-600" aria-hidden="true" />
                  <span>{classifying ? 'Analyzing image...' : 'Choose or Capture Photo'}</span>
                  <input
                    id="issue-photo"
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={handleImageChange}
                    className="sr-only"
                  />
                </label>
                {imagePreview && (
                  <img
                    src={imagePreview}
                    alt="Uploaded civic issue preview"
                    className="h-20 w-28 rounded-xl border border-slate-200 object-cover"
                  />
                )}
              </div>

              {classifying && (
                <div className="mt-3 flex items-center gap-2 text-xs font-medium text-sky-700">
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Running FastAPI computer vision classification &amp; embedding extraction...
                </div>
              )}

              {aiResult && (
                <div className="mt-3 rounded-xl border border-sky-200 bg-sky-50/60 p-4 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 font-bold text-navy-900">
                      <Sparkles className="h-4 w-4 text-sky-600" aria-hidden="true" />
                      AI Predicted: {aiResult.predicted_category} ({Math.round(aiResult.confidence * 100)}% confidence)
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        aiResult.is_production_model ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      {aiResult.model_mode}
                    </span>
                  </div>
                  <p className="mt-1.5 text-slate-600">{aiResult.model_notice}</p>
                </div>
              )}
            </div>

            {/* 2. Category Confirmation / Correction */}
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="issue-category" className="block text-sm font-semibold text-slate-800">
                  2. Confirm or Correct Category
                </label>
                <select
                  id="issue-category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
                {category === 'Other' && (
                  <input
                    type="text"
                    required
                    value={customCategory}
                    onChange={(e) => setCustomCategory(e.target.value)}
                    placeholder="Specify complaint category or issue..."
                    className="mt-2 w-full rounded-xl border border-sky-300 bg-sky-50/40 px-3.5 py-2 text-sm focus:border-sky-500 focus:outline-none"
                  />
                )}
              </div>

              <div>
                <label htmlFor="issue-ward" className="block text-sm font-semibold text-slate-800">
                  3. Ward / Locality
                </label>
                {mandal && tgData.localities_by_mandal?.[mandal]?.length > 0 ? (
                  <select
                    id="issue-ward"
                    value={localityName}
                    onChange={(e) => {
                      const loc = e.target.value;
                      setLocalityName(loc);
                      const matchingWard = wards.find((w) => w.name.toLowerCase() === loc.toLowerCase());
                      setWardId(matchingWard ? matchingWard.id : '');
                      handleValidateSelectedLocation(district, mandal, matchingWard?.id || '');
                    }}
                    className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none"
                  >
                    <option value="">Select locality in {mandal} Mandal</option>
                    {tgData.localities_by_mandal[mandal].map((loc) => (
                      <option key={loc} value={loc}>
                        {loc}
                      </option>
                    ))}
                  </select>
                ) : (
                  <select
                    id="issue-ward"
                    value={wardId}
                    onChange={(e) => {
                      const nextWard = e.target.value;
                      setWardId(nextWard);
                      const found = wards.find((w) => w.id === nextWard);
                      setLocalityName(found?.name || '');
                      if (found) setMapCenter([found.center_lat, found.center_lng]);
                      handleValidateSelectedLocation(district, mandal, nextWard);
                    }}
                    className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none"
                  >
                    <option value="">{mandal ? `Select or type locality in ${mandal}` : 'Select District & Mandal or use GPS'}</option>
                    {wards
                      .filter(
                        (w) =>
                          ![
                            'Central Civic Core',
                            'Indiranagar East',
                            'Koramangala South',
                            'Malleshwaram North',
                            'Jayanagar West',
                          ].includes(w.name)
                      )
                      .map((w) => (
                        <option key={w.id} value={w.id}>
                          {w.ward_number} — {w.name}
                        </option>
                      ))}
                  </select>
                )}
              </div>
            </div>

            {/* Telangana District & Mandal (auto-populated by GPS / Map pin or selectable manually) */}
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="issue-district" className="block text-sm font-semibold text-slate-800">
                  District (Telangana)
                </label>
                <select
                  id="issue-district"
                  value={district}
                  onChange={(e) => {
                    const nextDist = e.target.value;
                    const firstMandal = tgData.mandals_by_district?.[nextDist]?.[0] || '';
                    setDistrict(nextDist);
                    setMandal(firstMandal);
                    handleValidateSelectedLocation(nextDist, firstMandal, wardId);
                  }}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none"
                >
                  <option value="">Auto-detect via GPS or select District</option>
                  {(tgData.districts || []).map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="issue-mandal" className="block text-sm font-semibold text-slate-800">
                  Mandal
                </label>
                <select
                  id="issue-mandal"
                  disabled={!district}
                  value={mandal}
                  onChange={(e) => {
                    const nextMandal = e.target.value;
                    setMandal(nextMandal);
                    handleValidateSelectedLocation(district, nextMandal, wardId);
                  }}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none disabled:opacity-60"
                >
                  <option value="">{district ? 'Select Mandal' : 'Select District first'}</option>
                  {(tgData.mandals_by_district?.[district] || []).map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {locValidation && (
              <div
                role={locValidation.status === 'mismatch' ? 'alert' : 'status'}
                className={`rounded-xl border p-3 text-xs font-medium ${
                  locValidation.status === 'verified'
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                    : locValidation.status === 'mismatch'
                      ? 'border-red-300 bg-red-50 text-red-800'
                      : 'border-amber-200 bg-amber-50 text-amber-900'
                }`}
              >
                {locValidation.message}
              </div>
            )}

            {/* 3. Description */}
            <div>
              <label htmlFor="issue-description" className="block text-sm font-semibold text-slate-800">
                4. Issue Description
              </label>
              <textarea
                id="issue-description"
                rows={3}
                required
                minLength={10}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Describe severity, hazards (e.g. near school/hospital, waterlogging, exposed wire), and landmarks..."
                className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-sky-500 focus:outline-none"
              />
            </div>

            {/* 4. GPS + Map Pin Selection */}
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-slate-800">
                  5. GPS Coordinates &amp; Map Pin (Click map to adjust)
                </span>
                <button
                  type="button"
                  disabled={gpsLoading}
                  onClick={handleDetectGps}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-sky-300 bg-sky-50 px-3 py-1.5 text-xs font-semibold text-sky-800 hover:bg-sky-100 disabled:opacity-60"
                >
                  {gpsLoading ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  {gpsLoading ? 'Detecting GPS...' : userGps ? 'Retry My GPS' : 'Use My GPS'}
                </button>
              </div>
              {gpsStatus && <p className="text-xs text-slate-600">{gpsStatus}</p>}
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="lat-input" className="block text-[11px] font-medium text-slate-500">
                    Latitude
                  </label>
                  <input
                    id="lat-input"
                    type="number"
                    step="0.000001"
                    value={coords?.lat ?? ''}
                    placeholder="Use GPS or click map"
                    onChange={(e) => setCoords({ lat: Number(e.target.value), lng: coords?.lng ?? mapCenter[1] })}
                    className="mt-0.5 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                  />
                </div>
                <div>
                  <label htmlFor="lng-input" className="block text-[11px] font-medium text-slate-500">
                    Longitude
                  </label>
                  <input
                    id="lng-input"
                    type="number"
                    step="0.000001"
                    value={coords?.lng ?? ''}
                    placeholder="Use GPS or click map"
                    onChange={(e) => setCoords({ lat: coords?.lat ?? mapCenter[0], lng: Number(e.target.value) })}
                    className="mt-0.5 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 font-mono text-xs"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="address-input" className="block text-[11px] font-medium text-slate-500">
                  Full Issue Address (auto-detected by GPS / map click, or write/edit manually)
                </label>
                <textarea
                  id="address-input"
                  rows={2}
                  value={addressLabel}
                  onChange={(e) => setAddressLabel(e.target.value)}
                  placeholder="Write exact street, colony, landmark, city, and PIN code — or click Use My GPS"
                  className="mt-0.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
              </div>
              <CivicMap
                wards={wards}
                complaints={nearbyComplaints.slice(0, 15)}
                center={coords ? [coords.lat, coords.lng] : mapCenter}
                zoom={coords ? 15 : 13}
                height="260px"
                selectable
                selectedPosition={coords}
                userGps={userGps}
                onSelectLocation={(lat, lng) => applyResolvedLocation(lat, lng, 'Map pin')}
              />
            </div>

            {/* 5. Pre-submit AI Duplicate & Priority Check */}
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-teal-600" aria-hidden="true" />
                  <span className="text-xs font-semibold text-navy-900">
                    AI Duplicate &amp; Priority Check (Optional before submitting)
                  </span>
                </div>
                <button
                  type="button"
                  onClick={runPreSubmitChecks}
                  disabled={checkingDup}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                >
                  {checkingDup ? 'Checking...' : 'Scan Nearby Duplicates & Priority'}
                </button>
              </div>

              {priorityPreview && (
                <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-medium text-slate-600">Suggested Priority:</span>
                  <PriorityBadge priority={priorityPreview.priority} score={priorityPreview.priority_score} />
                  {priorityPreview.factors?.matched_risk_keywords?.length > 0 && (
                    <span className="text-amber-700">
                      (Keywords: {priorityPreview.factors.matched_risk_keywords.join(', ')})
                    </span>
                  )}
                </div>
              )}

              {duplicates.length > 0 && (
                <div className="mt-3 space-y-2">
                  <p className="flex items-center gap-1.5 text-xs font-semibold text-amber-800">
                    <AlertCircle className="h-4 w-4" aria-hidden="true" />
                    Possible matching open complaints nearby (select if yours is a duplicate, or submit as separate):
                  </p>
                  {duplicates.map((d) => (
                    <label
                      key={d.complaint_id}
                      className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-amber-200 bg-white p-2.5 text-xs"
                    >
                      <input
                        type="radio"
                        name="dup-choice"
                        checked={selectedDuplicateId === d.complaint_id}
                        onChange={() => setSelectedDuplicateId(d.complaint_id)}
                        className="mt-0.5"
                      />
                      <div>
                        <span className="font-mono font-bold text-navy-900">{d.tracking_id}</span> &bull;{' '}
                        <span className="font-semibold">{d.category}</span> ({d.distance_meters}m away, match{' '}
                        {Math.round(d.combined_score * 100)}%)
                        <p className="mt-0.5 text-slate-600">{d.description}</p>
                      </div>
                    </label>
                  ))}
                </div>
              )}
            </div>

            <button
              type="submit"
              disabled={submitting || locValidation?.status === 'mismatch'}
              className="w-full rounded-xl bg-navy-900 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-navy-800 disabled:opacity-60"
            >
              {submitting ? 'Submitting Complaint...' : 'Submit Civic Complaint'}
            </button>
          </form>
        </section>

        {/* Right Column: Recent Activity & Nearby Issues */}
        <div className="space-y-6 lg:col-span-5">
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="font-display text-lg font-bold text-navy-900">Your Recent Complaint Activity</h2>
            {loading ? (
              <p className="mt-4 text-sm text-slate-500">Loading complaints...</p>
            ) : myComplaints.length === 0 ? (
              <p className="mt-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-600">
                You have not submitted any complaints yet. Use the form to report an issue.
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                {myComplaints.slice(0, 8).map((c) => (
                  <Link
                    key={c.id}
                    to={`/complaints/${c.id}`}
                    className="block rounded-xl border border-slate-200 p-3.5 transition hover:border-sky-300 hover:bg-slate-50"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-navy-900">{c.tracking_id}</span>
                      <div className="flex items-center gap-1.5">
                        {c.is_grouped_duplicate && (
                          <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                            Grouped Duplicate
                          </span>
                        )}
                        <StatusBadge status={c.status} />
                      </div>
                    </div>
                    <div className="mt-1.5 flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-900">{c.category}</span>
                      <PriorityBadge priority={c.priority} />
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-600">{c.description}</p>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
                      <span>{c.ward_name || 'Civic Ward'}</span>
                      <span>{new Date(c.created_at).toLocaleDateString()}</span>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="font-display text-lg font-bold text-navy-900">Nearby Civic Issues</h2>
            <p className="mt-1 text-xs text-slate-500">Recent active reports around your municipality.</p>
            <div className="mt-3 space-y-2.5">
              {nearbyComplaints.slice(0, 5).map((c) => (
                <Link
                  key={c.id}
                  to={`/complaints/${c.id}`}
                  className="flex items-center gap-3 rounded-xl border border-slate-100 bg-slate-50 p-2.5 hover:border-slate-300"
                >
                  {c.before_image_url && (
                    <img
                      src={resolveAssetUrl(c.before_image_url)}
                      alt={c.category}
                      className="h-12 w-12 shrink-0 rounded-lg object-cover"
                    />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-xs font-semibold text-navy-900">{c.category}</span>
                      <StatusBadge status={c.status} />
                    </div>
                    <p className="truncate text-xs text-slate-600">{c.description}</p>
                  </div>
                </Link>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}

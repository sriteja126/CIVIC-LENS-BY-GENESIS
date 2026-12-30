import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { CheckCircle2, Clock, MapPin, ShieldAlert, Star, Upload } from 'lucide-react';
import { api, resolveAssetUrl } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import CivicMap from '../components/CivicMap';
import { PriorityBadge, SampleDataBadge, StatusBadge } from '../components/StatusBadge';

export default function ComplaintDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [complaint, setComplaint] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Feedback & Escalation state
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const [satisfactory, setSatisfactory] = useState(true);
  const [fbSubmitting, setFbSubmitting] = useState(false);
  const [fbMessage, setFbMessage] = useState('');
  const [escReason, setEscReason] = useState('');
  const [escBusy, setEscBusy] = useState(false);
  const [escMsg, setEscMsg] = useState('');

  // After-resolution photo upload state (for authorized municipal authority / admin)
  const [afterFile, setAfterFile] = useState(null);
  const [afterPreview, setAfterPreview] = useState('');
  const [uploadingAfter, setUploadingAfter] = useState(false);
  const [afterUploadMsg, setAfterUploadMsg] = useState('');
  const [afterUploadErr, setAfterUploadErr] = useState('');

  const handleAfterFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setAfterUploadErr('');
    setAfterUploadMsg('');
    setAfterFile(file);
    setAfterPreview(URL.createObjectURL(file));
  };

  const handleUploadAfterPhoto = async () => {
    if (!afterFile || !complaint) return;
    setUploadingAfter(true);
    setAfterUploadErr('');
    setAfterUploadMsg('');
    try {
      const res = await api.verifyResolution(complaint.id, afterFile);
      setAfterFile(null);
      setAfterPreview('');
      setAfterUploadMsg(`After photograph saved permanently. AI Verdict: ${res.ai_verdict} (SSIM ${res.ssim_score}).`);
      loadComplaint();
    } catch (err) {
      setAfterUploadErr(err.message || 'Failed to upload resolution photograph.');
    } finally {
      setUploadingAfter(false);
    }
  };

  const loadComplaint = () => {
    setLoading(true);
    api
      .getComplaint(id)
      .then((res) => setComplaint(res))
      .catch((err) => setError(err.message || 'Failed to load complaint details.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadComplaint();
  }, [id]);

  const handleFeedback = async (e) => {
    e.preventDefault();
    setFbSubmitting(true);
    setFbMessage('');
    try {
      await api.submitFeedback(complaint.id, {
        rating: Number(rating),
        comment,
        issue_resolved_satisfactorily: satisfactory,
      });
      setFbMessage('Thank you! Your feedback has been recorded.');
      loadComplaint();
    } catch (err) {
      setFbMessage(err.message || 'Could not submit feedback.');
    } finally {
      setFbSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-navy-900 border-t-transparent" />
      </div>
    );
  }

  if (error || !complaint) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error || 'Complaint not found.'}
        </div>
      </div>
    );
  }

  const beforeUrl = resolveAssetUrl(complaint.before_image_url);
  const afterUrl = resolveAssetUrl(complaint.after_image_url);
  const canGiveFeedback =
    user &&
    complaint.status === 'Resolved' &&
    !complaint.feedback &&
    (user.id === complaint.citizen_id || user.role === 'admin');

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="font-mono text-sm font-bold text-navy-900">{complaint.tracking_id}</span>
              <StatusBadge status={complaint.status} />
              <PriorityBadge priority={complaint.priority} score={complaint.priority_score} />
              {complaint.report_count > 1 && (
                <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-bold text-indigo-800">
                  {complaint.report_count} Supporter Reports
                </span>
              )}
              <SampleDataBadge isSample={complaint.is_sample_data} />
            </div>
            <h1 className="mt-2 font-display text-2xl font-bold text-navy-900">{complaint.category}</h1>
            <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-500">
              <MapPin className="h-4 w-4 text-sky-600" aria-hidden="true" />
              {complaint.ward_name || 'Civic Ward'} &bull; {complaint.address_label || `${complaint.latitude}, ${complaint.longitude}`}
            </p>
          </div>
          <div className="text-right text-xs text-slate-500">
            <p>Submitted: {new Date(complaint.created_at).toLocaleString()}</p>
            {complaint.resolved_at && <p className="mt-0.5 text-emerald-700">Resolved: {new Date(complaint.resolved_at).toLocaleString()}</p>}
            {complaint.assigned_department_name && (
              <p className="mt-1 font-semibold text-navy-800">Dept: {complaint.assigned_department_name}</p>
            )}
          </div>
        </div>

        <p className="mt-4 rounded-xl bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">{complaint.description}</p>

        {/* AI Triage Metadata */}
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-200 p-3.5 text-xs">
            <span className="font-semibold text-slate-500">AI Prediction</span>
            <p className="mt-1 text-sm font-semibold text-navy-900">
              {complaint.ai_predicted_category || 'Manual Selection'}{' '}
              {complaint.ai_confidence ? `(${Math.round(complaint.ai_confidence * 100)}%)` : ''}
            </p>
            <p className="mt-0.5 text-[11px] text-slate-500">Mode: {complaint.ai_model_mode || 'N/A'}</p>
          </div>
          <div className="rounded-xl border border-slate-200 p-3.5 text-xs">
            <span className="font-semibold text-slate-500">Priority Scoring Breakdown</span>
            <p className="mt-1 text-sm font-semibold text-navy-900">
              {complaint.priority} ({complaint.priority_score}/100)
            </p>
            {complaint.priority_factors?.matched_risk_keywords?.length > 0 && (
              <p className="mt-0.5 text-[11px] text-amber-700">
                Risk factors: {complaint.priority_factors.matched_risk_keywords.join(', ')}
              </p>
            )}
          </div>
          <div className="rounded-xl border border-slate-200 p-3.5 text-xs">
            <span className="font-semibold text-slate-500">SLA &amp; Escalation Status</span>
            <p className="mt-1 text-sm font-semibold text-navy-900">
              {complaint.is_escalated
                ? `Escalated (#${complaint.escalation_count})`
                : complaint.is_overdue
                  ? 'Overdue'
                  : 'Within SLA'}
            </p>
            {complaint.escalation_reason && (
              <p className="mt-0.5 text-[11px] text-red-700">{complaint.escalation_reason}</p>
            )}
            {user &&
              !['Resolved', 'Rejected'].includes(complaint.status) &&
              (user.id === complaint.citizen_id || user.role === 'admin') && (
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    setEscBusy(true);
                    setEscMsg('');
                    try {
                      await api.escalateComplaint(complaint.id, { reason: escReason });
                      setEscReason('');
                      setEscMsg('Escalated! Responsible authority has been notified.');
                      loadComplaint();
                    } catch (err) {
                      setEscMsg(err.message);
                    } finally {
                      setEscBusy(false);
                    }
                  }}
                  className="mt-2 flex gap-1.5"
                >
                  <input
                    type="text"
                    required
                    minLength={5}
                    value={escReason}
                    onChange={(e) => setEscReason(e.target.value)}
                    placeholder="Escalation reason..."
                    className="flex-1 rounded-md border border-slate-300 px-2 py-1 text-[11px]"
                  />
                  <button
                    type="submit"
                    disabled={escBusy}
                    className="rounded-md bg-red-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-red-700"
                  >
                    Escalate
                  </button>
                </form>
              )}
            {escMsg && <p className="mt-1 text-[11px] font-medium text-teal-700">{escMsg}</p>}
          </div>
        </div>
      </div>

      {/* Before / After Image Comparison & Location Map */}
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-display text-lg font-bold text-navy-900">Photographic Evidence &amp; Verification</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <p className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">Before (Reported)</p>
              {beforeUrl ? (
                <img src={beforeUrl} alt="Reported civic issue before resolution" className="h-48 w-full rounded-xl border border-slate-200 object-cover" />
              ) : (
                <div className="flex h-48 items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 text-xs text-slate-400">
                  No before-photo attached
                </div>
              )}
            </div>
            <div>
              <p className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">After (Resolution)</p>
              {afterPreview ? (
                <img
                  src={afterPreview}
                  alt="Preview of selected resolution photograph"
                  className="h-48 w-full rounded-xl border border-sky-300 object-cover"
                />
              ) : afterUrl ? (
                <img
                  src={afterUrl}
                  alt="Site condition after municipal resolution"
                  className="h-48 w-full rounded-xl border border-slate-200 object-cover"
                />
              ) : (
                <div className="flex h-48 flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-3 text-center text-xs text-slate-500">
                  {user && ['authority', 'admin'].includes(user.role) ? (
                    <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-navy-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800">
                      <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                      Upload After Photo
                      <input
                        type="file"
                        accept="image/png,image/jpeg,image/webp"
                        onChange={handleAfterFileSelect}
                        className="sr-only"
                      />
                    </label>
                  ) : (
                    <span>Pending resolution photograph</span>
                  )}
                </div>
              )}

              {/* Authorized officer upload / replace controls */}
              {user && ['authority', 'admin'].includes(user.role) && (
                <div className="mt-2.5 flex flex-wrap items-center gap-2">
                  {afterPreview ? (
                    <>
                      <button
                        type="button"
                        disabled={uploadingAfter}
                        onClick={handleUploadAfterPhoto}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-700 disabled:opacity-60"
                      >
                        <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                        {uploadingAfter ? 'Uploading...' : 'Save & Upload After Photo'}
                      </button>
                      <button
                        type="button"
                        disabled={uploadingAfter}
                        onClick={() => {
                          setAfterFile(null);
                          setAfterPreview('');
                        }}
                        className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100"
                      >
                        Cancel
                      </button>
                    </>
                  ) : (
                    afterUrl && (
                      <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50">
                        <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                        Replace After Photo
                        <input
                          type="file"
                          accept="image/png,image/jpeg,image/webp"
                          onChange={handleAfterFileSelect}
                          className="sr-only"
                        />
                      </label>
                    )
                  )}
                </div>
              )}
              {afterUploadMsg && <p className="mt-1.5 text-xs font-medium text-emerald-700">{afterUploadMsg}</p>}
              {afterUploadErr && <p className="mt-1.5 text-xs font-medium text-red-700">{afterUploadErr}</p>}
            </div>
          </div>

          {complaint.verifications?.length > 0 && (
            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-navy-900">
                  AI Verification Verdict: {complaint.verifications[0].ai_verdict}
                </span>
                <span className="rounded-full bg-white px-2 py-0.5 font-mono text-[11px] text-slate-600">
                  SSIM: {complaint.verifications[0].ssim_score}
                </span>
              </div>
              <p className="mt-1.5 text-slate-600">{complaint.verifications[0].ai_notes}</p>
              <p className="mt-1.5 font-semibold text-emerald-700">
                {complaint.verifications[0].human_confirmed
                  ? '✓ Human officer confirmed resolution'
                  : '⏳ Awaiting human officer confirmation'}
              </p>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="mb-4 font-display text-lg font-bold text-navy-900">Geospatial Location</h2>
          <CivicMap
            complaints={[complaint]}
            center={[complaint.latitude, complaint.longitude]}
            zoom={15}
            height="270px"
          />
        </div>
      </div>

      {/* Activity Timeline & Citizen Feedback */}
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-display text-lg font-bold text-navy-900">Audit &amp; Status Timeline</h2>
          <ol className="mt-4 space-y-4 border-l-2 border-slate-200 pl-4">
            {(complaint.status_history || []).map((item) => (
              <li key={item.id} className="relative">
                <span className="absolute -left-[22px] top-1 flex h-3 w-3 rounded-full bg-navy-900 ring-4 ring-white" />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <StatusBadge status={item.new_status} />
                  <span className="flex items-center gap-1 text-[11px] text-slate-500">
                    <Clock className="h-3 w-3" aria-hidden="true" />
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="mt-1 text-xs font-semibold text-slate-800">{item.changed_by_name || 'System'}</p>
                {item.note && <p className="mt-0.5 text-xs text-slate-600">{item.note}</p>}
              </li>
            ))}
          </ol>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="font-display text-lg font-bold text-navy-900">Citizen Resolution Feedback</h2>
          {complaint.feedback ? (
            <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
              <div className="flex items-center gap-1 text-amber-500">
                {Array.from({ length: complaint.feedback.rating }).map((_, i) => (
                  <Star key={i} className="h-4 w-4 fill-amber-400" aria-hidden="true" />
                ))}
                <span className="ml-2 text-xs font-semibold text-slate-700">{complaint.feedback.rating}/5</span>
              </div>
              <p className="mt-2 text-sm text-slate-800">{complaint.feedback.comment || 'No written comment.'}</p>
              <p className="mt-2 text-xs font-medium text-emerald-700">
                <CheckCircle2 className="mr-1 inline h-3.5 w-3.5" aria-hidden="true" />
                {complaint.feedback.issue_resolved_satisfactorily
                  ? 'Citizen confirmed satisfactory resolution'
                  : 'Citizen reported ongoing concern'}
              </p>
            </div>
          ) : canGiveFeedback ? (
            <form onSubmit={handleFeedback} className="mt-4 space-y-4">
              <div>
                <label htmlFor="fb-rating" className="block text-xs font-semibold text-slate-700">
                  Satisfaction Rating (1–5)
                </label>
                <select
                  id="fb-rating"
                  value={rating}
                  onChange={(e) => setRating(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value={5}>5 — Fully Resolved</option>
                  <option value={4}>4 — Good</option>
                  <option value={3}>3 — Acceptable</option>
                  <option value={2}>2 — Incomplete</option>
                  <option value={1}>1 — Unsatisfactory</option>
                </select>
              </div>
              <div>
                <label htmlFor="fb-comment" className="block text-xs font-semibold text-slate-700">
                  Comments
                </label>
                <textarea
                  id="fb-comment"
                  rows={3}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="Share how well the issue was resolved on site..."
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={satisfactory}
                  onChange={(e) => setSatisfactory(e.target.checked)}
                />
                Issue resolved satisfactorily on ground
              </label>
              <button
                type="submit"
                disabled={fbSubmitting}
                className="rounded-xl bg-navy-900 px-5 py-2 text-sm font-semibold text-white hover:bg-navy-800"
              >
                {fbSubmitting ? 'Submitting...' : 'Submit Feedback'}
              </button>
              {fbMessage && <p className="text-xs font-medium text-teal-700">{fbMessage}</p>}
            </form>
          ) : (
            <div className="mt-4 flex items-start gap-2 rounded-xl bg-slate-50 p-4 text-xs text-slate-600">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
              Feedback is unlocked for the reporting citizen once the complaint status becomes Resolved.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

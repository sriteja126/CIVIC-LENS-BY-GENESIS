const STATUS_STYLES = {
  Submitted: 'bg-slate-100 text-slate-700 border-slate-300',
  'Under Verification': 'bg-sky-50 text-sky-800 border-sky-200',
  Assigned: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  'In Progress': 'bg-amber-50 text-amber-800 border-amber-200',
  Resolved: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  Rejected: 'bg-rose-50 text-rose-800 border-rose-200',
};

const PRIORITY_STYLES = {
  Low: 'bg-slate-100 text-slate-700 border-slate-200',
  Medium: 'bg-sky-50 text-sky-700 border-sky-200',
  High: 'bg-amber-50 text-amber-800 border-amber-300',
  Critical: 'bg-red-50 text-red-700 border-red-300 font-semibold',
};

export function StatusBadge({ status }) {
  const cls = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      {status}
    </span>
  );
}

export function PriorityBadge({ priority, score }) {
  const cls = PRIORITY_STYLES[priority] || 'bg-slate-100 text-slate-700 border-slate-200';
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs ${cls}`}>
      <span>{priority}</span>
      {score !== undefined && score !== null && <span className="opacity-75">({Math.round(score)})</span>}
    </span>
  );
}

export function SampleDataBadge({ isSample }) {
  if (!isSample) return null;
  return (
    <span
      title="Demonstration baseline record"
      className="inline-flex items-center rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-amber-700"
    >
      Sample Data
    </span>
  );
}

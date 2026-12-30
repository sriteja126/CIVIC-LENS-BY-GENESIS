import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Compass, MapPin } from 'lucide-react';
import { api } from '../lib/api';
import CivicMap from '../components/CivicMap';

export default function LiveMapPage() {
  const navigate = useNavigate();
  const [complaints, setComplaints] = useState([]);
  const [wards, setWards] = useState([]);
  const [category, setCategory] = useState('');
  const [status, setStatus] = useState('');
  const [userGps, setUserGps] = useState(null);
  const [gpsNotice, setGpsNotice] = useState('');

  useEffect(() => {
    api.referenceData().then((res) => setWards(res.wards || []));
  }, []);

  useEffect(() => {
    api.listComplaints({ category, status, limit: 200 }).then((res) => setComplaints(res.complaints || []));
  }, [category, status]);

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setGpsNotice('Browser geolocation unavailable.');
      return;
    }
    setGpsNotice('Requesting GPS permission...');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setUserGps({ lat: pos.coords.latitude, lng: pos.coords.longitude });
        setGpsNotice('Centered on your current GPS location.');
      },
      (err) => setGpsNotice(`GPS permission declined or unavailable (${err.message}).`),
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-navy-900 sm:text-3xl">Interactive Civic Issue Map</h1>
          <p className="mt-1 text-sm text-slate-600">
            Explore OpenStreetMap ward boundaries and click any complaint marker to view its full resolution timeline.
          </p>
        </div>
        <button
          type="button"
          onClick={handleUseGps}
          className="inline-flex items-center gap-2 rounded-xl border border-sky-300 bg-sky-50 px-4 py-2 text-xs font-semibold text-sky-900 hover:bg-sky-100"
        >
          <Compass className="h-4 w-4" aria-hidden="true" />
          Locate Nearby Issues (GPS)
        </button>
      </div>

      {gpsNotice && <p className="mt-2 text-xs text-slate-600">{gpsNotice}</p>}

      <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm">
        <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-600">
          <MapPin className="h-4 w-4 text-sky-600" aria-hidden="true" />
          Map Filters:
        </span>
        <select
          aria-label="Filter map by category"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
        >
          <option value="">All Issue Categories</option>
          <option value="Pothole">Pothole</option>
          <option value="Garbage Overflow">Garbage Overflow</option>
          <option value="Damaged Streetlight">Damaged Streetlight</option>
          <option value="Drainage Problem">Drainage Problem</option>
          <option value="Other">Other</option>
        </select>
        <select
          aria-label="Filter map by status"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
        >
          <option value="">All Statuses</option>
          <option value="Submitted">Submitted</option>
          <option value="Under Verification">Under Verification</option>
          <option value="Assigned">Assigned</option>
          <option value="In Progress">In Progress</option>
          <option value="Resolved">Resolved</option>
        </select>
        <span className="ml-auto text-xs font-medium text-slate-500">{complaints.length} complaints plotted</span>
      </div>

      <div className="mt-4">
        <CivicMap
          complaints={complaints}
          wards={wards}
          height="560px"
          userGps={userGps}
          center={userGps ? [userGps.lat, userGps.lng] : [17.4508, 78.6815]}
          zoom={userGps ? 14 : 12}
          onSelectComplaint={(c) => navigate(`/complaints/${c.id}`)}
        />
      </div>
    </div>
  );
}

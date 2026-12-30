import { useEffect } from 'react';
import { CircleMarker, GeoJSON, MapContainer, Popup, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet';
import { PriorityBadge, StatusBadge } from './StatusBadge';

const CATEGORY_COLORS = {
  Pothole: '#dc2626',
  'Garbage Overflow': '#d97706',
  'Damaged Streetlight': '#0ea5e9',
  'Drainage Problem': '#0d9488',
};

function MapRecenter({ center, zoom }) {
  const map = useMap();
  useEffect(() => {
    if (center && center[0] && center[1]) {
      map.setView(center, zoom || map.getZoom(), { animate: true });
    }
  }, [center?.[0], center?.[1]]);
  return null;
}

function LocationPickerHandler({ onSelectLocation }) {
  useMapEvents({
    click(e) {
      if (onSelectLocation) {
        onSelectLocation(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
      }
    },
  });
  return null;
}

export default function CivicMap({
  complaints = [],
  wards = [],
  center = [17.4508, 78.6815],
  zoom = 12,
  height = '440px',
  selectable = false,
  selectedPosition = null,
  onSelectLocation = null,
  userGps = null,
  onSelectComplaint = null,
}) {
  return (
    <div className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-100" style={{ height }}>
      <MapContainer center={center} zoom={zoom} style={{ height: '100%', width: '100%' }} scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <MapRecenter center={selectedPosition ? [selectedPosition.lat, selectedPosition.lng] : center} zoom={zoom} />
        {selectable && <LocationPickerHandler onSelectLocation={onSelectLocation} />}

        {/* Ward Boundary Polygons */}
        {wards
          .filter((w) => w.boundary_geojson)
          .map((w) => (
            <GeoJSON
              key={w.id}
              data={w.boundary_geojson}
              style={{
                color: '#153458',
                weight: 1.5,
                dashArray: '4 4',
                fillColor: '#0ea5e9',
                fillOpacity: 0.06,
              }}
            >
              <Tooltip sticky>
                <span className="text-xs font-semibold">
                  {w.ward_number}: {w.name}
                </span>
              </Tooltip>
            </GeoJSON>
          ))}

        {/* User GPS marker (only shown after user grants permission) */}
        {userGps && (
          <CircleMarker
            center={[userGps.lat, userGps.lng]}
            radius={9}
            pathOptions={{ color: '#0b1e36', fillColor: '#38bdf8', fillOpacity: 0.9, weight: 3 }}
          >
            <Tooltip permanent={false}>Your GPS Location</Tooltip>
          </CircleMarker>
        )}

        {/* Selected pin when creating a complaint */}
        {selectedPosition && (
          <CircleMarker
            center={[selectedPosition.lat, selectedPosition.lng]}
            radius={10}
            pathOptions={{ color: '#ffffff', fillColor: '#0b1e36', fillOpacity: 1, weight: 3 }}
          >
            <Tooltip permanent direction="top">
              Selected Report Location
            </Tooltip>
          </CircleMarker>
        )}

        {/* Complaint markers */}
        {complaints.map((c) => {
          const color = CATEGORY_COLORS[c.category] || '#153458';
          return (
            <CircleMarker
              key={c.id}
              center={[c.latitude, c.longitude]}
              radius={c.status === 'Resolved' ? 6 : 8}
              pathOptions={{
                color: '#ffffff',
                weight: 2,
                fillColor: color,
                fillOpacity: c.status === 'Resolved' ? 0.55 : 0.9,
              }}
            >
              <Popup minWidth={230}>
                <div className="space-y-2 py-0.5 text-slate-800">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-navy-900">{c.tracking_id}</span>
                    <StatusBadge status={c.status} />
                  </div>
                  <p className="text-xs font-semibold text-slate-900">{c.category}</p>
                  <p className="line-clamp-2 text-xs text-slate-600">{c.description}</p>
                  <div className="flex items-center justify-between gap-2 pt-1">
                    <PriorityBadge priority={c.priority} />
                    <span className="text-[11px] text-slate-500">{c.ward_name || 'Civic Ward'}</span>
                  </div>
                  {onSelectComplaint && (
                    <button
                      type="button"
                      onClick={() => onSelectComplaint(c)}
                      className="mt-1 w-full rounded-md bg-navy-900 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-navy-800"
                    >
                      View Details
                    </button>
                  )}
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>

      {/* Legend */}
      <div className="pointer-events-auto absolute bottom-3 left-3 z-[400] flex flex-wrap items-center gap-2.5 rounded-lg border border-slate-200 bg-white/95 px-3 py-1.5 text-[11px] shadow-sm">
        {Object.entries(CATEGORY_COLORS).map(([cat, col]) => (
          <span key={cat} className="flex items-center gap-1.5 font-medium text-slate-700">
            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: col }} />
            {cat}
          </span>
        ))}
      </div>
    </div>
  );
}

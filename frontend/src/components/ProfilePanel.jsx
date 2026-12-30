import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { api } from '../lib/api';
import { useAuth } from '../context/AuthContext';

export default function ProfilePanel() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const loadNotifications = async () => {
    try {
      const res = await api.notifications();
      setNotifications(res.notifications || []);
      setUnreadCount(res.unread_count || 0);
    } catch {
      // silent
    }
  };

  useEffect(() => {
    if (user) loadNotifications();
  }, [user?.id]);

  if (!user) return null;

  const initials = (user.full_name || 'U')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const handleMarkAllRead = async () => {
    await api.markAllNotificationsRead();
    loadNotifications();
  };

  return (
    <div className="relative flex items-center gap-2.5">
      {/* Notifications Bell */}
      <div className="relative">
        <button
          type="button"
          onClick={() => {
            setNotifOpen((prev) => !prev);
            if (!notifOpen) loadNotifications();
          }}
          aria-label="Toggle notifications"
          className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100"
        >
          <Bell className="h-4 w-4" aria-hidden="true" />
          {unreadCount > 0 && (
            <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
              {unreadCount}
            </span>
          )}
        </button>

        {notifOpen && (
          <div className="absolute right-0 z-50 mt-2 w-80 rounded-2xl border border-slate-200 bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
              <span className="text-xs font-bold text-navy-900">Notifications</span>
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleMarkAllRead}
                  className="text-[11px] font-semibold text-sky-700 hover:underline"
                >
                  Mark all read
                </button>
              )}
            </div>
            <div className="max-h-72 divide-y divide-slate-100 overflow-y-auto">
              {notifications.length === 0 ? (
                <p className="p-4 text-center text-xs text-slate-500">No notifications yet.</p>
              ) : (
                notifications.map((n) => (
                  <div key={n.id} className={`p-3 text-xs ${n.is_read ? 'bg-white' : 'bg-sky-50/60'}`}>
                    <p className="font-semibold text-slate-900">{n.title}</p>
                    <p className="mt-0.5 text-slate-600">{n.message}</p>
                    <p className="mt-1 text-[10px] text-slate-400">
                      {new Date(n.created_at).toLocaleString()}
                    </p>
                  </div>
                ))
              )}
            </div>
          </div>
        )}
      </div>

      {/* Clicking profile opens the full-size /profile page */}
      <button
        type="button"
        onClick={() => {
          setNotifOpen(false);
          navigate('/profile');
        }}
        title="Open full profile page"
        className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 transition hover:border-sky-300 hover:bg-slate-100"
      >
        <div className="flex h-7 w-7 items-center justify-center rounded-full bg-navy-900 text-xs font-bold text-white">
          {initials}
        </div>
        <div className="hidden text-left sm:block">
          <p className="max-w-[140px] truncate text-xs font-semibold leading-none text-slate-900">{user.full_name}</p>
          <p className="mt-0.5 text-[10px] uppercase tracking-wider text-slate-500">{user.role}</p>
        </div>
      </button>
    </div>
  );
}

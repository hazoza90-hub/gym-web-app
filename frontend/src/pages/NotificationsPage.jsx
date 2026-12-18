import React, { useEffect, useState } from 'react';
import { Bell, Mail, MessageSquare, Smartphone, RefreshCw } from 'lucide-react';
import { apiFetch } from '../api';

const CHANNELS = ['ALL', 'SMS', 'EMAIL', 'PUSH'];

export default function NotificationsPage({ lang }) {
  const [channel, setChannel] = useState('ALL');
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadNotifications = async (selected = channel) => {
    setLoading(true);
    setError('');
    try {
      const data = await apiFetch(`/notifications?channel=${encodeURIComponent(selected)}`);
      setItems(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotifications(channel);
  }, [channel]);

  const iconForChannel = (ch) => {
    if (ch === 'SMS') return <MessageSquare className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />;
    if (ch === 'EMAIL') return <Mail className="w-4 h-4 text-blue-600 dark:text-blue-400" />;
    return <Smartphone className="w-4 h-4 text-amber-600 dark:text-amber-400" />;
  };

  return (
    <div className="space-y-6">
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#0F2A6B]/10 dark:bg-blue-900/40 flex items-center justify-center text-[#0F2A6B] dark:text-blue-300">
              <Bell className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                {lang === 'ar' ? 'سجل خدمة الإشعارات (SMS / Email / Push)' : 'NotificationService Inbox (SMS / Email / Push)'}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {lang === 'ar'
                  ? 'جميع التنبيهات المولدة من الترحيب، الدفع، قائمة الانتظار، وتنبيهات انتهاء العضوية'
                  : 'Delivered alerts from onboarding, payment receipts, waitlist promotions, and 7d/3d expiration checks'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {CHANNELS.map((ch) => (
              <button
                key={ch}
                onClick={() => setChannel(ch)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                  channel === ch
                    ? 'bg-[#0F2A6B] text-white'
                    : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'
                }`}
              >
                {ch}
              </button>
            ))}
            <button
              onClick={() => loadNotifications(channel)}
              className="p-2 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700"
              title="Refresh"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="p-8 text-center text-sm text-slate-500 dark:text-slate-400">
          {lang === 'ar' ? 'جاري التحميل...' : 'Loading notifications...'}
        </div>
      ) : items.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-10 text-center text-sm text-slate-500 dark:text-slate-400">
          {lang === 'ar' ? 'لا توجد إشعارات في هذه القناة بعد.' : 'No notifications found for this channel.'}
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div
              key={item.notif_id}
              className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-4 shadow-sm flex items-start justify-between gap-4"
            >
              <div className="flex items-start gap-3">
                <div className="mt-0.5 p-2 rounded-lg bg-slate-100 dark:bg-slate-800">
                  {iconForChannel(item.channel)}
                </div>
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold px-2 py-0.5 rounded bg-[#0F2A6B]/10 text-[#0F2A6B] dark:bg-blue-900/50 dark:text-blue-300">
                      {item.channel}
                    </span>
                    <span className="text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                      {item.category}
                    </span>
                    <span className="text-xs text-slate-500 dark:text-slate-400 font-mono">
                      → {item.recipient_contact}
                    </span>
                  </div>
                  <p className="text-sm text-slate-800 dark:text-slate-200">{item.message}</p>
                </div>
              </div>
              <span className="text-xs text-slate-400 whitespace-nowrap font-mono">
                {new Date(item.created_at).toLocaleString()}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

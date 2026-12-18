import React, { useEffect, useState } from 'react';
import { CalendarPlus, ClipboardCheck, CheckCircle2, AlertTriangle, Send, Dumbbell } from 'lucide-react';
import { apiFetch } from '../api';

export default function TrainerPortal({ t, lang }) {
  const [classes, setClasses] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [selectedClassId, setSelectedClassId] = useState('');
  const [roster, setRoster] = useState(null);
  const [toast, setToast] = useState(null);
  const [busy, setBusy] = useState(false);

  const defaultSlot = () => {
    const d = new Date(Date.now() + 86400000 * 3);
    d.setMinutes(0, 0, 0);
    return d.toISOString().slice(0, 16);
  };

  const [form, setForm] = useState({
    title: '',
    category: 'CrossFit',
    room_id: '',
    schedule_slot: defaultSlot(),
    max_seats: 12,
    fee: 0,
    is_pt_session: false,
    repeat_weeks: 1,
  });

  async function loadAll() {
    try {
      const [cls, fac] = await Promise.all([apiFetch('/classes'), apiFetch('/facility')]);
      setClasses(cls);
      setRooms(fac.rooms || []);
      if (fac.rooms?.length && !form.room_id) setForm((f) => ({ ...f, room_id: fac.rooms[0].room_id }));
      if (cls.length && !selectedClassId) {
        const pt = cls.find((c) => c.is_pt_session) || cls[0];
        setSelectedClassId(pt.class_id);
        loadRoster(pt.class_id);
      }
    } catch (e) {
      setToast({ ok: false, msg: e.message });
    }
  }

  async function loadRoster(cid) {
    if (!cid) return;
    try {
      const r = await apiFetch(`/classes/${cid}/roster`);
      setRoster(r);
    } catch (e) {
      setToast({ ok: false, msg: e.message });
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleSchedule(e) {
    e.preventDefault();
    setBusy(true);
    setToast(null);
    try {
      const res = await apiFetch('/classes', {
        method: 'POST',
        body: {
          ...form,
          room_id: Number(form.room_id),
          max_seats: Number(form.max_seats),
          fee: Number(form.fee),
          repeat_weeks: Number(form.repeat_weeks),
        },
      });
      setToast({ ok: true, msg: res.message });
      setForm({ ...form, title: '' });
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleMark(bookingId, statusVal) {
    setBusy(true);
    setToast(null);
    try {
      const res = await apiFetch(`/classes/${selectedClassId}/attendance`, {
        method: 'POST',
        body: { booking_id: bookingId, status: statusVal },
      });
      setToast({
        ok: !res.warning,
        msg: res.warning || `Marked ${res.attendance}${res.pt_deducted ? ` · 1 PT Session Deducted (Remaining: ${res.remaining_pt})` : ''}`,
      });
      await loadRoster(selectedClassId);
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleFinishSession() {
    setBusy(true);
    try {
      const res = await apiFetch(`/classes/${selectedClassId}/finish`, { method: 'POST' });
      setToast({ ok: true, msg: res.message });
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      {toast && (
        <div className={`p-4 rounded-xl border text-sm font-medium flex items-center gap-2 ${
          toast.ok
            ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/50 dark:border-emerald-800 dark:text-emerald-200'
            : 'bg-red-50 border-red-200 text-red-800 dark:bg-red-950/50 dark:border-red-800 dark:text-red-200'
        }`}>
          {toast.ok ? <CheckCircle2 className="w-5 h-5 shrink-0" /> : <AlertTriangle className="w-5 h-5 shrink-0" />}
          <span>{toast.msg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* UC-5: Schedule Fitness Class */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6">
          <h2 className="text-lg font-bold text-[#0F2A6B] dark:text-white mb-4 flex items-center gap-2">
            <CalendarPlus className="w-5 h-5" />
            {t.scheduleClass} (UC-5 · FR-3.1)
          </h2>
          <form onSubmit={handleSchedule} className="space-y-3">
            <input
              required
              placeholder="Class Title (e.g., Sunset CrossFit)"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm">
                <option value="CrossFit">CrossFit</option>
                <option value="Yoga">Yoga</option>
                <option value="Spinning">Spinning</option>
                <option value="PT">Personal Training (PT)</option>
              </select>
              <select value={form.room_id} onChange={(e) => setForm({ ...form, room_id: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm">
                {rooms.map((r) => (
                  <option key={r.room_id} value={r.room_id}>{r.room_name} (Max {r.room_capacity})</option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Date &amp; Time</label>
                <input
                  type="datetime-local"
                  value={form.schedule_slot}
                  onChange={(e) => setForm({ ...form, schedule_slot: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Seat Capacity</label>
                <input
                  type="number" min="1" max="50"
                  value={form.max_seats}
                  onChange={(e) => setForm({ ...form, max_seats: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 items-center">
              <div>
                <label className="block text-xs font-semibold mb-1">Add-on Fee (EGP, 0 = Included)</label>
                <input
                  type="number" min="0"
                  value={form.fee}
                  onChange={(e) => setForm({ ...form, fee: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Repeat Weekly (Weeks)</label>
                <input
                  type="number" min="1" max="12"
                  value={form.repeat_weeks}
                  onChange={(e) => setForm({ ...form, repeat_weeks: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs font-semibold cursor-pointer">
              <input
                type="checkbox"
                checked={form.is_pt_session}
                onChange={(e) => setForm({ ...form, is_pt_session: e.target.checked })}
              />
              Auto-deduct 1 PT Session upon PRESENT check-in (FR-3.3)
            </label>
            <button type="submit" disabled={busy} className="w-full py-2.5 rounded-xl bg-[#0F2A6B] hover:bg-[#1E3A8A] text-white font-semibold text-sm cursor-pointer">
              Publish Fitness Class Schedule
            </button>
          </form>
        </div>

        {/* Figure 7.4: Trainer Roster Attendance Loop & PT Session Deduction */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between gap-2 mb-4">
              <h2 className="text-lg font-bold text-[#0F2A6B] dark:text-white flex items-center gap-2">
                <ClipboardCheck className="w-5 h-5" />
                {t.classRoster}
              </h2>
            </div>

            <select
              value={selectedClassId}
              onChange={(e) => { setSelectedClassId(e.target.value); loadRoster(e.target.value); }}
              className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm mb-4"
            >
              {classes.map((c) => (
                <option key={c.class_id} value={c.class_id}>
                  {c.title} ({c.enrolled_count} booked){c.is_pt_session ? ' [PT Deduction]' : ''}
                </option>
              ))}
            </select>

            {roster && (
              <div className="space-y-2.5 max-h-72 overflow-y-auto">
                {roster.roster.length === 0 && (
                  <p className="text-sm text-slate-400">No confirmed bookings in this class yet.</p>
                )}
                {roster.roster.map((row) => (
                  <div key={row.booking_id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-2">
                    <div>
                      <div className="font-bold text-sm">{row.member_name}</div>
                      <div className="text-xs text-slate-500 flex items-center gap-2">
                        <span>{row.phone}</span>
                        <span className="inline-flex items-center gap-0.5 text-emerald-700 dark:text-emerald-400 font-bold">
                          <Dumbbell className="w-3 h-3" /> PT: {row.pt_session_balance}
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      {row.attendance && (
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                          row.attendance === 'PRESENT' ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'
                        }`}>
                          {row.attendance}
                        </span>
                      )}
                      <button
                        disabled={busy}
                        onClick={() => handleMark(row.booking_id, 'PRESENT')}
                        className="px-2.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold cursor-pointer"
                      >
                        {t.present}
                      </button>
                      <button
                        disabled={busy}
                        onClick={() => handleMark(row.booking_id, 'ABSENT')}
                        className="px-2.5 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-bold cursor-pointer"
                      >
                        {t.absent}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {roster && (
            <button
              disabled={busy}
              onClick={handleFinishSession}
              className="mt-4 w-full py-2.5 rounded-xl bg-purple-700 hover:bg-purple-800 text-white font-semibold text-sm flex items-center justify-center gap-2 cursor-pointer"
            >
              <Send className="w-4 h-4" />
              Finish Session &amp; Send Async Summary (Figure 7.4)
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

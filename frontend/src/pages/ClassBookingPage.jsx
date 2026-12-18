import React, { useEffect, useState } from 'react';
import { Calendar, Users, Clock, CreditCard, AlertCircle, CheckCircle2, XCircle } from 'lucide-react';
import { apiFetch } from '../api';

export default function ClassBookingPage({ t, lang }) {
  const [classes, setClasses] = useState([]);
  const [myBookings, setMyBookings] = useState([]);
  const [holdData, setHoldData] = useState(null);
  const [promoCode, setPromoCode] = useState('');
  const [simDecline, setSimDecline] = useState(false);
  const [toast, setToast] = useState(null);
  const [busy, setBusy] = useState(false);

  async function loadAll() {
    try {
      const [cls, bkg] = await Promise.all([apiFetch('/classes'), apiFetch('/bookings/my')]);
      setClasses(cls);
      setMyBookings(bkg);
    } catch (e) {
      setToast({ ok: false, msg: e.message });
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleHold(classId) {
    setBusy(true);
    setToast(null);
    try {
      const res = await apiFetch('/bookings/hold', {
        method: 'POST',
        body: { class_id: classId, promo_code: promoCode || null },
      });
      if (res.is_full) {
        setToast({ ok: false, msg: res.message });
      } else {
        setHoldData(res);
      }
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirmPayment(e) {
    e.preventDefault();
    if (!holdData) return;
    setBusy(true);
    setToast(null);
    try {
      const res = await apiFetch(`/bookings/${holdData.booking_id}/confirm-payment`, {
        method: 'POST',
        body: {
          payment_method: 'CARD_EWALLET',
          promo_code: promoCode || null,
          card_token: 'tok_visa_4242',
          simulate_decline: simDecline,
        },
      });
      if (res.rolled_back) {
        setToast({
          ok: false,
          msg: `Payment Declined → Transactional Rollback executed! Seat hold released (${res.booking_status}). Reason: ${res.reason}`,
        });
      } else {
        setToast({
          ok: true,
          msg: `Booking Confirmed (${res.booking_status})! Receipt: ${res.receipt_no} · Paid: ${res.amount_paid} EGP`,
        });
      }
      setHoldData(null);
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleWaitlist(classId) {
    setBusy(true);
    setToast(null);
    try {
      const res = await apiFetch('/bookings/waitlist', {
        method: 'POST',
        body: { class_id: classId },
      });
      setToast({ ok: true, msg: `Added to Priority Waitlist (Position #${res.waitlist_pos}). Push alert sent!` });
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleCancelBooking(bookingId) {
    setBusy(true);
    try {
      await apiFetch(`/bookings/${bookingId}/cancel`, { method: 'POST' });
      setToast({ ok: true, msg: 'Booking cancelled.' });
      await loadAll();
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
          {toast.ok ? <CheckCircle2 className="w-5 h-5 shrink-0" /> : <AlertCircle className="w-5 h-5 shrink-0" />}
          <span>{toast.msg}</span>
        </div>
      )}

      {/* Active 5-Min Seat Hold Checkout Panel (Figure 5.2 & Figure 7.3) */}
      {holdData && (
        <form onSubmit={handleConfirmPayment} className="bg-amber-50 dark:bg-amber-950/40 border-2 border-amber-400 rounded-2xl p-6 shadow-md">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h3 className="text-lg font-bold text-amber-900 dark:text-amber-200 flex items-center gap-2">
              <Clock className="w-5 h-5" />
              {lang === 'ar'
                ? `مقعد محجوز مؤقتاً لمدة 5 دقائق (${holdData.status}) — ${holdData.class_title}`
                : `5-Minute Temporary Seat Hold (${holdData.status}) — ${holdData.class_title}`}
            </h3>
            <span className="font-mono text-sm font-bold text-amber-800 dark:text-amber-300">
              {holdData.amount_due === 0 ? 'Included in Plan (0 EGP)' : `${holdData.amount_due} ${t.egp}`}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
            <div>
              <label className="block text-xs font-semibold mb-1">{t.promoCode}</label>
              <input
                type="text"
                value={promoCode}
                onChange={(e) => setPromoCode(e.target.value)}
                placeholder="WELCOME10"
                className="w-full px-3 py-2 rounded-xl border border-amber-300 bg-white dark:bg-slate-800 text-sm uppercase"
              />
            </div>
            <div className="flex items-center gap-2 pb-2">
              <input
                id="cls-decline"
                type="checkbox"
                checked={simDecline}
                onChange={(e) => setSimDecline(e.target.checked)}
              />
              <label htmlFor="cls-decline" className="text-xs font-bold text-red-700 dark:text-red-400 cursor-pointer">
                {t.simulateDecline}
              </label>
            </div>
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={busy}
                className="flex-1 py-2.5 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <CreditCard className="w-4 h-4" />
                {lang === 'ar' ? 'تأكيد الحجز' : 'Confirm Booking'}
              </button>
              <button
                type="button"
                onClick={() => { handleCancelBooking(holdData.booking_id); setHoldData(null); }}
                className="py-2.5 px-3 rounded-xl bg-slate-200 dark:bg-slate-700 text-xs font-semibold cursor-pointer"
              >
                {lang === 'ar' ? 'إلغاء' : 'Cancel'}
              </button>
            </div>
          </div>
        </form>
      )}

      {/* Available Classes Grid */}
      <div>
        <h2 className="text-xl font-bold text-[#0F2A6B] dark:text-white mb-4 flex items-center gap-2">
          <Calendar className="w-5 h-5" />
          {t.bookClasses} (UC-1 · FR-3.2)
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {classes.map((c) => (
            <div key={c.class_id} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-2 mb-2">
                  <div>
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-200">
                      {c.category} {c.is_pt_session ? '· PT Deduction' : ''}
                    </span>
                    <h3 className="text-base font-bold text-slate-900 dark:text-white mt-1.5">{c.title}</h3>
                  </div>
                  <span className="text-sm font-bold text-[#0F2A6B] dark:text-blue-300">
                    {c.fee > 0 ? `${c.fee} ${t.egp}` : (lang === 'ar' ? 'ضمن الباقة' : 'Included')}
                  </span>
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400 space-y-1 mb-4">
                  <div>Coach: <strong className="text-slate-700 dark:text-slate-300">{c.trainer_name}</strong> · {c.room_name}</div>
                  <div>Slot: {new Date(c.schedule_slot).toLocaleString()}</div>
                  <div className="flex items-center gap-2">
                    <Users className="w-3.5 h-3.5" />
                    <span>
                      Seats: <strong>{c.enrolled_count}/{c.max_seats}</strong>
                      {c.active_holds > 0 ? ` (${c.active_holds} held)` : ''}
                      {c.waitlist_count > 0 ? ` · ${c.waitlist_count} waitlisted` : ''}
                    </span>
                  </div>
                </div>
              </div>

              {c.is_full ? (
                <button
                  disabled={busy}
                  onClick={() => handleWaitlist(c.class_id)}
                  className="w-full py-2.5 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-sm font-semibold cursor-pointer"
                >
                  {lang === 'ar' ? 'الحصة مكتملة — انضم لقائمة الانتظار' : 'Class Full — Join Waiting List («extend»)'}
                </button>
              ) : (
                <button
                  disabled={busy}
                  onClick={() => handleHold(c.class_id)}
                  className="w-full py-2.5 rounded-xl bg-[#0F2A6B] hover:bg-[#1E3A8A] text-white text-sm font-semibold cursor-pointer"
                >
                  {lang === 'ar' ? 'حجز مقعد (Hold 5 دقائق)' : 'Reserve Seat (5-Min Hold)'}
                </button>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* My Bookings & Waitlist Status */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
        <h3 className="text-base font-bold text-[#0F2A6B] dark:text-white mb-3">
          {lang === 'ar' ? 'حجوزاتي وقائمة الانتظار' : 'My Class Bookings & Waitlist'}
        </h3>
        <div className="space-y-2">
          {myBookings.length === 0 && <p className="text-sm text-slate-400">No class bookings yet.</p>}
          {myBookings.map((b) => (
            <div key={b.booking_id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 flex flex-wrap items-center justify-between gap-2 text-sm">
              <div>
                <div className="font-bold">{b.class_title} <span className="text-xs font-normal text-slate-500">({b.room_name})</span></div>
                <div className="text-xs text-slate-500">{new Date(b.schedule_slot).toLocaleString()} · Coach: {b.trainer_name}</div>
              </div>
              <div className="flex items-center gap-2">
                {b.waitlist_pos && b.status === 'WAITLISTED' && (
                  <span className="text-xs font-bold text-amber-700">Queue #{b.waitlist_pos}</span>
                )}
                {b.attendance && (
                  <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-blue-100 text-blue-800">{b.attendance}</span>
                )}
                <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${
                  b.status === 'CONFIRMED' ? 'bg-emerald-100 text-emerald-800' :
                  b.status === 'WAITLISTED' ? 'bg-amber-100 text-amber-800' :
                  b.status === 'HELD' ? 'bg-blue-100 text-blue-800' :
                  'bg-red-100 text-red-800'
                }`}>
                  {b.status}
                </span>
                {(b.status === 'CONFIRMED' || b.status === 'WAITLISTED') && (
                  <button
                    onClick={() => handleCancelBooking(b.booking_id)}
                    className="text-xs text-red-600 hover:underline font-semibold cursor-pointer flex items-center gap-0.5"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Cancel
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

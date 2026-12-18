import React, { useEffect, useState } from 'react';
import { QrCode, CreditCard, Snowflake, XCircle, CheckCircle2, Dumbbell, Clock, Receipt, Play } from 'lucide-react';
import { apiFetch } from '../api';

export default function MemberDashboard({ t, lang, user, refreshUser }) {
  const [qrData, setQrData] = useState(null);
  const [plans, setPlans] = useState([]);
  const [payments, setPayments] = useState([]);
  const [logs, setLogs] = useState([]);

  const [selectedPlanId, setSelectedPlanId] = useState('');
  const [promoCode, setPromoCode] = useState('');
  const [simDecline, setSimDecline] = useState(false);
  const [freezeDays, setFreezeDays] = useState(7);
  const [cancelReason, setCancelReason] = useState('Personal schedule');
  const [toast, setToast] = useState(null);
  const [busy, setBusy] = useState(false);

  const sub = user?.subscription;

  async function loadAll() {
    try {
      const [q, p, pay, l] = await Promise.all([
        apiFetch(`/members/${user.user_id}/qr`),
        apiFetch('/plans'),
        apiFetch('/payments/my'),
        apiFetch('/gate/logs?limit=12'),
      ]);
      setQrData(q);
      setPlans(p);
      if (p.length && !selectedPlanId) setSelectedPlanId(p[0].plan_id);
      setPayments(pay);
      setLogs(l);
    } catch (e) {
      setToast({ ok: false, msg: e.message });
    }
  }

  useEffect(() => {
    loadAll();
  }, [user.user_id]);

  async function handlePayPlan(e) {
    e.preventDefault();
    setBusy(true);
    setToast(null);
    try {
      const res = await apiFetch('/subscriptions/pay', {
        method: 'POST',
        body: {
          plan_id: Number(selectedPlanId),
          payment_method: 'CARD_EWALLET',
          promo_code: promoCode || null,
          card_token: 'tok_visa_4242',
          simulate_decline: simDecline,
        },
      });
      setToast({
        ok: true,
        msg: `${res.message} Receipt: ${res.receipt_no} · Paid: ${res.total_paid} EGP (Pro-rate credit: ${res.prorated_credit} EGP, Promo: ${res.promo_discount} EGP)`,
      });
      await refreshUser();
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleFreeze() {
    if (!sub) return;
    setBusy(true);
    setToast(null);
    try {
      const res = await apiFetch(`/subscriptions/${sub.subscription_id}/freeze`, {
        method: 'POST',
        body: { days: Number(freezeDays) },
      });
      setToast({ ok: true, msg: res.message });
      await refreshUser();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleUnfreeze() {
    if (!sub) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/subscriptions/${sub.subscription_id}/unfreeze`, { method: 'POST' });
      setToast({ ok: true, msg: res.message });
      await refreshUser();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleCancel() {
    if (!sub) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/subscriptions/${sub.subscription_id}/cancel`, {
        method: 'POST',
        body: { reason: cancelReason },
      });
      setToast({ ok: true, msg: res.message });
      await refreshUser();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  const statusColors = {
    ACTIVE: 'bg-emerald-100 text-emerald-800 border-emerald-300',
    FROZEN: 'bg-amber-100 text-amber-800 border-amber-300',
    EXPIRED: 'bg-red-100 text-red-800 border-red-300',
    CANCELLED: 'bg-slate-200 text-slate-800 border-slate-300',
  };

  return (
    <div className="space-y-6">
      {toast && (
        <div className={`p-4 rounded-xl border text-sm font-medium flex items-center gap-2 ${
          toast.ok
            ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/50 dark:border-emerald-800 dark:text-emerald-200'
            : 'bg-red-50 border-red-200 text-red-800 dark:bg-red-950/50 dark:border-red-800 dark:text-red-200'
        }`}>
          {toast.ok ? <CheckCircle2 className="w-5 h-5 shrink-0" /> : <XCircle className="w-5 h-5 shrink-0" />}
          <span>{toast.msg}</span>
        </div>
      )}

      {/* Top Grid: Digital QR Pass + Subscription Overview */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Digital QR Pass Card (FR-1.3) */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6 flex flex-col items-center text-center">
          <div className="flex items-center gap-2 text-[#0F2A6B] dark:text-blue-300 font-bold text-sm mb-3">
            <QrCode className="w-4 h-4" />
            {lang === 'ar' ? 'بطاقة الدخول الرقمية (QR Pass)' : 'Digital QR Entry Pass (FR-1.3)'}
          </div>
          {qrData?.qr_image && (
            <img src={qrData.qr_image} alt="Member QR" className="w-44 h-44 rounded-xl border border-slate-200 p-2 bg-white shadow-sm" />
          )}
          <div className="mt-3 font-mono text-sm font-bold text-slate-800 dark:text-slate-200 bg-slate-100 dark:bg-slate-800 px-3 py-1 rounded-lg">
            {qrData?.qr_token || user.qr_token}
          </div>
          <p className="text-xs text-slate-500 mt-2">
            {lang === 'ar' ? 'امسح الكود عند بوابة الدخول (استجابة ≤ 1 ثانية)' : 'Present at Turnstile Gate Scanner (Latency ≤ 1.0s)'}
          </p>
        </div>

        {/* Subscription Status + PT & Freeze Balances */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6 flex flex-col justify-between">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="text-xl font-bold text-[#0F2A6B] dark:text-white">{user.full_name}</h2>
                <p className="text-sm text-slate-500">{user.email} · {user.phone}</p>
              </div>
              {sub && (
                <span className={`px-3.5 py-1 rounded-full text-xs font-bold border ${statusColors[sub.status] || ''}`}>
                  {sub.status}
                </span>
              )}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
                <div className="text-xs text-slate-500">{lang === 'ar' ? 'الباقة الحالية' : 'Current Plan'}</div>
                <div className="text-base font-bold text-[#0F2A6B] dark:text-blue-300 mt-0.5">{sub?.plan_name || '—'}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
                <div className="text-xs text-slate-500">{lang === 'ar' ? 'تاريخ الانتهاء' : 'Expires On'}</div>
                <div className="text-base font-bold mt-0.5">{sub?.end_date || '—'}</div>
                <div className="text-[11px] text-slate-500">{sub ? `${sub.days_remaining}d left` : ''}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
                <div className="text-xs text-slate-500 flex items-center gap-1"><Dumbbell className="w-3.5 h-3.5" /> {lang === 'ar' ? 'رصيد حصص PT' : 'PT Balance'}</div>
                <div className="text-base font-bold text-emerald-700 dark:text-emerald-400 mt-0.5">{user.pt_session_balance} {lang === 'ar' ? 'حصة' : 'Sessions'}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
                <div className="text-xs text-slate-500 flex items-center gap-1"><Snowflake className="w-3.5 h-3.5" /> {lang === 'ar' ? 'رصيد التجميد' : 'Freeze Quota'}</div>
                <div className="text-base font-bold text-amber-700 dark:text-amber-400 mt-0.5">{user.freeze_days_remaining} / 30d</div>
              </div>
            </div>
          </div>

          {/* UC-6 Freeze / Unfreeze / Cancel Controls */}
          <div className="pt-4 border-t border-slate-200 dark:border-slate-800 flex flex-wrap items-center gap-3">
            {sub?.status === 'ACTIVE' && (
              <>
                <div className="flex items-center gap-2">
                  <input
                    type="number"
                    min="1"
                    max={user.freeze_days_remaining || 1}
                    value={freezeDays}
                    onChange={(e) => setFreezeDays(e.target.value)}
                    className="w-20 px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                  />
                  <button
                    disabled={busy}
                    onClick={handleFreeze}
                    className="px-3.5 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
                  >
                    <Snowflake className="w-3.5 h-3.5" />
                    {t.freezeMembership}
                  </button>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    value={cancelReason}
                    onChange={(e) => setCancelReason(e.target.value)}
                    placeholder="Reason"
                    className="w-36 px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs"
                  />
                  <button
                    disabled={busy}
                    onClick={handleCancel}
                    className="px-3.5 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
                  >
                    <XCircle className="w-3.5 h-3.5" />
                    {t.cancelMembership}
                  </button>
                </div>
              </>
            )}
            {sub?.status === 'FROZEN' && (
              <button
                disabled={busy}
                onClick={handleUnfreeze}
                className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
              >
                <Play className="w-3.5 h-3.5" />
                {lang === 'ar' ? 'إلغاء التجميد وتفعيل الاشتراك' : 'Unfreeze & Reactivate Membership'}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* UC-4: Pay / Renew / Upgrade Subscription with Promo & Pro-Rated Credit */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6">
        <div className="flex items-center gap-2 mb-4">
          <CreditCard className="w-5 h-5 text-[#0F2A6B] dark:text-blue-400" />
          <h3 className="text-lg font-bold text-[#0F2A6B] dark:text-white">{t.payRenewUpgrade} (UC-4 · FR-4.1, FR-4.3)</h3>
        </div>
        <form onSubmit={handlePayPlan} className="grid grid-cols-1 md:grid-cols-4 gap-4 items-end">
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold mb-1 text-slate-600 dark:text-slate-400">
              {lang === 'ar' ? 'اختر الباقة (الترقية تحسب فرق الأيام تلقائياً)' : 'Select Plan (Upgrades auto-apply pro-rated remaining credit)'}
            </label>
            <select
              value={selectedPlanId}
              onChange={(e) => setSelectedPlanId(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            >
              {plans.map((p) => (
                <option key={p.plan_id} value={p.plan_id}>
                  {p.plan_name} — {p.price} {t.egp} ({p.duration_days}d) · {p.perks}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1 text-slate-600 dark:text-slate-400">{t.promoCode}</label>
            <input
              type="text"
              placeholder="WELCOME10 / STUDENT20"
              value={promoCode}
              onChange={(e) => setPromoCode(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm uppercase"
            />
          </div>
          <button
            type="submit"
            disabled={busy}
            className="py-2.5 px-4 rounded-xl bg-[#0F2A6B] hover:bg-[#1E3A8A] text-white font-semibold text-sm cursor-pointer"
          >
            {lang === 'ar' ? 'دفع وتفعيل بالكارت' : 'Pay by Card / E-Wallet'}
          </button>
          <div className="md:col-span-4 flex items-center gap-2 text-xs text-slate-600 dark:text-slate-400">
            <input
              id="sub-decline"
              type="checkbox"
              checked={simDecline}
              onChange={(e) => setSimDecline(e.target.checked)}
              className="rounded"
            />
            <label htmlFor="sub-decline" className="cursor-pointer font-medium text-red-700 dark:text-red-400">
              {t.simulateDecline}
            </label>
          </div>
        </form>
      </div>

      {/* Bottom Grid: Payment Receipts + Attendance History */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6">
          <div className="flex items-center gap-2 mb-3 font-bold text-[#0F2A6B] dark:text-white">
            <Receipt className="w-4 h-4" />
            {lang === 'ar' ? 'الفواتير والإيصالات الرقمية' : 'Digital Receipts & Invoices'}
          </div>
          <div className="space-y-2.5 max-h-64 overflow-y-auto">
            {payments.length === 0 && <p className="text-sm text-slate-400">No payments yet.</p>}
            {payments.map((p) => (
              <div key={p.payment_id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs">
                <div className="flex justify-between font-bold">
                  <span>{p.receipt_no} · {p.payment_type}</span>
                  <span className="text-emerald-700 dark:text-emerald-400">{p.total_amount} {t.egp}</span>
                </div>
                <div className="text-slate-500 mt-1">
                  {p.line_items.map((li, idx) => `${li.description} (${li.amount} ${t.egp})`).join(' + ')}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6">
          <div className="flex items-center gap-2 mb-3 font-bold text-[#0F2A6B] dark:text-white">
            <Clock className="w-4 h-4" />
            {lang === 'ar' ? 'سجل الحضور على البوابة' : 'My Gate Attendance History'}
          </div>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {logs.length === 0 && <p className="text-sm text-slate-400">No gate logs yet.</p>}
            {logs.map((l) => (
              <div key={l.log_id} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs">
                <div>
                  <div className="font-semibold">{l.access_method} · {l.gate_id}</div>
                  <div className="text-slate-500">{l.reason}</div>
                </div>
                <span className={`px-2 py-0.5 rounded-full font-bold ${l.granted ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'}`}>
                  {l.granted ? 'GRANTED' : 'DENIED'}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

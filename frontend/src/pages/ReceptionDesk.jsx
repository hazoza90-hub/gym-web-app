import React, { useEffect, useState } from 'react';
import { UserPlus, Search, CheckCircle2, AlertTriangle, Snowflake, XCircle, Banknote, QrCode } from 'lucide-react';
import { apiFetch } from '../api';

export default function ReceptionDesk({ t, lang, refreshFacility }) {
  const [members, setMembers] = useState([]);
  const [plans, setPlans] = useState([]);
  const [logs, setLogs] = useState([]);
  const [search, setSearch] = useState('');
  const [toast, setToast] = useState(null);
  const [newQR, setNewQR] = useState(null);
  const [busy, setBusy] = useState(false);

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    national_id: '',
    emergency_contact: '',
    plan_id: '',
    payment_method: 'CASH',
    promo_code: '',
  });

  const [cashTarget, setCashTarget] = useState(null);
  const [cashPlanId, setCashPlanId] = useState('');
  const [cashPromo, setCashPromo] = useState('');

  async function loadAll(q = search) {
    try {
      const [m, p, l] = await Promise.all([
        apiFetch(`/members${q ? `?search=${encodeURIComponent(q)}` : ''}`),
        apiFetch('/plans'),
        apiFetch('/gate/logs?limit=15'),
      ]);
      setMembers(m);
      setPlans(p);
      if (p.length && !form.plan_id) setForm((f) => ({ ...f, plan_id: p[0].plan_id }));
      if (p.length && !cashPlanId) setCashPlanId(p[0].plan_id);
      setLogs(l);
    } catch (e) {
      setToast({ ok: false, msg: e.message });
    }
  }

  useEffect(() => {
    loadAll('');
  }, []);

  async function handleManualCheckIn(query) {
    setBusy(true);
    setToast(null);
    try {
      const res = await apiFetch('/gate/manual-checkin', {
        method: 'POST',
        body: { query: String(query), gate_id: 'GATE-MAIN-01' },
      });
      setToast({
        ok: res.granted,
        msg: `${res.granted ? 'CHECK-IN GRANTED' : 'DENIED'}: ${res.member?.full_name || query} — ${res.reason} (${res.latency_ms} ms)`,
      });
      await refreshFacility();
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleRegister(e) {
    e.preventDefault();
    setBusy(true);
    setToast(null);
    setNewQR(null);
    try {
      const res = await apiFetch('/members/register', {
        method: 'POST',
        body: { ...form, plan_id: Number(form.plan_id) },
      });
      setToast({
        ok: true,
        msg: `Registered ${res.member.full_name} (${res.member.qr_token}) · Receipt: ${res.receipt_no} · Paid: ${res.amount_paid} EGP`,
      });
      setNewQR(res);
      setForm({ full_name: '', email: '', phone: '', national_id: '', emergency_contact: '', plan_id: form.plan_id, payment_method: 'CASH', promo_code: '' });
      await loadAll('');
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleCashCollect(e) {
    e.preventDefault();
    if (!cashTarget) return;
    setBusy(true);
    try {
      const res = await apiFetch('/subscriptions/pay', {
        method: 'POST',
        body: {
          member_id: cashTarget.user_id,
          plan_id: Number(cashPlanId),
          payment_method: 'CASH',
          promo_code: cashPromo || null,
        },
      });
      setToast({ ok: true, msg: `Cash Collected for ${cashTarget.full_name}: ${res.total_paid} EGP (${res.receipt_no})` });
      setCashTarget(null);
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleFreeze7(subId) {
    setBusy(true);
    try {
      const res = await apiFetch(`/subscriptions/${subId}/freeze`, { method: 'POST', body: { days: 7 } });
      setToast({ ok: true, msg: res.message });
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleCancelSub(subId) {
    setBusy(true);
    try {
      const res = await apiFetch(`/subscriptions/${subId}/cancel`, { method: 'POST', body: { reason: 'Front desk cancellation' } });
      setToast({ ok: true, msg: res.message });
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
          {toast.ok ? <CheckCircle2 className="w-5 h-5 shrink-0" /> : <AlertTriangle className="w-5 h-5 shrink-0" />}
          <span>{toast.msg}</span>
        </div>
      )}

      {/* Tablet-Ready Fast Search & <= 3 Clicks Manual Check-In (FR-2.2, NFR-1.1, NFR-2.1) */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-lg font-bold text-[#0F2A6B] dark:text-white flex items-center gap-2">
            <Search className="w-5 h-5" />
            {t.manualCheckIn} &amp; Member Lookup (FR-2.2 · ≤ 3 Clicks)
          </h2>
          <div className="flex gap-2 w-full sm:w-auto">
            <input
              type="text"
              value={search}
              onChange={(e) => { setSearch(e.target.value); loadAll(e.target.value); }}
              placeholder={lang === 'ar' ? 'ابحث بالاسم، الهاتف، أو ID...' : 'Search Name, Phone, ID or QR...'}
              className="flex-1 sm:w-72 px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            />
            {search && (
              <button
                disabled={busy}
                onClick={() => handleManualCheckIn(search)}
                className="px-4 py-2 rounded-xl bg-[#0F2A6B] text-white text-xs font-bold cursor-pointer"
              >
                Quick Check-In
              </button>
            )}
          </div>
        </div>

        {/* Cash Collection Inline Drawer */}
        {cashTarget && (
          <form onSubmit={handleCashCollect} className="mb-4 p-4 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 flex flex-wrap gap-3 items-end">
            <div className="text-sm font-bold text-amber-900 dark:text-amber-200 w-full">
              <Banknote className="w-4 h-4 inline mr-1" />
              Collect Cash Payment (UC-4) for: {cashTarget.full_name}
            </div>
            <select
              value={cashPlanId}
              onChange={(e) => setCashPlanId(e.target.value)}
              className="px-3 py-2 rounded-lg border border-amber-300 bg-white dark:bg-slate-800 text-sm"
            >
              {plans.map((p) => (
                <option key={p.plan_id} value={p.plan_id}>{p.plan_name} ({p.price} {t.egp})</option>
              ))}
            </select>
            <input
              type="text"
              placeholder="Promo (optional)"
              value={cashPromo}
              onChange={(e) => setCashPromo(e.target.value)}
              className="px-3 py-2 rounded-lg border border-amber-300 bg-white dark:bg-slate-800 text-sm uppercase w-36"
            />
            <button type="submit" disabled={busy} className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-xs font-bold cursor-pointer">
              Confirm Cash Received
            </button>
            <button type="button" onClick={() => setCashTarget(null)} className="px-3 py-2 rounded-lg bg-slate-200 dark:bg-slate-700 text-xs font-bold cursor-pointer">
              Close
            </button>
          </form>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              <tr>
                <th className="p-3">Member</th>
                <th className="p-3">Phone / QR</th>
                <th className="p-3">Plan &amp; Status</th>
                <th className="p-3">PT</th>
                <th className="p-3">Quick Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {members.map((m) => (
                <tr key={m.user_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="p-3 font-semibold">{m.full_name} <span className="text-xs text-slate-400">#{m.user_id}</span></td>
                  <td className="p-3 text-xs font-mono">{m.phone}<br />{m.qr_token}</td>
                  <td className="p-3">
                    <span className="text-xs font-semibold mr-2">{m.subscription?.plan_name}</span>
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                      m.subscription?.status === 'ACTIVE' ? 'bg-emerald-100 text-emerald-800' :
                      m.subscription?.status === 'FROZEN' ? 'bg-amber-100 text-amber-800' :
                      'bg-red-100 text-red-800'
                    }`}>{m.subscription?.status}</span>
                  </td>
                  <td className="p-3 font-bold">{m.pt_session_balance}</td>
                  <td className="p-3 flex flex-wrap gap-1.5">
                    <button
                      disabled={busy}
                      onClick={() => handleManualCheckIn(m.user_id)}
                      className="px-2.5 py-1.5 rounded-lg bg-[#0F2A6B] text-white text-xs font-semibold cursor-pointer"
                    >
                      Check-In
                    </button>
                    <button
                      disabled={busy}
                      onClick={() => setCashTarget(m)}
                      className="px-2.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold cursor-pointer flex items-center gap-1"
                    >
                      <Banknote className="w-3.5 h-3.5" /> Cash
                    </button>
                    {m.subscription?.status === 'ACTIVE' && (
                      <>
                        <button
                          disabled={busy}
                          onClick={() => handleFreeze7(m.subscription.subscription_id)}
                          className="px-2.5 py-1.5 rounded-lg bg-amber-500 text-white text-xs font-semibold cursor-pointer"
                          title="Freeze 7 Days"
                        >
                          <Snowflake className="w-3.5 h-3.5" />
                        </button>
                        <button
                          disabled={busy}
                          onClick={() => handleCancelSub(m.subscription.subscription_id)}
                          className="px-2.5 py-1.5 rounded-lg bg-red-600 text-white text-xs font-semibold cursor-pointer"
                          title="Cancel Subscription"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Bottom Grid: UC-3 Register New Member + Gate Alerts Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6">
          <h3 className="text-lg font-bold text-[#0F2A6B] dark:text-white mb-4 flex items-center gap-2">
            <UserPlus className="w-5 h-5" />
            {t.registerMember} (UC-3 · FR-1.1–1.3)
          </h3>
          <form onSubmit={handleRegister} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input required placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm" />
            <input required type="email" placeholder="Email Address" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm" />
            <input required placeholder="Phone (+2010...)" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm" />
            <input required placeholder="National ID (AES-256 Encrypted)" value={form.national_id} onChange={(e) => setForm({ ...form, national_id: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm" />
            <input required placeholder="Emergency Contact" value={form.emergency_contact} onChange={(e) => setForm({ ...form, emergency_contact: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm" />
            <select value={form.plan_id} onChange={(e) => setForm({ ...form, plan_id: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm">
              {plans.map((p) => (
                <option key={p.plan_id} value={p.plan_id}>{p.plan_name} — {p.price} {t.egp}</option>
              ))}
            </select>
            <select value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm">
              <option value="CASH">Pay in Cash (Desk)</option>
              <option value="CARD_EWALLET">Pay by Card / E-Wallet</option>
            </select>
            <input placeholder="Promo Code (Optional)" value={form.promo_code} onChange={(e) => setForm({ ...form, promo_code: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm uppercase" />
            <button type="submit" disabled={busy} className="sm:col-span-2 py-2.5 rounded-xl bg-[#0F2A6B] hover:bg-[#1E3A8A] text-white font-semibold text-sm cursor-pointer">
              Register Member &amp; Generate Digital QR ID
            </button>
          </form>

          {newQR && (
            <div className="mt-4 p-4 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-300 flex items-center gap-4">
              <img src={newQR.qr_image} alt="Generated QR" className="w-24 h-24 rounded-lg bg-white p-1 border" />
              <div className="text-xs space-y-1">
                <div className="font-bold text-sm text-emerald-900 dark:text-emerald-200 flex items-center gap-1">
                  <QrCode className="w-4 h-4" /> Generated Digital QR ID: {newQR.member.qr_token}
                </div>
                <div>Member: {newQR.member.full_name} · Receipt: {newQR.receipt_no}</div>
                <div>Default Portal Password: <code>Gym@123</code></div>
              </div>
            </div>
          )}
        </div>

        {/* Live Gate Feed & Denied Alerts */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6">
          <h3 className="text-base font-bold text-[#0F2A6B] dark:text-white mb-3">
            {lang === 'ar' ? 'تنبيهات البوابة وسجل الدخول' : 'Live Gate Feed & Alerts'}
          </h3>
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {logs.map((l) => (
              <div key={l.log_id} className={`p-2.5 rounded-xl border text-xs ${
                l.granted ? 'bg-slate-50 dark:bg-slate-800/60 border-slate-200 dark:border-slate-700' : 'bg-red-50 dark:bg-red-950/40 border-red-200 dark:border-red-800'
              }`}>
                <div className="flex justify-between font-bold">
                  <span>{l.member_name}</span>
                  <span className={l.granted ? 'text-emerald-700' : 'text-red-700'}>{l.granted ? 'GRANTED' : 'ALERT / DENIED'}</span>
                </div>
                <div className="text-slate-500 mt-0.5">{l.access_method} · {l.reason}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

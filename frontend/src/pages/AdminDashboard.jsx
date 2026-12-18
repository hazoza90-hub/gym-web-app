import React, { useEffect, useState } from 'react';
import { BarChart3, Download, Bell, Database, Plus, CheckCircle2, AlertTriangle, Settings2 } from 'lucide-react';
import { apiFetch, downloadFile } from '../api';

export default function AdminDashboard({ t, lang, refreshFacility }) {
  const [metrics, setMetrics] = useState(null);
  const [plans, setPlans] = useState([]);
  const [promos, setPromos] = useState([]);
  const [facility, setFacility] = useState(null);
  const [maxCap, setMaxCap] = useState(50);
  const [toast, setToast] = useState(null);
  const [busy, setBusy] = useState(false);

  const [newPlan, setNewPlan] = useState({ plan_name: '', duration_days: 30, price: 750, max_freeze_days: 30, included_classes: 10, perks: '' });
  const [newPromo, setNewPromo] = useState({ code: '', discount_pct: 15, expiry_date: new Date(Date.now() + 86400000 * 30).toISOString().slice(0, 10) });

  async function loadAll() {
    try {
      const [m, p, pr, fac] = await Promise.all([
        apiFetch('/reports/analytics'),
        apiFetch('/plans'),
        apiFetch('/promos'),
        apiFetch('/facility'),
      ]);
      setMetrics(m);
      setPlans(p);
      setPromos(pr);
      setFacility(fac);
      setMaxCap(fac.max_capacity);
    } catch (e) {
      setToast({ ok: false, msg: e.message });
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleTriggerExpiry() {
    setBusy(true);
    try {
      const res = await apiFetch('/notifications/trigger-expiry-alerts', { method: 'POST' });
      setToast({ ok: true, msg: `FR-4.2 Triggered ${res.alerts_triggered} renewal alert(s) (7d / 3d before expiration) via SMS & Email.` });
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleBackup() {
    setBusy(true);
    try {
      const res = await apiFetch('/admin/backup', { method: 'POST' });
      setToast({ ok: true, msg: `${res.message} File: ${res.filename} (${Math.round(res.size_bytes / 1024)} KB)` });
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleCapacityUpdate(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await apiFetch('/facility', {
        method: 'PUT',
        body: { facility_name: facility.facility_name, max_capacity: Number(maxCap) },
      });
      setToast({ ok: true, msg: `Updated max safety capacity to ${maxCap}.` });
      await refreshFacility();
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleCreatePlan(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await apiFetch('/plans', {
        method: 'POST',
        body: {
          ...newPlan,
          duration_days: Number(newPlan.duration_days),
          price: Number(newPlan.price),
          max_freeze_days: Number(newPlan.max_freeze_days),
          included_classes: Number(newPlan.included_classes),
        },
      });
      setToast({ ok: true, msg: `Created plan '${newPlan.plan_name}'.` });
      setNewPlan({ plan_name: '', duration_days: 30, price: 750, max_freeze_days: 30, included_classes: 10, perks: '' });
      await loadAll();
    } catch (err) {
      setToast({ ok: false, msg: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function handleCreatePromo(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await apiFetch('/promos', {
        method: 'POST',
        body: { ...newPromo, discount_pct: Number(newPromo.discount_pct) },
      });
      setToast({ ok: true, msg: `Created promo code '${newPromo.code.toUpperCase()}'.` });
      setNewPromo({ ...newPromo, code: '' });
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

      {/* Action Toolbar */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#0F2A6B] dark:text-white flex items-center gap-2">
            <BarChart3 className="w-5 h-5" />
            {t.analyticsReports} (UC-7 · NFR-1.4 ≤ 2.0s · NFR-1.10)
          </h2>
          {metrics && <p className="text-xs text-slate-500">Compiled in {metrics.latency_ms} ms</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => downloadFile('/reports/export/pdf', 'Gym_Analytics_Report.pdf')}
            className="px-3.5 py-2 rounded-xl bg-[#0F2A6B] text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" /> {t.exportPDF}
          </button>
          <button
            onClick={() => downloadFile('/reports/export/csv', 'Gym_Analytics_Report.csv')}
            className="px-3.5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" /> {t.exportCSV}
          </button>
          <button
            disabled={busy}
            onClick={handleTriggerExpiry}
            className="px-3.5 py-2 rounded-xl bg-amber-600 text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer"
          >
            <Bell className="w-3.5 h-3.5" /> {t.triggerExpiryAlerts}
          </button>
          <button
            disabled={busy}
            onClick={handleBackup}
            className="px-3.5 py-2 rounded-xl bg-slate-700 text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer"
          >
            <Database className="w-3.5 h-3.5" /> {t.runBackup}
          </button>
        </div>
      </div>

      {/* KPIs + Revenue Breakdown */}
      {metrics && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
              <div className="text-xs text-slate-500">Total Revenue</div>
              <div className="text-2xl font-extrabold text-[#0F2A6B] dark:text-blue-300 mt-1">{metrics.total_revenue_egp.toLocaleString()} {t.egp}</div>
              <div className="text-xs text-slate-400 mt-1">{metrics.transaction_count} Paid Transactions</div>
            </div>
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
              <div className="text-xs text-slate-500">Card / E-Wallet vs Cash</div>
              <div className="text-sm font-bold mt-2 text-blue-700 dark:text-blue-300">Card: {metrics.revenue_by_method.CARD_EWALLET?.toLocaleString()} {t.egp}</div>
              <div className="text-sm font-bold text-emerald-700 dark:text-emerald-400">Cash: {metrics.revenue_by_method.CASH?.toLocaleString()} {t.egp}</div>
            </div>
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
              <div className="text-xs text-slate-500">Granted Gate Check-Ins</div>
              <div className="text-2xl font-extrabold text-emerald-700 dark:text-emerald-400 mt-1">{metrics.total_checkins_granted}</div>
              <div className="text-xs text-slate-400 mt-1">Live: {metrics.facility_occupancy} / {metrics.facility_max_capacity}</div>
            </div>
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
              <div className="text-xs text-slate-500">Subscriptions by State</div>
              <div className="text-xs font-bold mt-2 space-y-0.5">
                <div className="text-emerald-700">ACTIVE: {metrics.subscription_counts.ACTIVE}</div>
                <div className="text-amber-700">FROZEN: {metrics.subscription_counts.FROZEN} · EXPIRED: {metrics.subscription_counts.EXPIRED}</div>
              </div>
            </div>
          </div>

          {/* Attendance Heatmap + Churn Prediction */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
              <h3 className="text-base font-bold text-[#0F2A6B] dark:text-white mb-3">Attendance Heatmap (NFR-1.10)</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-center">
                  <thead>
                    <tr>
                      <th className="p-1.5 text-left">Day</th>
                      {metrics.heatmap_slots.map((s) => <th key={s} className="p-1.5">{s}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {metrics.heatmap_days.map((d) => (
                      <tr key={d}>
                        <td className="p-1.5 font-bold text-left">{d}</td>
                        {metrics.heatmap_slots.map((s) => {
                          const v = metrics.attendance_heatmap[d][s];
                          const bg = v === 0 ? 'bg-slate-100 dark:bg-slate-800' : v === 1 ? 'bg-blue-200 text-blue-900' : 'bg-blue-600 text-white';
                          return <td key={s} className="p-1"><div className={`rounded py-1 font-bold ${bg}`}>{v}</div></td>;
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
              <h3 className="text-base font-bold text-[#0F2A6B] dark:text-white mb-3">Member Churn Prediction (NFR-1.10)</h3>
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {metrics.churn_predictions.map((c) => (
                  <div key={c.member_id} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs">
                    <div>
                      <div className="font-bold">{c.full_name} ({c.status})</div>
                      <div className="text-slate-500">{c.reasons}</div>
                    </div>
                    <span className={`px-2.5 py-1 rounded-full font-bold ${
                      c.risk_level === 'HIGH' ? 'bg-red-100 text-red-800' :
                      c.risk_level === 'MEDIUM' ? 'bg-amber-100 text-amber-800' :
                      'bg-emerald-100 text-emerald-800'
                    }`}>
                      {c.churn_score}% {c.risk_level}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}

      {/* Facility Capacity, Plans & Promo Codes Management */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form onSubmit={handleCapacityUpdate} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm space-y-3">
          <h3 className="font-bold text-[#0F2A6B] dark:text-white flex items-center gap-2 text-sm">
            <Settings2 className="w-4 h-4" /> Facility Safety Capacity (FR-2.3)
          </h3>
          <label className="block text-xs text-slate-500">Max Simultaneous Capacity (test Capacity Full by setting to current occupancy)</label>
          <input type="number" min="1" max="1000" value={maxCap} onChange={(e) => setMaxCap(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm" />
          <button type="submit" disabled={busy} className="w-full py-2 rounded-xl bg-[#0F2A6B] text-white text-xs font-bold cursor-pointer">Save Capacity Limit</button>
        </form>

        <form onSubmit={handleCreatePlan} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm space-y-2.5">
          <h3 className="font-bold text-[#0F2A6B] dark:text-white flex items-center gap-1.5 text-sm"><Plus className="w-4 h-4" /> Add Membership Plan ({plans.length} active)</h3>
          <input required placeholder="Plan Name" value={newPlan.plan_name} onChange={(e) => setNewPlan({ ...newPlan, plan_name: e.target.value })} className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs" />
          <div className="grid grid-cols-2 gap-2">
            <input required type="number" placeholder="Days" value={newPlan.duration_days} onChange={(e) => setNewPlan({ ...newPlan, duration_days: e.target.value })} className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs" />
            <input required type="number" placeholder="Price EGP" value={newPlan.price} onChange={(e) => setNewPlan({ ...newPlan, price: e.target.value })} className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs" />
          </div>
          <button type="submit" disabled={busy} className="w-full py-2 rounded-xl bg-[#0F2A6B] text-white text-xs font-bold cursor-pointer">Add Plan</button>
        </form>

        <form onSubmit={handleCreatePromo} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm space-y-2.5">
          <h3 className="font-bold text-[#0F2A6B] dark:text-white flex items-center gap-1.5 text-sm"><Plus className="w-4 h-4" /> Promo Codes ({promos.length})</h3>
          <div className="grid grid-cols-2 gap-2">
            <input required placeholder="Code (FIT25)" value={newPromo.code} onChange={(e) => setNewPromo({ ...newPromo, code: e.target.value })} className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs uppercase" />
            <input required type="number" placeholder="Discount %" value={newPromo.discount_pct} onChange={(e) => setNewPromo({ ...newPromo, discount_pct: e.target.value })} className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs" />
          </div>
          <input required type="date" value={newPromo.expiry_date} onChange={(e) => setNewPromo({ ...newPromo, expiry_date: e.target.value })} className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs" />
          <button type="submit" disabled={busy} className="w-full py-2 rounded-xl bg-[#0F2A6B] text-white text-xs font-bold cursor-pointer">Create Promo Code</button>
        </form>
      </div>
    </div>
  );
}

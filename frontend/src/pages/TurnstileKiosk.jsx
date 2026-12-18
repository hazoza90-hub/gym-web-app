import React, { useState } from 'react';
import { ScanLine, ShieldCheck, ShieldAlert, Zap, LogOut, CreditCard } from 'lucide-react';
import { apiFetch } from '../api';

export default function TurnstileKiosk({ t, lang, facility, refreshFacility }) {
  const [qrToken, setQrToken] = useState('QR-MEM-1001');
  const [gateId, setGateId] = useState('GATE-MAIN-01');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  const quickTokens = [
    { label: 'Ahmed (ACTIVE + PT)', token: 'QR-MEM-1001', tone: 'bg-emerald-50 border-emerald-300 text-emerald-800' },
    { label: 'Mona (ACTIVE 3d left)', token: 'QR-MEM-1002', tone: 'bg-emerald-50 border-emerald-300 text-emerald-800' },
    { label: 'Karim (FROZEN)', token: 'QR-MEM-1003', tone: 'bg-amber-50 border-amber-300 text-amber-800' },
    { label: 'Nourhan (EXPIRED)', token: 'QR-MEM-1004', tone: 'bg-red-50 border-red-300 text-red-800' },
    { label: 'Invalid QR Test', token: 'QR-FAKE-9999', tone: 'bg-slate-100 border-slate-300 text-slate-800' },
  ];

  async function handleScan(tokOverride) {
    const tokenToScan = tokOverride ?? qrToken;
    setBusy(true);
    try {
      const res = await apiFetch('/gate/scan', {
        method: 'POST',
        body: { qr_token: tokenToScan, gate_id: gateId },
      });
      setResult(res);
      await refreshFacility();
    } catch (err) {
      setResult({ granted: false, signal: 'RED', reason: err.message, latency_ms: 0 });
    } finally {
      setBusy(false);
    }
  }

  async function handleCheckout() {
    setBusy(true);
    try {
      await apiFetch('/gate/checkout', {
        method: 'POST',
        body: { member_id: result?.member?.user_id || null, gate_id: gateId },
      });
      await refreshFacility();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-6">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
          <div>
            <h2 className="text-xl font-bold text-[#0F2A6B] dark:text-white flex items-center gap-2">
              <ScanLine className="w-6 h-6" />
              {t.gateKiosk} (UC-2 · FR-2.1, FR-2.3, NFR-1.3)
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              {lang === 'ar'
                ? 'محاكاة بوابة الدخول الإلكترونية والتحقق الفوري من الصلاحية والسعة في أقل من 1.0 ثانية'
                : 'Simulates TurnstileGate.scanQR() → DigitalQRPass.validateQRToken() → Subscription.isActive() → GymFacility.hasCapacity()'}
            </p>
          </div>
          <div className="px-4 py-2 rounded-xl bg-blue-50 dark:bg-blue-950/50 border border-blue-200 dark:border-blue-800 text-sm font-bold text-[#0F2A6B] dark:text-blue-200">
            {t.liveOccupancy}: {facility?.current_occupancy ?? 0} / {facility?.max_capacity ?? 50}
          </div>
        </div>

        {/* Quick Scan Preset Chips */}
        <div className="flex flex-wrap gap-2 mb-4">
          {quickTokens.map((qt) => (
            <button
              key={qt.token}
              onClick={() => { setQrToken(qt.token); handleScan(qt.token); }}
              className={`px-3 py-1.5 rounded-xl border text-xs font-bold cursor-pointer hover:opacity-85 transition ${qt.tone}`}
            >
              {qt.label} ({qt.token})
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
          <div className="md:col-span-2">
            <label className="block text-xs font-semibold mb-1">{lang === 'ar' ? 'رمز QR' : 'Member QR Token'}</label>
            <input
              type="text"
              value={qrToken}
              onChange={(e) => setQrToken(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">{lang === 'ar' ? 'البوابة' : 'Turnstile Gate'}</label>
            <select
              value={gateId}
              onChange={(e) => setGateId(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
            >
              <option value="GATE-MAIN-01">GATE-MAIN-01</option>
              <option value="GATE-VIP-02">GATE-VIP-02</option>
            </select>
          </div>
          <div className="flex gap-2">
            <button
              disabled={busy}
              onClick={() => handleScan()}
              className="flex-1 py-2.5 px-4 rounded-xl bg-[#0F2A6B] hover:bg-[#1E3A8A] text-white font-semibold text-sm cursor-pointer"
            >
              {t.scanQR}
            </button>
            <button
              disabled={busy}
              onClick={handleCheckout}
              title={t.checkOut}
              className="py-2.5 px-3 rounded-xl bg-slate-200 dark:bg-slate-700 hover:bg-slate-300 text-xs font-bold cursor-pointer flex items-center gap-1"
            >
              <LogOut className="w-4 h-4" /> -1
            </button>
          </div>
        </div>
      </div>

      {/* Turnstile Visual Light Panel (GREEN / RED) */}
      {result && (
        <div className={`rounded-2xl border-2 p-7 shadow-lg transition-all ${
          result.granted
            ? 'bg-emerald-50 dark:bg-emerald-950/50 border-emerald-500 text-emerald-900 dark:text-emerald-100'
            : 'bg-red-50 dark:bg-red-950/50 border-red-500 text-red-900 dark:text-red-100'
        }`}>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              {result.granted ? (
                <div className="w-16 h-16 rounded-2xl bg-emerald-600 text-white flex items-center justify-center shadow">
                  <ShieldCheck className="w-9 h-9" />
                </div>
              ) : (
                <div className="w-16 h-16 rounded-2xl bg-red-600 text-white flex items-center justify-center shadow">
                  <ShieldAlert className="w-9 h-9" />
                </div>
              )}
              <div>
                <div className="text-2xl font-extrabold tracking-tight">
                  {result.granted ? 'GREEN LIGHT — ACCESS GRANTED (GATE UNLOCKED)' : 'RED LIGHT — ACCESS DENIED (GATE LOCKED)'}
                </div>
                <div className="text-sm font-medium mt-1">{result.reason}</div>
                {result.member && (
                  <div className="text-xs mt-1.5 opacity-90">
                    Member: <strong>{result.member.full_name}</strong> · Plan: {result.member.subscription?.plan_name} ({result.subscription_status}) · PT Remaining: {result.member.pt_session_balance}
                  </div>
                )}
              </div>
            </div>

            <div className="text-right">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/80 dark:bg-slate-900/80 text-xs font-bold border border-current">
                <Zap className="w-3.5 h-3.5" />
                Latency: {result.latency_ms} ms (SLA ≤ 1000 ms)
              </div>
              {result.can_instant_renew && (
                <div className="mt-2 text-xs font-bold flex items-center justify-end gap-1">
                  <CreditCard className="w-4 h-4" />
                  {lang === 'ar' ? 'الاشتراك منتهي — يرجى التجديد الفوري' : 'Subscription EXPIRED — Prompt Instant Renewal at Desk/App'}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { ShieldCheck, Lock, LogIn, Sparkles, AlertTriangle } from 'lucide-react';
import { apiFetch } from '../api';

export default function LoginPage({ t, lang, onLogin }) {
  const [email, setEmail] = useState('ahmed@gym.com');
  const [password, setPassword] = useState('Gym@123');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [demos, setDemos] = useState([]);

  useEffect(() => {
    apiFetch('/auth/demo-accounts').then(setDemos).catch(() => {});
  }, []);

  async function handleSubmit(e, overrideEmail, overridePass) {
    if (e) e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await apiFetch('/auth/login', {
        method: 'POST',
        body: { email: overrideEmail ?? email, password: overridePass ?? password },
      });
      onLogin(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const roleBadge = (role) => {
    const map = {
      ADMIN: 'bg-slate-800 text-white',
      RECEPTIONIST: 'bg-amber-600 text-white',
      TRAINER: 'bg-blue-700 text-white',
      MEMBER: 'bg-emerald-700 text-white',
    };
    return map[role] || 'bg-slate-600 text-white';
  };

  return (
    <div className="min-h-[82vh] flex items-center justify-center p-4">
      <div className="w-full max-w-5xl grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
        {/* Login Card */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl shadow-lg border border-slate-200 dark:border-slate-800 p-7 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-50 dark:bg-blue-950/60 text-blue-800 dark:text-blue-200 text-xs font-semibold mb-4">
              <ShieldCheck className="w-4 h-4" />
              {t.loginSubtitle}
            </div>
            <h1 className="text-2xl font-bold text-[#0F2A6B] dark:text-white mb-1">{t.loginTitle}</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">{t.appSub}</p>

            {error && (
              <div className="mb-4 p-3 rounded-xl bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-semibold mb-1.5 text-slate-700 dark:text-slate-300">{t.email}</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm focus:ring-2 focus:ring-blue-600 outline-none"
                />
              </div>
              <div>
                <label className="block text-sm font-semibold mb-1.5 text-slate-700 dark:text-slate-300">{t.password}</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm focus:ring-2 focus:ring-blue-600 outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 px-4 rounded-xl bg-[#0F2A6B] hover:bg-[#1E3A8A] text-white font-semibold text-sm flex items-center justify-center gap-2 transition cursor-pointer disabled:opacity-60"
              >
                <LogIn className="w-4 h-4" />
                {loading ? '...' : t.signIn}
              </button>
            </form>
          </div>

          <div className="mt-6 pt-4 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400 flex items-center gap-2">
            <Lock className="w-3.5 h-3.5" />
            {lang === 'ar'
              ? 'حماية الحساب: يتم قفل الحساب لمدة 15 دقيقة تلقائياً بعد 3 محاولات دخول خاطئة.'
              : 'Account Security: 3 consecutive invalid login attempts trigger an automatic 15-minute lockout + security alert.'}
          </div>
        </div>

        {/* Quick Demo Accounts Panel */}
        <div className="bg-slate-50 dark:bg-slate-900/70 rounded-2xl border border-slate-200 dark:border-slate-800 p-6">
          <div className="flex items-center gap-2 mb-3">
            <Sparkles className="w-4 h-4 text-blue-700 dark:text-blue-400" />
            <h2 className="text-sm font-bold text-[#0F2A6B] dark:text-blue-300 uppercase tracking-wide">
              {t.quickDemoTitle}
            </h2>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
            {lang === 'ar'
              ? 'اضغط على أي حساب للدخول السريع وتجربة صلاحياته وحالاته (Active / Frozen / Expired).'
              : 'Click any account to sign in immediately and test its RBAC role & SRS state.'}
          </p>
          <div className="space-y-2 max-h-[410px] overflow-y-auto pr-1">
            {demos.map((u) => (
              <button
                key={u.user_id}
                onClick={() => {
                  setEmail(u.email);
                  setPassword('Gym@123');
                  handleSubmit(null, u.email, 'Gym@123');
                }}
                className="w-full text-left p-3 rounded-xl bg-white dark:bg-slate-800 hover:bg-blue-50 dark:hover:bg-slate-700/80 border border-slate-200 dark:border-slate-700 transition flex items-center justify-between gap-2 cursor-pointer"
              >
                <div className="min-w-0">
                  <div className="font-semibold text-sm text-slate-900 dark:text-white truncate">{u.full_name}</div>
                  <div className="text-xs text-slate-500 dark:text-slate-400 truncate">{u.email} {u.qr_token ? `· ${u.qr_token}` : ''}</div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  {u.sub_status && (
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      u.sub_status === 'ACTIVE' ? 'bg-emerald-100 text-emerald-800' :
                      u.sub_status === 'FROZEN' ? 'bg-amber-100 text-amber-800' :
                      'bg-red-100 text-red-800'
                    }`}>
                      {u.sub_status}
                    </span>
                  )}
                  <span className={`px-2 py-0.5 rounded-md text-[10px] font-bold ${roleBadge(u.role)}`}>
                    {u.role}
                  </span>
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

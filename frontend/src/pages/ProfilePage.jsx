import React, { useState } from 'react';
import { Shield, KeyRound, UserCheck } from 'lucide-react';
import { apiFetch } from '../api';

export default function ProfilePage({ lang, user }) {
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    setSubmitting(true);
    try {
      const res = await apiFetch('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
      });
      setMsg(res.message || (lang === 'ar' ? 'تم تحديث كلمة المرور بنجاح' : 'Password updated successfully'));
      setOldPassword('');
      setNewPassword('');
    } catch (error) {
      setErr(error.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#0F2A6B]/10 dark:bg-blue-900/40 flex items-center justify-center text-[#0F2A6B] dark:text-blue-300">
            <UserCheck className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              {lang === 'ar' ? 'بيانات الحساب (viewProfile)' : 'Account Profile (viewProfile)'}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {lang === 'ar' ? 'بيانات مشفرة ومحمية بـ AES-256-GCM و RBAC' : 'AES-256-GCM protected PII & RBAC identity'}
            </p>
          </div>
        </div>

        <div className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
          <div className="py-2.5 flex justify-between">
            <span className="text-slate-500 dark:text-slate-400">{lang === 'ar' ? 'الاسم الكامل' : 'Full Name'}</span>
            <span className="font-semibold text-slate-900 dark:text-white">{user.full_name}</span>
          </div>
          <div className="py-2.5 flex justify-between">
            <span className="text-slate-500 dark:text-slate-400">{lang === 'ar' ? 'البريد الإلكتروني' : 'Email'}</span>
            <span className="font-mono text-slate-900 dark:text-white">{user.email}</span>
          </div>
          <div className="py-2.5 flex justify-between">
            <span className="text-slate-500 dark:text-slate-400">{lang === 'ar' ? 'الهاتف' : 'Phone'}</span>
            <span className="font-mono text-slate-900 dark:text-white">{user.phone || '—'}</span>
          </div>
          <div className="py-2.5 flex justify-between">
            <span className="text-slate-500 dark:text-slate-400">{lang === 'ar' ? 'الدور (Role)' : 'Role'}</span>
            <span className="px-2 py-0.5 rounded text-xs font-bold bg-[#0F2A6B]/10 text-[#0F2A6B] dark:bg-blue-900/50 dark:text-blue-300">
              {user.role}
            </span>
          </div>
          {user.national_id_masked && (
            <div className="py-2.5 flex justify-between">
              <span className="text-slate-500 dark:text-slate-400 flex items-center gap-1">
                <Shield className="w-3.5 h-3.5 text-emerald-600" />
                {lang === 'ar' ? 'الرقم القومي (AES-256)' : 'National ID (AES-256)'}
              </span>
              <span className="font-mono text-slate-900 dark:text-white">{user.national_id_masked}</span>
            </div>
          )}
          {user.emergency_contact && (
            <div className="py-2.5 flex justify-between">
              <span className="text-slate-500 dark:text-slate-400">{lang === 'ar' ? 'جهة الطوارئ' : 'Emergency Contact'}</span>
              <span className="text-slate-900 dark:text-white">{user.emergency_contact}</span>
            </div>
          )}
          {user.specialty && (
            <div className="py-2.5 flex justify-between">
              <span className="text-slate-500 dark:text-slate-400">{lang === 'ar' ? 'التخصص والشهادة' : 'Specialty / Cert'}</span>
              <span className="text-slate-900 dark:text-white">{user.specialty} ({user.certification})</span>
            </div>
          )}
          {user.desk_id && (
            <div className="py-2.5 flex justify-between">
              <span className="text-slate-500 dark:text-slate-400">{lang === 'ar' ? 'مكتب الاستقبال / الوردية' : 'Desk / Shift'}</span>
              <span className="text-slate-900 dark:text-white">{user.desk_id} · {user.shift_schedule}</span>
            </div>
          )}
          {user.admin_level && (
            <div className="py-2.5 flex justify-between">
              <span className="text-slate-500 dark:text-slate-400">{lang === 'ar' ? 'مستوى الإدارة' : 'Admin Level'}</span>
              <span className="text-slate-900 dark:text-white">{user.admin_level}</span>
            </div>
          )}
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-amber-500/10 flex items-center justify-center text-amber-600 dark:text-amber-400">
            <KeyRound className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              {lang === 'ar' ? 'تغيير كلمة المرور (changePassword)' : 'Change Password (changePassword)'}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {lang === 'ar' ? 'تشفير bcrypt قبل الحفظ' : 'Re-hashed with bcrypt before persistence'}
            </p>
          </div>
        </div>

        {msg && (
          <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900 text-xs text-emerald-700 dark:text-emerald-300">
            {msg}
          </div>
        )}
        {err && (
          <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 text-xs text-red-700 dark:text-red-300">
            {err}
          </div>
        )}

        <form onSubmit={handlePasswordChange} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
              {lang === 'ar' ? 'كلمة المرور الحالية' : 'Current Password'}
            </label>
            <input
              type="password"
              required
              value={oldPassword}
              onChange={(e) => setOldPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
              {lang === 'ar' ? 'كلمة المرور الجديدة (6 أحرف فأكثر)' : 'New Password (min 6 chars)'}
            </label>
            <input
              type="password"
              required
              minLength={6}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-xl bg-[#0F2A6B] hover:bg-[#1E3A8A] text-white text-sm font-semibold transition disabled:opacity-60"
          >
            {submitting ? '...' : (lang === 'ar' ? 'تحديث كلمة المرور' : 'Update Password')}
          </button>
        </form>
      </div>
    </div>
  );
}

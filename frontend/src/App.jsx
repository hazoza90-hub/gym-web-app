import React, { useEffect, useState, useCallback } from 'react';
import {
  Dumbbell,
  CalendarDays,
  QrCode,
  ClipboardList,
  Users,
  BarChart3,
  Bell,
  User,
  LogOut,
  Moon,
  Sun,
  Globe,
  Activity,
} from 'lucide-react';
import { TRANSLATIONS } from './i18n';
import { apiFetch, getStoredToken, setStoredToken } from './api';
import LoginPage from './pages/LoginPage';
import MemberDashboard from './pages/MemberDashboard';
import ClassBookingPage from './pages/ClassBookingPage';
import TurnstileKiosk from './pages/TurnstileKiosk';
import ReceptionDesk from './pages/ReceptionDesk';
import TrainerPortal from './pages/TrainerPortal';
import AdminDashboard from './pages/AdminDashboard';
import NotificationsPage from './pages/NotificationsPage';
import ProfilePage from './pages/ProfilePage';

function getTabsForRole(role, t) {
  if (role === 'MEMBER') {
    return [
      { id: 'dashboard', label: t.dashboard, icon: Dumbbell },
      { id: 'classes', label: t.bookClasses, icon: CalendarDays },
      { id: 'gate', label: t.gateKiosk, icon: QrCode },
      { id: 'notifications', label: t.notifications, icon: Bell },
      { id: 'profile', label: t.profile, icon: User },
    ];
  }
  if (role === 'RECEPTIONIST') {
    return [
      { id: 'reception', label: t.receptionDesk, icon: ClipboardList },
      { id: 'gate', label: t.gateKiosk, icon: QrCode },
      { id: 'notifications', label: t.notifications, icon: Bell },
      { id: 'profile', label: t.profile, icon: User },
    ];
  }
  if (role === 'TRAINER') {
    return [
      { id: 'trainer', label: t.trainerPortal, icon: Users },
      { id: 'notifications', label: t.notifications, icon: Bell },
      { id: 'profile', label: t.profile, icon: User },
    ];
  }
  return [
    { id: 'admin', label: t.adminPortal, icon: BarChart3 },
    { id: 'reception', label: t.receptionDesk, icon: ClipboardList },
    { id: 'trainer', label: t.trainerPortal, icon: Users },
    { id: 'gate', label: t.gateKiosk, icon: QrCode },
    { id: 'notifications', label: t.notifications, icon: Bell },
    { id: 'profile', label: t.profile, icon: User },
  ];
}

export default function App() {
  const [lang, setLang] = useState('en');
  const [dark, setDark] = useState(false);
  const [user, setUser] = useState(null);
  const [facility, setFacility] = useState(null);
  const [activeTab, setActiveTab] = useState('');
  const [bootstrapping, setBootstrapping] = useState(true);

  const t = TRANSLATIONS[lang];

  useEffect(() => {
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.documentElement.lang = lang;
  }, [lang]);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  const refreshFacility = useCallback(async () => {
    try {
      const f = await apiFetch('/facility');
      setFacility(f);
    } catch {
      // ignore if unauthenticated
    }
  }, []);

  const refreshUser = useCallback(async () => {
    if (!getStoredToken()) {
      setUser(null);
      setBootstrapping(false);
      return;
    }
    try {
      const me = await apiFetch('/auth/me');
      setUser(me);
      await refreshFacility();
    } catch {
      setStoredToken('');
      setUser(null);
    } finally {
      setBootstrapping(false);
    }
  }, [refreshFacility]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    if (user) {
      const tabs = getTabsForRole(user.role, t);
      if (!tabs.some((tab) => tab.id === activeTab)) {
        setActiveTab(tabs[0].id);
      }
    }
  }, [user, activeTab, t]);

  const handleLogin = async (data) => {
    setStoredToken(data.access_token);
    setUser(data.user);
    const tabs = getTabsForRole(data.user.role, t);
    setActiveTab(tabs[0].id);
    await refreshFacility();
  };

  const handleLogout = () => {
    setStoredToken('');
    setUser(null);
    setFacility(null);
    setActiveTab('');
  };

  if (bootstrapping) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 text-slate-600 dark:text-slate-300 text-sm">
        Loading Gym Membership Manager...
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen bg-slate-50 dark:bg-slate-950">
        <div className="max-w-6xl mx-auto px-4 pt-4 flex justify-end gap-2">
          <button
            onClick={() => setLang((prev) => (prev === 'en' ? 'ar' : 'en'))}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200 shadow-sm"
          >
            <Globe className="w-3.5 h-3.5" />
            {t.langToggle}
          </button>
          <button
            onClick={() => setDark((d) => !d)}
            className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 shadow-sm"
            aria-label="Toggle Dark Mode"
          >
            {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
        <LoginPage t={t} lang={lang} onLogin={handleLogin} />
      </div>
    );
  }

  const tabs = getTabsForRole(user.role, t);

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <header className="sticky top-0 z-30 bg-[#0F2A6B] text-white shadow-md">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-white/15 flex items-center justify-center">
              <Dumbbell className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-base font-bold leading-tight">{t.appName}</h1>
              <p className="text-[11px] text-blue-200">{facility?.facility_name || t.appSub}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {facility && (
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/10 text-xs font-semibold">
                <Activity className="w-3.5 h-3.5 text-emerald-300" />
                <span>{t.liveOccupancy}:</span>
                <span className="font-mono font-bold text-white">
                  {facility.current_occupancy} / {facility.max_capacity}
                </span>
              </div>
            )}

            <button
              onClick={() => setLang((prev) => (prev === 'en' ? 'ar' : 'en'))}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-xs font-semibold transition"
            >
              <Globe className="w-3.5 h-3.5" />
              {t.langToggle}
            </button>

            <button
              onClick={() => setDark((d) => !d)}
              className="p-2 rounded-lg bg-white/10 hover:bg-white/20 transition"
              aria-label="Toggle Dark Mode"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <div className="hidden sm:flex items-center gap-2 px-3 py-1 rounded-lg bg-white/10 text-xs">
              <span className="font-semibold">{user.full_name}</span>
              <span className="px-1.5 py-0.5 rounded bg-blue-400/25 text-[10px] font-bold">
                {user.role}
              </span>
            </div>

            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-500/85 hover:bg-red-500 text-xs font-semibold transition"
            >
              <LogOut className="w-3.5 h-3.5" />
              {t.logout}
            </button>
          </div>
        </div>

        <nav className="bg-[#1E3A8A] border-t border-white/10">
          <div className="max-w-7xl mx-auto px-4 flex items-center gap-1 overflow-x-auto">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-2 px-4 py-2.5 text-xs font-semibold whitespace-nowrap border-b-2 transition ${
                    isActive
                      ? 'border-white text-white bg-white/10'
                      : 'border-transparent text-blue-100 hover:text-white hover:bg-white/5'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  {tab.label}
                </button>
              );
            })}
          </div>
        </nav>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6">
        {activeTab === 'dashboard' && (
          <MemberDashboard t={t} lang={lang} user={user} refreshUser={refreshUser} />
        )}
        {activeTab === 'classes' && <ClassBookingPage t={t} lang={lang} />}
        {activeTab === 'gate' && (
          <TurnstileKiosk t={t} lang={lang} facility={facility} refreshFacility={refreshFacility} />
        )}
        {activeTab === 'reception' && (
          <ReceptionDesk t={t} lang={lang} refreshFacility={refreshFacility} />
        )}
        {activeTab === 'trainer' && <TrainerPortal t={t} lang={lang} />}
        {activeTab === 'admin' && (
          <AdminDashboard t={t} lang={lang} refreshFacility={refreshFacility} />
        )}
        {activeTab === 'notifications' && <NotificationsPage lang={lang} />}
        {activeTab === 'profile' && <ProfilePage lang={lang} user={user} />}
      </main>
    </div>
  );
}

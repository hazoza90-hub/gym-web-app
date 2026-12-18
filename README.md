<div align="center">

# 🏋️ Gym Membership Manager — Full-Stack Web Application

**A 1:1 Software-Engineering Implementation of [`Gym_Membership_Manager_SRS_Final.docx`](./Gym_Membership_Manager_SRS_Final.docx)**

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](./backend/main.py)
[![React](https://img.shields.io/badge/Frontend-React%20%2B%20Vite%206-1E3A8A?style=for-the-badge&logo=react&logoColor=white)](./frontend/src/App.jsx)
[![TailwindCSS](https://img.shields.io/badge/UI-Tailwind%20CSS%20v4-0F2A6B?style=for-the-badge&logo=tailwindcss&logoColor=white)](./frontend/src/index.css)
[![SQLite](https://img.shields.io/badge/Database-SQLite%20%2B%20SQLAlchemy-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](./backend/models.py)
[![Security](https://img.shields.io/badge/Security-AES--256--GCM%20%7C%20bcrypt%20%7C%20RBAC-10B981?style=for-the-badge)](./backend/security.py)

[🇬🇧 **English Documentation**](#-english-documentation) &nbsp;|&nbsp; [🇪🇬 **التوثيق باللغة العربية**](#-التوثيق-باللغة-العربية)

</div>

---

<a name="-english-documentation"></a>
## 🇬🇧 English Documentation

### 1. Project Overview & 1:1 SRS Engineering Methodology

**Gym Membership Manager** (*Benha Fit Core Gym*) is a full-stack web application engineered strictly **1:1** from the official Software Requirements Specification document:

📄 **[`Gym_Membership_Manager_SRS_Final.docx`](./Gym_Membership_Manager_SRS_Final.docx)** &nbsp;|&nbsp; 📑 **[`Gym_Membership_Manager_Final_Report.pdf`](./docs/Gym_Membership_Manager_Final_Report.pdf)**

#### Final Submission Deliverables & Team (`SAD301 — Software Engineering`)
- **Full Organized Package (`00`–`07` + Consolidated PDF):** [`Gym_Membership_Manager_Final_Submission/`](./Gym_Membership_Manager_Final_Submission)
- **Team Members:** `حذيفة محمد عبد الظاهر` (`UC-1`, `UC-4`) · `زياد أحمد عباس` (`UC-2`, `UC-6`) · `محمد أحمد محمد عبد السميع` (`UC-3`) · `اياد وليد فتحي` (`UC-5`) · `ملك هاني` (`UC-7`)
- **DFD Deliverables:** [`DFD_Context_Diagram.png`](./docs/DFD_Context_Diagram.png) & [`DFD_Level_0.png`](./docs/DFD_Level_0.png) (6 processes, 6 data stores, balanced 1:1 with backend ORM & APIs)
- **4 Class-Based Sequence Diagrams:** Covers `UC-1`, `UC-2`, `UC-4`, **NEW `UC-5: Schedule Fitness Class`** ([`Seq_3_UC5_Schedule_Fitness_Class.png`](./docs/Seq_3_UC5_Schedule_Fitness_Class.png)) and [`Seq_4_UC2_UC5_Trainer_Roster_PT.png`](./docs/Seq_4_UC2_UC5_Trainer_Roster_PT.png).

Rather than adding arbitrary out-of-scope features, every database table, API endpoint, business rule, UI screen, and automated test in this repository directly realizes the models, diagrams, and requirements defined in the SRS:

1. **Class Diagram → Relational Data Model (`backend/models.py`):**
   Every entity and enum in the SRS Class Diagram (`fig7_4_class_diagram`) is implemented as a SQLAlchemy ORM model across **15 tables** and **5 enums**:
   - **Enums:** `UserRole` (`MEMBER`, `RECEPTIONIST`, `TRAINER`, `ADMIN`), `SubscriptionStatus` (`ACTIVE`, `FROZEN`, `EXPIRED`, `CANCELLED`), `BookingStatus` (`HELD`, `CONFIRMED`, `WAITLISTED`, `CANCELLED`), `AttendanceStatus` (`PRESENT`, `ABSENT`), `PaymentMethodType` (`CASH`, `CARD`).
   - **Tables:** `User`, `DigitalQRPass`, `MembershipPlan`, `Subscription`, `FitnessClass`, `Booking`, `AnalyticsReport`, `AttendanceLog`, `PromoCode`, `Payment`, `PaymentLineItem`, `GymFacility`, `StudioRoom`, `TurnstileGate`, `NotificationLog`.
2. **Sequence Diagrams → Atomic Transactions & Services (`backend/services.py` & `backend/main.py`):**
   - **Check-in Sequence (`fig7_1`):** QR token verification → subscription status check (`ACTIVE` allowed; `FROZEN` / `EXPIRED` / `CANCELLED` denied) → live facility capacity enforcement (`current_occupancy / max_capacity`) → automatic Personal Training (`pt_session_balance`) deduction when a confirmed PT booking exists.
   - **Booking & Payment Rollback Sequence (`fig7_2`):** 15-minute temporary seat hold (`HELD`) → payment card authorization sandbox (`PaymentGatewayClient`) → automatic transactional rollback (releasing the held seat) on card decline → automatic FIFO promotion from `WAITLISTED` to `CONFIRMED` on booking cancellation.
   - **Trainer Roster Sequence (`fig7_3`):** Conflict-free studio room scheduling and per-member `PRESENT` / `ABSENT` attendance marking with PT deduction.
3. **Functional & Non-Functional Requirements (`FR-1.1`–`FR-4.3`, `NFR-1.1`–`NFR-3.2`):**
   - **NFR-1.2 Bilingual & Adaptive UI:** Built-in instant **English (LTR) ↔ Arabic (RTL)** switcher + **Light / Dark mode** toggle (`#0F2A6B` / `#1E3A8A` Navy Blue & White theme matching the SRS identity).
   - **NFR Security:** `bcrypt` password hashing, automatic **15-minute lockout after 3 failed login attempts**, **AES-256-GCM** encryption for sensitive PII (`national_id_enc`, `card_token_enc`), HMAC-SHA256 Bearer authentication, and strict **RBAC** per endpoint and tab.
   - **NFR-1.7 Backup & Reporting:** One-click SQLite snapshot backup (`backend/backups/`) and real-time **PDF** (ReportLab) & **CSV** analytics export.

---

### 2. SRS-to-Code Traceability Matrix

| SRS Scope | Key Implemented Behavior | Backend Implementation | Frontend Screen |
| :--- | :--- | :--- | :--- |
| **Auth & RBAC (`NFR`)** | Role isolation, `bcrypt`, 3-attempt 15m lockout, password change, AES-256 PII | [`security.py`](./backend/security.py), [`main.py`](./backend/main.py) | [`LoginPage.jsx`](./frontend/src/pages/LoginPage.jsx), [`ProfilePage.jsx`](./frontend/src/pages/ProfilePage.jsx) |
| **UC-1: Join / Pay / Renew / Upgrade** | 5 EGP tiers, promo codes, prorated upgrade calc, Card Approve/Decline rollback sandbox | [`services.py`](./backend/services.py), `/api/subscriptions/pay` | [`MemberDashboard.jsx`](./frontend/src/pages/MemberDashboard.jsx) |
| **UC-2: QR Gate Check-In & Occupancy** | QR scan & validation, active/frozen/expired gate rules, live occupancy (`maxCapacity = 50`), check-out (`-1`) | `/api/gate/scan`, `/api/gate/checkout` | [`TurnstileKiosk.jsx`](./frontend/src/pages/TurnstileKiosk.jsx) |
| **UC-3: Member Onboarding & Desk** | Receptionist member registration + auto QR Pass, manual override check-in, cash settlement | `/api/members/register`, `/api/gate/manual-checkin` | [`ReceptionDesk.jsx`](./frontend/src/pages/ReceptionDesk.jsx) |
| **UC-4: Fitness Class Booking & Waitlist** | Browse schedule, 15-min `HELD` seat timer, confirm payment, `WAITLISTED` FIFO auto-promotion | `/api/bookings/hold`, `/api/bookings/waitlist` | [`ClassBookingPage.jsx`](./frontend/src/pages/ClassBookingPage.jsx) |
| **UC-5: Trainer Portal & Roster** | Room conflict check, schedule class, mark `PRESENT`/`ABSENT`, auto PT balance deduction | `/api/classes`, `/api/classes/{id}/attendance` | [`TrainerPortal.jsx`](./frontend/src/pages/TrainerPortal.jsx) |
| **UC-6: Freeze / Unfreeze / Cancel** | Enforces max **30 freeze days/year**, unfreeze restoration, cancellation flow | `/api/subscriptions/{id}/freeze` | [`MemberDashboard.jsx`](./frontend/src/pages/MemberDashboard.jsx), [`ReceptionDesk.jsx`](./frontend/src/pages/ReceptionDesk.jsx) |
| **UC-7: Admin Analytics, Alerts & Backup** | Revenue, attendance rate, peak hours, **PDF/CSV** export, **7d / 3d** expiry alerts, DB backup, Notification Inbox | [`services.py`](./backend/services.py), `/api/reports/*`, `/api/notifications` | [`AdminDashboard.jsx`](./frontend/src/pages/AdminDashboard.jsx), [`NotificationsPage.jsx`](./frontend/src/pages/NotificationsPage.jsx) |

---

### 3. Tech Stack & Repository Structure

- **Backend:** Python, FastAPI, Uvicorn, SQLAlchemy, SQLite, Pydantic, `qrcode[pil]`, `reportlab`, `bcrypt`, `cryptography` (AES-256-GCM)
- **Frontend:** React, Vite 6, Tailwind CSS v4, `lucide-react`

```text
gym-web-app/
├── Gym_Membership_Manager_SRS_Final.docx   # Master SRS specification (1:1 source of truth)
├── start_app.bat                           # Windows one-click launcher (Backend + Frontend + Browser)
├── start_app.ps1                           # PowerShell launcher script
├── backend/
│   ├── main.py                             # FastAPI routes, RBAC, lockout & lifecycle orchestration
│   ├── models.py                           # 15 SQLAlchemy tables + 5 SRS enums
│   ├── database.py                         # SQLite engine, session & DB snapshot backup helper
│   ├── security.py                         # bcrypt, AES-256-GCM, Bearer token & RBAC guards
│   ├── services.py                         # QR gen, Payment sandbox, Notifications, PDF/CSV Analytics
│   ├── seed.py                             # Deterministic SRS demo seed data (runs on startup)
│   ├── requirements.txt                    # Python dependencies
│   └── tests/test_api.py                   # 8 end-to-end API integration tests
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js                      # Binds 127.0.0.1:5173 & proxies /api -> 127.0.0.1:8000
    └── src/
        ├── App.jsx                         # RBAC navigation shell, Live Occupancy bar, EN/AR, Dark/Light
        ├── api.js                          # Fetch wrapper + PDF/CSV file download helper
        ├── i18n.js                         # English & Arabic translation dictionaries
        ├── index.css                       # Tailwind CSS v4 + dark mode variant
        └── pages/                          # Login, Member, Classes, Kiosk, Reception, Trainer, Admin, Inbox, Profile
```

---

### 4. Seeded Plans, Promo Codes & Demo Accounts

On first launch, [`seed.py`](./backend/seed.py) initializes **Benha Fit Core Gym** (`max_capacity = 50`), 3 studio rooms, 2 turnstile gates, and the following test data:

#### Membership Plans (`EGP`)
| Plan Name | Duration | Price | Included Classes | Perks |
| :--- | :--- | :--- | :--- | :--- |
| **Monthly** | 30 days | `600 EGP` | 8 | Gym Floor + 8 Group Classes |
| **Quarterly** | 90 days | `1,600 EGP` | 24 | Gym Floor + 24 Group Classes + Locker |
| **Annual** | 365 days | `5,500 EGP` | Unlimited (`999`) | Unlimited Group Classes + Free Guest Pass/Mo |
| **VIP** | 365 days | `9,000 EGP` | Unlimited (`999`) | Unlimited Classes + 6 PT Sessions + Sauna & Spa |
| **Student Pass** | 30 days | `400 EGP` | 6 | Off-Peak & Standard Access (Valid Student ID) |

#### Promo Codes (`FR-4.3`)
- `WELCOME10` (10% off — active) · `STUDENT20` (20% off — active) · `SUMMER15` (15% off — active) · `OLD50` (50% off — **expired** for negative testing)

#### Quick Demo Accounts (Password for all: `Gym@123`)
| Role | Email | Key SRS Scenario |
| :--- | :--- | :--- |
| **Admin** | `admin@gym.com` | Revenue analytics, PDF/CSV export, 7d/3d expiry alerts, DB backup |
| **Receptionist** | `reception@gym.com` | Register new member + QR, manual check-in, freeze/cash settlement |
| **Trainer** | `trainer.omar@gym.com` / `trainer.sara@gym.com` | Schedule classes without conflicts, mark attendance, deduct PT |
| **Member (VIP Active)** | `ahmed@gym.com` (`QR-MEM-1001`) | Active VIP plan, 6 PT sessions balance, plan upgrade & bookings |
| **Member (3d Expiring)** | `mona@gym.com` (`QR-MEM-1002`) | Active Monthly plan expiring in **3 days** (alert trigger test) |
| **Member (Frozen)** | `karim@gym.com` (`QR-MEM-1003`) | `FROZEN` status — tests Gate `Access Denied` & `Unfreeze` |
| **Member (Expired)** | `nour@gym.com` (`QR-MEM-1004`) | `EXPIRED` status — tests Gate denial & renewal payment |
| **Member (7d Expiring)** | `youssef@gym.com` (`QR-MEM-1005`) | Active Annual plan expiring in **7 days** (alert trigger test) |

---

### 5. Quick Start & Verification

#### Option A — Windows One-Click Launch
1. Double-click [`start_app.bat`](./start_app.bat) (launches FastAPI on `:8000`, Vite on `:5173`, and opens the browser automatically).
2. Open **`http://127.0.0.1:5173`** (or **`http://localhost:5173`**) · API Docs: **`http://127.0.0.1:8000/docs`**.

#### Option B — Manual Setup
```powershell
# 1. Backend
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload

# 2. Frontend (in a second terminal)
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

#### Automated Tests & Production Build
```powershell
python backend/tests/test_api.py   # Runs 8 end-to-end SRS integration tests
cd frontend; npm run build         # Verifies production Vite bundle
```

---
---

<a name="-التوثيق-باللغة-العربية"></a>
<div dir="rtl">

## 🇪🇬 التوثيق باللغة العربية

### 1. نبذة عن المشروع ومنهجية البناء المطابقة للـ SRS (1:1)

تطبيق **إدارة عضويات الجيم (Benha Fit Core Gym)** هو نظام ويب متكامل (Full-Stack) تم تصميمه وتطويره **بالمطابقة الكاملة (1:1)** مع وثيقة توصيف المتطلبات الهندسية النهائية المرفقة في جذر المستودع:

📄 **[`Gym_Membership_Manager_SRS_Final.docx`](./Gym_Membership_Manager_SRS_Final.docx)** &nbsp;|&nbsp; 📑 **[`التقرير النهائي المجمّع (PDF)`](./docs/Gym_Membership_Manager_Final_Report.pdf)**

#### فريق العمل ومستندات التسليم النهائي
- **المجلد المنظم الكامل (`00`–`07` + التقرير المجمّع):** [`Gym_Membership_Manager_Final_Submission/`](./Gym_Membership_Manager_Final_Submission)
- **أعضاء الفريق:** **حذيفة محمد عبد الظاهر** (`UC-1`, `UC-4`) · **زياد أحمد عباس** (`UC-2`, `UC-6`) · **محمد أحمد محمد عبد السميع** (`UC-3`) · **اياد وليد فتحي** (`UC-5`) · **ملك هاني** (`UC-7`)
- **مخططات تدفق البيانات (DFD):** [`DFD_Context_Diagram.png`](./docs/DFD_Context_Diagram.png) و [`DFD_Level_0.png`](./docs/DFD_Level_0.png)
- **مخططات التتابع الـ 4:** تغطي `UC-1`, `UC-2`, `UC-4`, والمخطط الرابع الجديد لـ **`UC-5: Schedule Fitness Class`** ([`Seq_3_UC5_Schedule_Fitness_Class.png`](./docs/Seq_3_UC5_Schedule_Fitness_Class.png)) مع [`Seq_4_UC2_UC5_Trainer_Roster_PT.png`](./docs/Seq_4_UC2_UC5_Trainer_Roster_PT.png).

لم تتم إضافة أي ميزات عشوائية خارج نطاق الوثيقة؛ بل يرتبط كل جدول في قاعدة البيانات، وكل نقطة API، وكل شاشة في الواجهة، وكل اختبار برمجي ارتباطاً مباشراً بمخططات ومتطلبات الـ SRS:

1. **تحويل مخطط الفئات (Class Diagram) إلى قاعدة بيانات حقيقية (`backend/models.py`):**
   تم تنفيذ جميع الكيانات وحالات الـ Enums الموجودة في مخطط الـ Class Diagram (`fig7_4`) عبر **15 جدولاً** و **5 تعدادات (Enums)**:
   - **الحالات (Enums):** الأدوار `UserRole` (`MEMBER`, `RECEPTIONIST`, `TRAINER`, `ADMIN`)، حالة العضوية `SubscriptionStatus` (`ACTIVE`, `FROZEN`, `EXPIRED`, `CANCELLED`)، حالة الحجز `BookingStatus` (`HELD`, `CONFIRMED`, `WAITLISTED`, `CANCELLED`)، حالة الحضور `AttendanceStatus` (`PRESENT`, `ABSENT`)، وطريقة الدفع `PaymentMethodType` (`CASH`, `CARD`).
   - **الجداول:** `User`, `DigitalQRPass`, `MembershipPlan`, `Subscription`, `FitnessClass`, `Booking`, `AnalyticsReport`, `AttendanceLog`, `PromoCode`, `Payment`, `PaymentLineItem`, `GymFacility`, `StudioRoom`, `TurnstileGate`, `NotificationLog`.
2. **تحويل مخططات التتابع (Sequence Diagrams) إلى خدمات ومعاملات ذرية (`backend/services.py`):**
   - **دخول البوابة عبر الـ QR (`fig7_1`):** مسح الكود ← التحقق من سريان العضوية (يُسمح لـ `ACTIVE` ويُرفض `FROZEN` و `EXPIRED` و `CANCELLED`) ← فحص السعة الاستيعابية اللحظية للجيم (`50` عضو) ← خصم حصة تدريب شخصي PT تلقائياً إذا كان لدى العضو حصة PT مؤكدة.
   - **الدفع والحجز والتراجع التلقائي (`fig7_2`):** حجز مقعد مؤقت `HELD` لمدة 15 دقيقة ← محاكاة بوابة الدفع (`PaymentGatewayClient`) ← التراجع الفوري وإلغاء الحجز المؤقت (Rollback) عند رفض البطاقة ← الترقية التلقائية (FIFO) لأول منتظر في `WAITLISTED` عند إلغاء أي عضو لحجزه.
   - **كشف المدرب والحضور (`fig7_3`):** جدولة الحصص داخل القاعات مع منع تعارض المواعيد، ورصد الحضور/الغياب مع خصم رصيد الـ PT.
3. **تغطية المتطلبات الوظيفية وغير الوظيفية (`FR-1.1`–`FR-4.3` و `NFR-1.1`–`NFR-3.2`):**
   - **ثنائية اللغة والهوية البصرية (`NFR-1.2`):** التبديل الفوري بين **العربية (RTL) والإنجليزية (LTR)** مع الوضعين **النهاري والليلي** وبنفس ألوان الهوية في الملف (الأزرق الكحلي والأبيض).
   - **الأمان والتشفير:** تشفير كلمات المرور بـ `bcrypt`، قفل الحساب تلقائياً لمدة **15 دقيقة بعد 3 محاولات دخول خاطئة**، تشفير البيانات الحساسة (`الرقم القومي` و`بيانات البطاقة`) بخوارزمية **AES-256-GCM**، وعزل الصلاحيات عبر **RBAC**.
   - **التقارير والنسخ الاحتياطي (`NFR-1.7`):** تصدير فوري لتقارير التحليلات بصيغتي **PDF** و **CSV**، وإطلاق تنبيهات انتهاء العضوية قبل **7 أيام و 3 أيام**، وإنشاء نسخة احتياطية فورية لقاعدة البيانات داخل `backend/backups/`.

---

### 2. مصفوفة تتبع المتطلبات (SRS Traceability Matrix)

| حالة الاستخدام / المتطلب في الـ SRS | الوظيفة المنفذة فعلياً | ملفات الـ Backend | شاشة الـ Frontend |
| :--- | :--- | :--- | :--- |
| **الدخول والأمان (`NFR`)** | عزل الأدوار RBAC، قفل 3 محاولات، تغيير كلمة المرور، تشفير AES-256 | [`security.py`](./backend/security.py), [`main.py`](./backend/main.py) | [`LoginPage.jsx`](./frontend/src/pages/LoginPage.jsx), [`ProfilePage.jsx`](./frontend/src/pages/ProfilePage.jsx) |
| **UC-1: الاشتراك والدفع والترقية** | الباقات الـ 5 بالجنيه، أكواد الخصم، حساب فرق الترقية، محاكاة رفض البطاقة | [`services.py`](./backend/services.py), `/api/subscriptions/pay` | [`MemberDashboard.jsx`](./frontend/src/pages/MemberDashboard.jsx) |
| **UC-2: بوابة الـ QR والسعة اللحظية** | مسح QR، السماح/الرفض حسب الحالة، عداد المتواجدين (`50`)، محاكاة الخروج (`-1`) | `/api/gate/scan`, `/api/gate/checkout` | [`TurnstileKiosk.jsx`](./frontend/src/pages/TurnstileKiosk.jsx) |
| **UC-3: مكتب الاستقبال والتسجيل** | تسجيل عضو جديد وإصدار QR فوري، الدخول اليدوي عند نسيان الهاتف، الدفع النقدي | `/api/members/register`, `/api/gate/manual-checkin` | [`ReceptionDesk.jsx`](./frontend/src/pages/ReceptionDesk.jsx) |
| **UC-4: حجز الحصص وقائمة الانتظار** | استعراض الحصص، حجز مؤقت 15 دقيقة، تأكيد الدفع، ترقية `WAITLISTED` تلقائياً | `/api/bookings/hold`, `/api/bookings/waitlist` | [`ClassBookingPage.jsx`](./frontend/src/pages/ClassBookingPage.jsx) |
| **UC-5: بوابة المدرب وكشف الحضور** | جدولة الحصص بدون تعارض قاعات، تسجيل `PRESENT`/`ABSENT`، خصم حصص PT | `/api/classes`, `/api/classes/{id}/attendance` | [`TrainerPortal.jsx`](./frontend/src/pages/TrainerPortal.jsx) |
| **UC-6: التجميد وفك التجميد والإلغاء** | تطبيق حد التجميد الأقصى (**30 يوماً سنوياً**)، استئناف الاشتراك، أو إلغاؤه | `/api/subscriptions/{id}/freeze` | [`MemberDashboard.jsx`](./frontend/src/pages/MemberDashboard.jsx), [`ReceptionDesk.jsx`](./frontend/src/pages/ReceptionDesk.jsx) |
| **UC-7: لوحة المدير والتقارير والإشعارات** | الإيرادات ومعدل الحضور وذروة الساعات، تصدير **PDF/CSV**، تنبيهات 7 و3 أيام، النسخ الاحتياطي، سجل الإشعارات | [`services.py`](./backend/services.py), `/api/reports/*`, `/api/notifications` | [`AdminDashboard.jsx`](./frontend/src/pages/AdminDashboard.jsx), [`NotificationsPage.jsx`](./frontend/src/pages/NotificationsPage.jsx) |

---

### 3. الباقات وأكواد الخصم وحسابات التجربة (Seed Data)

عند تشغيل السيرفر لأول مرة، يقوم ملف [`seed.py`](./backend/seed.py) بتهيئة بيانات **نادي بنها فيت (Benha Fit Core Gym)** تلقائياً:

- **الباقات الـ 5 بالجنيه المصري (`EGP`):**
  1. `Monthly`: 30 يوم — `600 ج.م` (8 حصص)
  2. `Quarterly`: 90 يوم — `1,600 ج.م` (24 حصة)
  3. `Annual`: 365 يوم — `5,500 ج.م` (حصص غير محدودة)
  4. `VIP`: 365 يوم — `9,000 ج.م` (حصص غير محدودة + 6 جلسات PT + سبا وساونا)
  5. `Student Pass`: 30 يوم — `400 ج.م` (6 حصص)
- **أكواد الخصم:** `WELCOME10` (10%) · `STUDENT20` (20%) · `SUMMER15` (15%) · `OLD50` (50% منتهي الصلاحية للاختبار).
- **حسابات التجربة (كلمة المرور الموحدة لجميع الحسابات: `Gym@123`):**

| الدور (Role) | البريد الإلكتروني | الحالة / الغرض من الاختبار |
| :--- | :--- | :--- |
| **المدير (Admin)** | `admin@gym.com` | التحليلات، تصدير PDF/CSV، تنبيهات الانتهاء، النسخ الاحتياطي |
| **الاستقبال (Receptionist)** | `reception@gym.com` | تسجيل الأعضاء، الدخول اليدوي، التجميد والدفع النقدي |
| **المدرب (Trainer)** | `trainer.omar@gym.com` / `trainer.sara@gym.com` | جدولة الحصص، كشف الحضور، وخصم حصص الـ PT |
| **عضو (VIP ساري)** | `ahmed@gym.com` (`QR-MEM-1001`) | اشتراك VIP ساري + رصيد 6 جلسات PT |
| **عضو (ينتهي خلال 3 أيام)** | `mona@gym.com` (`QR-MEM-1002`) | لاختبار تنبيهات الانتهاء خلال 3 أيام |
| **عضو (مجمّد)** | `karim@gym.com` (`QR-MEM-1003`) | لاختبار رفض البوابة (`Access Denied`) وفك التجميد |
| **عضو (منتهي)** | `nour@gym.com` (`QR-MEM-1004`) | لاختبار رفض البوابة وإعادة التجديد |
| **عضو (ينتهي خلال 7 أيام)** | `youssef@gym.com` (`QR-MEM-1005`) | لاختبار تنبيهات الانتهاء خلال 7 أيام |

---

### 4. طريقة التشغيل والاختبار

#### التشغيل السريع على ويندوز (ضغطة واحدة)
1. افتح مجلد المشروع واضغط دبل كليك على [`start_app.bat`](./start_app.bat).
2. سيفتح الخادم الخلفي (`:8000`) والواجهة الأمامية (`:5173`) والمتصفح تلقائياً على الرابط: **`http://127.0.0.1:5173`** (وتوثيق الـ API على **`http://127.0.0.1:8000/docs`**).

#### التشغيل اليدوي (من الـ Terminal)
```powershell
# 1. تشغيل الباك إند
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload

# 2. تشغيل الواجهة الأمامية (في نافذة أخرى)
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

#### تشغيل الاختبارات الآلية وبناء الإنتاج
```powershell
python backend/tests/test_api.py   # تشغيل 8 اختبارات تكامل شاملة لجميع الـ APIs
cd frontend; npm run build         # التحقق من بناء الواجهة للإنتاج
```

</div>

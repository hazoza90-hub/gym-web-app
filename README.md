# Gym Membership Manager Web Application

Built strictly 1:1 to `Gym_Membership_Manager_SRS_Final.docx` (included at the repository root) covering `FR-1.1`–`FR-4.3`, `NFR-1.1`–`NFR-3.2`, `UC-1`–`UC-7`, Class Diagram, and Sequence Diagrams.

## Quick Start

### Option 1: Windows One-Click Launcher
Double-click `start_app.bat` (or run `start_app.ps1`) to launch the FastAPI backend (`127.0.0.1:8000`) and Vite frontend (`127.0.0.1:5173`) and open the browser automatically.

### Option 2: Manual terminals
1. **Backend (FastAPI + SQLite on port 8000):**
   ```powershell
   cd backend
   pip install -r requirements.txt
   python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Frontend (React + Vite + Tailwind CSS on port 5173):**
   ```powershell
   cd frontend
   npm install
   npm run dev -- --host 127.0.0.1 --port 5173
   ```

## Demo Accounts (Password: `Gym@123`)
- **Admin:** `admin@gym.com`
- **Receptionist:** `sara@gym.com`
- **Trainer (Yoga & Mobility):** `omar@gym.com`
- **Trainer (Strength & HIIT):** `karim@gym.com`
- **Members:**
  - `ahmed@gym.com` (Active Annual + PT Balance)
  - `mona@gym.com` (Frozen Membership — tests `Access Denied` & `Unfreeze`)
  - `youssef@gym.com` (Expired Membership — tests expiry & renewal)
  - `nour@gym.com` (Expires in 3 days — tests 3d alert)
  - `tarek@gym.com` (Expires in 7 days — tests 7d alert)

## Verification
```powershell
python backend/tests/test_api.py
cd frontend; npm run build
```

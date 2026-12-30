# CivicLens — AI-Powered Civic Issue Reporting & Governance Transparency Platform

> **"See the Issues. Track the Action. Measure the Impact."**

CivicLens is a full-stack civic intelligence platform connecting citizens with municipal authorities through real-time computer vision issue classification, multi-signal duplicate detection, transparent priority scoring, before/after resolution verification, interactive Leaflet/OpenStreetMap tracking, and politically neutral historical governance analytics.

---

## Architecture & Folder Structure

```text
civiLens/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint, CORS, static uploads, lifespan seed
│   │   ├── config.py                # Environment configuration (Supabase, AI, JWT)
│   │   ├── database.py              # SQLAlchemy engine & sample dataset initialization
│   │   ├── models.py                # Relational ORM models
│   │   ├── schemas.py               # Pydantic request/response contracts
│   │   ├── routers/
│   │   │   ├── auth.py              # Register, Login, Me, Demo Accounts
│   │   │   ├── ai.py                # Image classification, Duplicate scan, Priority, Verification
│   │   │   ├── complaints.py        # CRUD, Status workflow, Assignment, Resolution, Feedback
│   │   │   ├── analytics.py         # Governance Analytics, Period Comparison, AI Assistant
│   │   │   └── admin.py             # RBAC Users, Departments, Categories, Periods, Audit Logs
│   │   └── services/
│   │       ├── ai_vision.py         # YOLO / Gemini / OpenAI / OpenCV Vision + SSIM Verification
│   │       ├── duplicate_service.py # Haversine GPS + TF-IDF + Image Embedding similarity
│   │       ├── priority_engine.py   # Transparent extensible rule-based scoring (0–100)
│   │       ├── analytics_service.py # Live DB aggregations & period comparisons
│   │       ├── assistant_service.py # Grounded Governance AI Assistant (DB facts -> LLM)
│   │       ├── auth_service.py      # JWT auth & role-based access control
│   │       └── storage_service.py   # Supabase Storage + local uploads fallback
│   ├── .env.example
│   ├── render.yaml
│   └── requirements.txt
├── database/
│   ├── schema.sql                   # Complete PostgreSQL schema + RLS policies + Storage bucket
│   ├── seed.sql                     # Sample municipality, wards (GeoJSON), departments, periods
│   └── SUPABASE_SETUP.md            # Step-by-step Supabase configuration guide
└── frontend/
    ├── src/
    │   ├── components/              # CivicMap (Leaflet), Navbar, Footer, StatusBadge, ProtectedRoute
    │   ├── context/AuthContext.jsx  # JWT Auth state
    │   ├── lib/api.js & supabase.js # REST API client & optional Supabase JS client
    │   └── pages/                   # Landing, Auth, Citizen, Authority, Admin, Analytics, Map, Track, Detail
    ├── .env.example
    ├── vercel.json
    └── package.json
```

---

## AI Model Integration Instructions

CivicLens runs all AI inference inside the Python FastAPI backend (`backend/app/services/`) and never fabricates confidence scores or analytics:

1. **Image Classification (`POST /api/ai/classify`)**
   - Supported categories: `Pothole`, `Garbage Overflow`, `Damaged Streetlight`, `Drainage Problem`.
   - **Option A — Custom YOLOv8 Weights (Recommended for Production):**
     1. Install Ultralytics: `pip install ultralytics`
     2. Place your trained `.pt` weights (trained on the 4 civic classes) in `backend/models/civiclens_yolov8.pt`.
     3. Set `YOLO_MODEL_PATH=./models/civiclens_yolov8.pt` and `AI_VISION_PROVIDER=yolo` in `backend/.env`.
   - **Option B — Multimodal Vision LLM:**
     - Set `GEMINI_API_KEY` (or `OPENAI_API_KEY`) in `backend/.env`.
   - **Option C — Local OpenCV Feature Analyzer (Default out-of-the-box):**
     - When custom YOLO weights or Vision API keys are not configured, `OpenCVFeatureAnalyzer` computes real deterministic OpenCV color/edge/texture descriptors and explicitly reports `is_production_model: false` with a notice prompting the citizen to confirm or correct the category.

2. **Duplicate Complaint Detection (`POST /api/ai/check-duplicates`)**
   - Evaluates active open complaints within 500m using Haversine GPS distance, category match, `scikit-learn` TF-IDF description cosine similarity, and 56-dim OpenCV HSV/spatial/Sobel image embedding cosine similarity. Officers confirm duplicates manually; unrelated complaints are never auto-merged.

3. **Intelligent Priority Recommendation (`POST /api/ai/recommend-priority`)**
   - Transparent rule-based 0–100 scoring (`Low`, `Medium`, `High`, `Critical`) behind `BasePriorityModel` so ML regressors can be plugged in seamlessly.

4. **Before/After Resolution Verification (`POST /api/ai/verify-resolution/{id}`)**
   - Uses `skimage.metrics.structural_similarity` (SSIM), HSV histogram correlation, and edge-clutter delta to classify resolution into `Appears resolved`, `Partially resolved`, `Issue still visible`, or `Unable to verify`. Human officer confirmation is strictly required before closing a complaint as `Resolved`.

5. **Civic Governance AI Assistant (`POST /api/analytics/assistant`)**
   - Executes real database queries via `analytics_service.py` first, then passes **only** the verified JSON statistics to Gemini/OpenAI (if configured in `backend/.env`), or formats a deterministic data summary directly from the queried database records.

---

## Local Installation & Running

### 1. Backend (FastAPI)

```bash
cd backend
cp .env.example .env
# Optional: configure DATABASE_URL, SUPABASE_URL, GEMINI_API_KEY, or YOLO_MODEL_PATH in .env
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

FastAPI runs at `http://localhost:8000` (Swagger docs at `http://localhost:8000/docs`).
Without external Supabase credentials, CivicLens automatically initializes a local SQLite database (`backend/data/civiclens.db`) and stores uploaded photos in `backend/uploads/`.

### 2. Frontend (React + Vite)

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`.

### Demo Credentials (Pre-seeded)
- **Citizen:** `citizen@civiclens.org` / `Citizen@123`
- **Municipal Authority:** `authority@civiclens.org` / `Authority@123`
- **Administrator:** `admin@civiclens.org` / `Admin@123`

---

## Supabase & Cloud Deployment

1. **Database & Storage (Supabase):** Follow [`database/SUPABASE_SETUP.md`](./database/SUPABASE_SETUP.md) to run `database/schema.sql` and `database/seed.sql`.
2. **Backend (Render):** Deploy `backend/` using `backend/render.yaml` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`) and set production environment variables (`DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `JWT_SECRET`, `FRONTEND_ORIGIN`, `GEMINI_API_KEY` / `OPENAI_API_KEY`).
3. **Frontend (Vercel):** Deploy `frontend/` with `VITE_API_BASE_URL` pointing to your Render URL and `VITE_SUPABASE_URL` / `VITE_SUPABASE_ANON_KEY` (never expose `service_role` or LLM keys in frontend env vars).

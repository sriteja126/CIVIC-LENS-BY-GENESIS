# Supabase Configuration Guide for CivicLens

CivicLens is engineered for **Supabase PostgreSQL + Supabase Auth + Supabase Storage** in production, and also supports a local SQLite + JWT + local upload fallback when Supabase credentials are not yet configured so you can run and demo the entire stack locally right away.

## 1. Create a Supabase Project
1. Go to [supabase.com](https://supabase.com/) and create a new project.
2. Copy your **Project URL**, **Anon Public Key**, **Service Role Key** (keep strictly server-side!), and **Postgres Connection String** (`DATABASE_URL` under Project Settings -> Database).

## 2. Initialize Database Schema & RLS Policies
1. Open the **SQL Editor** in your Supabase Dashboard.
2. Run the full contents of [`database/schema.sql`](./schema.sql).
3. Run [`database/seed.sql`](./seed.sql) to populate the sample municipality, 5 wards (with GeoJSON polygons), 4 departments, issue categories, and 2 neutral administration periods.

## 3. Configure Supabase Authentication
1. Under **Authentication -> Providers**, ensure Email/Password sign-up is enabled.
2. When a user signs up via Supabase Auth, create or sync their row in `public.profiles` with `role IN ('citizen', 'authority', 'admin')`.
3. In **Project Settings -> API**, copy the **JWT Secret** if you want FastAPI to verify Supabase JWTs locally, or set `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` in `backend/.env`.

## 4. Storage Bucket
`schema.sql` automatically creates the `complaint-images` storage bucket and sets public-read + authenticated-upload policies. Verify under **Storage -> Buckets** that `complaint-images` exists.

## 5. Environment Variables
- Copy `backend/.env.example` to `backend/.env` and fill in `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY`, `DATABASE_URL`.
- Copy `frontend/.env.example` to `frontend/.env` and fill in `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`.
- **Security Note:** Never put `SUPABASE_SERVICE_ROLE_KEY`, `OPENAI_API_KEY`, or `GEMINI_API_KEY` in `frontend/.env`!

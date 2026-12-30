-- CivicLens Database Schema for Supabase (PostgreSQL)
-- Run this in your Supabase SQL Editor to initialize tables, indexes, and RLS policies.

-- Enable UUID generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Profiles (extends Supabase auth.users)
CREATE TABLE IF NOT EXISTS profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT UNIQUE,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'citizen' CHECK (role IN ('citizen', 'authority', 'admin')),
    phone TEXT UNIQUE NOT NULL,
    address TEXT,
    municipality_id UUID,
    ward_id UUID,
    department_id UUID,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Municipalities
CREATE TABLE IF NOT EXISTS municipalities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL,
    country TEXT NOT NULL DEFAULT 'India',
    center_lat DOUBLE PRECISION NOT NULL,
    center_lng DOUBLE PRECISION NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Wards
CREATE TABLE IF NOT EXISTS wards (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    municipality_id UUID NOT NULL REFERENCES municipalities(id) ON DELETE CASCADE,
    ward_number TEXT NOT NULL,
    name TEXT NOT NULL,
    center_lat DOUBLE PRECISION NOT NULL,
    center_lng DOUBLE PRECISION NOT NULL,
    boundary_geojson JSONB,
    population INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (municipality_id, ward_number)
);

-- 4. Departments
CREATE TABLE IF NOT EXISTS departments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    municipality_id UUID REFERENCES municipalities(id) ON DELETE SET NULL,
    name TEXT NOT NULL UNIQUE,
    code TEXT NOT NULL UNIQUE,
    description TEXT,
    contact_email TEXT,
    sla_hours INTEGER NOT NULL DEFAULT 72,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Administration Periods (for neutral historical governance transparency)
CREATE TABLE IF NOT EXISTS administration_periods (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    municipality_id UUID NOT NULL REFERENCES municipalities(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    term_name TEXT NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    data_completeness_note TEXT DEFAULT 'Verified municipal record',
    is_sample_data BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Issue Categories (admin-configurable)
CREATE TABLE IF NOT EXISTS issue_categories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL UNIQUE,
    slug TEXT NOT NULL UNIQUE,
    default_department_code TEXT,
    base_severity_score INTEGER NOT NULL DEFAULT 50,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Complaints
CREATE TABLE IF NOT EXISTS complaints (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tracking_id TEXT NOT NULL UNIQUE,
    citizen_id UUID NOT NULL REFERENCES profiles(id) ON DELETE RESTRICT,
    municipality_id UUID NOT NULL REFERENCES municipalities(id) ON DELETE RESTRICT,
    ward_id UUID REFERENCES wards(id) ON DELETE SET NULL,
    ward_name TEXT,
    category TEXT NOT NULL CHECK (category IN ('Pothole', 'Garbage Overflow', 'Damaged Streetlight', 'Drainage Problem')),
    ai_predicted_category TEXT,
    ai_confidence DOUBLE PRECISION,
    ai_model_mode TEXT,
    user_corrected_category BOOLEAN NOT NULL DEFAULT FALSE,
    description TEXT NOT NULL,
    before_image_url TEXT,
    after_image_url TEXT,
    image_embedding JSONB,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    address_label TEXT,
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High', 'Critical')),
    priority_score DOUBLE PRECISION NOT NULL DEFAULT 50.0,
    priority_factors JSONB,
    status TEXT NOT NULL DEFAULT 'Submitted' CHECK (
        status IN ('Submitted', 'Under Verification', 'Assigned', 'In Progress', 'Resolved', 'Rejected')
    ),
    assigned_department_id UUID REFERENCES departments(id) ON DELETE SET NULL,
    assigned_officer_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    administration_period_id UUID REFERENCES administration_periods(id) ON DELETE SET NULL,
    resolved_in_period_id UUID REFERENCES administration_periods(id) ON DELETE SET NULL,
    potential_duplicate_of UUID REFERENCES complaints(id) ON DELETE SET NULL,
    confirmed_duplicate_of UUID REFERENCES complaints(id) ON DELETE SET NULL,
    duplicate_similarity_score DOUBLE PRECISION,
    is_sample_data BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

-- 8. Complaint Assignments
CREATE TABLE IF NOT EXISTS complaint_assignments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    complaint_id UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    department_id UUID NOT NULL REFERENCES departments(id) ON DELETE RESTRICT,
    assigned_by UUID NOT NULL REFERENCES profiles(id) ON DELETE RESTRICT,
    assigned_to UUID REFERENCES profiles(id) ON DELETE SET NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. Complaint Status History (audit trail)
CREATE TABLE IF NOT EXISTS complaint_status_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    complaint_id UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    previous_status TEXT,
    new_status TEXT NOT NULL,
    changed_by UUID NOT NULL REFERENCES profiles(id) ON DELETE RESTRICT,
    changed_by_name TEXT,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. Resolution Verifications (AI before/after comparison + human confirmation)
CREATE TABLE IF NOT EXISTS resolution_verifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    complaint_id UUID NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    before_image_url TEXT,
    after_image_url TEXT NOT NULL,
    ai_verdict TEXT NOT NULL CHECK (
        ai_verdict IN ('Appears resolved', 'Partially resolved', 'Issue still visible', 'Unable to verify')
    ),
    ai_confidence DOUBLE PRECISION,
    visual_change_score DOUBLE PRECISION,
    ssim_score DOUBLE PRECISION,
    ai_notes TEXT,
    human_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    confirmed_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    confirmed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Complaint Feedback (citizen rating after resolution)
CREATE TABLE IF NOT EXISTS complaint_feedback (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    complaint_id UUID NOT NULL UNIQUE REFERENCES complaints(id) ON DELETE CASCADE,
    citizen_id UUID NOT NULL REFERENCES profiles(id) ON DELETE RESTRICT,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    issue_resolved_satisfactorily BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 12. System Activity Logs
CREATE TABLE IF NOT EXISTS system_activity_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    actor_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    actor_email TEXT,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT,
    details JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status);
CREATE INDEX IF NOT EXISTS idx_complaints_category ON complaints(category);
CREATE INDEX IF NOT EXISTS idx_complaints_ward_id ON complaints(ward_id);
CREATE INDEX IF NOT EXISTS idx_complaints_citizen_id ON complaints(citizen_id);
CREATE INDEX IF NOT EXISTS idx_complaints_admin_period ON complaints(administration_period_id);
CREATE INDEX IF NOT EXISTS idx_complaints_created_at ON complaints(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_status_history_complaint ON complaint_status_history(complaint_id, created_at);

-- Updated_at trigger
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_profiles_updated_at ON profiles;
CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS trg_complaints_updated_at ON complaints;
CREATE TRIGGER trg_complaints_updated_at
    BEFORE UPDATE ON complaints
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- =====================================================================
-- ROW LEVEL SECURITY (RLS) POLICIES
-- =====================================================================
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE complaints ENABLE ROW LEVEL SECURITY;
ALTER TABLE complaint_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE complaint_status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE resolution_verifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE complaint_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE municipalities ENABLE ROW LEVEL SECURITY;
ALTER TABLE wards ENABLE ROW LEVEL SECURITY;
ALTER TABLE departments ENABLE ROW LEVEL SECURITY;
ALTER TABLE administration_periods ENABLE ROW LEVEL SECURITY;
ALTER TABLE issue_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE system_activity_logs ENABLE ROW LEVEL SECURITY;

-- Helper function to check user role
CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS TEXT AS $$
    SELECT role FROM public.profiles WHERE id = auth.uid();
$$ LANGUAGE sql SECURITY DEFINER STABLE;

-- Public read access for transparency reference data and anonymized complaint locations/analytics
CREATE POLICY "Public read municipalities" ON municipalities FOR SELECT USING (TRUE);
CREATE POLICY "Public read wards" ON wards FOR SELECT USING (TRUE);
CREATE POLICY "Public read departments" ON departments FOR SELECT USING (TRUE);
CREATE POLICY "Public read administration_periods" ON administration_periods FOR SELECT USING (TRUE);
CREATE POLICY "Public read issue_categories" ON issue_categories FOR SELECT USING (TRUE);

-- Profiles: users read own profile; admins read/update all
CREATE POLICY "Users read own profile" ON profiles FOR SELECT USING (auth.uid() = id OR public.current_user_role() IN ('admin', 'authority'));
CREATE POLICY "Users update own profile" ON profiles FOR UPDATE USING (auth.uid() = id OR public.current_user_role() = 'admin');
CREATE POLICY "Admins insert profiles" ON profiles FOR INSERT WITH CHECK (auth.uid() = id OR public.current_user_role() = 'admin');

-- Complaints: public transparency read; citizens insert their own; authorities & admins update
CREATE POLICY "Public read complaints for transparency" ON complaints FOR SELECT USING (TRUE);
CREATE POLICY "Citizens create own complaints" ON complaints FOR INSERT WITH CHECK (auth.uid() = citizen_id);
CREATE POLICY "Authorities and admins update complaints" ON complaints FOR UPDATE USING (public.current_user_role() IN ('authority', 'admin'));

-- Status history & assignments & verifications
CREATE POLICY "Public read status history" ON complaint_status_history FOR SELECT USING (TRUE);
CREATE POLICY "Authenticated insert status history" ON complaint_status_history FOR INSERT WITH CHECK (
    auth.uid() = changed_by AND (public.current_user_role() IN ('authority', 'admin') OR EXISTS (SELECT 1 FROM complaints c WHERE c.id = complaint_id AND c.citizen_id = auth.uid()))
);

CREATE POLICY "Authorities read assignments" ON complaint_assignments FOR SELECT USING (public.current_user_role() IN ('authority', 'admin'));
CREATE POLICY "Authorities insert assignments" ON complaint_assignments FOR INSERT WITH CHECK (public.current_user_role() IN ('authority', 'admin'));

CREATE POLICY "Authorities read verifications" ON resolution_verifications FOR SELECT USING (TRUE);
CREATE POLICY "Authorities manage verifications" ON resolution_verifications FOR ALL USING (public.current_user_role() IN ('authority', 'admin'));

-- Feedback: citizens insert feedback on their own resolved complaints
CREATE POLICY "Public read feedback" ON complaint_feedback FOR SELECT USING (TRUE);
CREATE POLICY "Citizens create feedback for own complaints" ON complaint_feedback FOR INSERT WITH CHECK (
    auth.uid() = citizen_id AND EXISTS (SELECT 1 FROM complaints c WHERE c.id = complaint_id AND c.citizen_id = auth.uid())
);

-- Admin-only management for categories, departments, admin periods, logs
CREATE POLICY "Admins manage categories" ON issue_categories FOR ALL USING (public.current_user_role() = 'admin');
CREATE POLICY "Admins manage departments" ON departments FOR ALL USING (public.current_user_role() = 'admin');
CREATE POLICY "Admins manage administration periods" ON administration_periods FOR ALL USING (public.current_user_role() = 'admin');
CREATE POLICY "Admins read activity logs" ON system_activity_logs FOR SELECT USING (public.current_user_role() = 'admin');

-- =====================================================================
-- SUPABASE STORAGE BUCKET INSTRUCTIONS
-- =====================================================================
-- 1. Create a Storage Bucket named `complaint-images` (Public read enabled, or signed URLs).
-- 2. Storage Policy: Authenticated users can upload to `before/*`; Authorities/Admins can upload to `after/*`.
INSERT INTO storage.buckets (id, name, public)
VALUES ('complaint-images', 'complaint-images', TRUE)
ON CONFLICT (id) DO NOTHING;

CREATE POLICY "Public read complaint images" ON storage.objects
    FOR SELECT USING (bucket_id = 'complaint-images');

CREATE POLICY "Authenticated upload complaint images" ON storage.objects
    FOR INSERT WITH CHECK (bucket_id = 'complaint-images' AND auth.role() = 'authenticated');

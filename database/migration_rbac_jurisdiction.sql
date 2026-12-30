-- CivicLens Strict RBAC, Jurisdiction, OTP, Escalation & Notifications Migration
-- Safe to run on existing Supabase PostgreSQL databases (preserves all existing data).

-- 1. Extend municipalities with district
ALTER TABLE municipalities
    ADD COLUMN IF NOT EXISTS district TEXT;

-- 2. Extend profiles with RBAC verification, deactivation & session revocation columns
ALTER TABLE profiles
    ADD COLUMN IF NOT EXISTS designation TEXT,
    ADD COLUMN IF NOT EXISTS phone_verified BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS phone_verified_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS account_status TEXT NOT NULL DEFAULT 'active'
        CHECK (account_status IN ('pending_approval', 'active', 'deactivated')),
    ADD COLUMN IF NOT EXISTS deactivation_reason TEXT,
    ADD COLUMN IF NOT EXISTS deactivated_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS deactivated_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 1;

-- 3. Authority-to-Ward Jurisdiction Assignments (Strict Multi-Ward Ownership)
CREATE TABLE IF NOT EXISTS authority_ward_assignments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    authority_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    municipality_id UUID NOT NULL REFERENCES municipalities(id) ON DELETE CASCADE,
    ward_id UUID NOT NULL REFERENCES wards(id) ON DELETE CASCADE,
    is_shared BOOLEAN NOT NULL DEFAULT FALSE,
    assigned_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (authority_id, ward_id)
);

CREATE INDEX IF NOT EXISTS idx_awa_authority ON authority_ward_assignments(authority_id);
CREATE INDEX IF NOT EXISTS idx_awa_ward ON authority_ward_assignments(ward_id);
CREATE INDEX IF NOT EXISTS idx_awa_muni ON authority_ward_assignments(municipality_id);

-- 4. Extend complaints with SLA deadline & escalation tracking
ALTER TABLE complaints
    ADD COLUMN IF NOT EXISTS sla_deadline_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS is_escalated BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS escalated_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS escalated_by UUID REFERENCES profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS escalation_reason TEXT,
    ADD COLUMN IF NOT EXISTS escalation_count INTEGER NOT NULL DEFAULT 0;

-- 5. In-App Notifications
CREATE TABLE IF NOT EXISTS notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'info',
    entity_type TEXT,
    entity_id TEXT,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, is_read, created_at DESC);

-- 6. OTP Verifications (salted SHA-256 hash only, never plaintext OTP)
CREATE TABLE IF NOT EXISTS otp_verifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    phone TEXT NOT NULL,
    otp_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    purpose TEXT NOT NULL DEFAULT 'authority_verify',
    expires_at TIMESTAMPTZ NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    resend_count INTEGER NOT NULL DEFAULT 0,
    verified_at TIMESTAMPTZ,
    consumed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_otp_user ON otp_verifications(user_id, created_at DESC);

-- =====================================================================
-- STRICT ROW LEVEL SECURITY (RLS) POLICIES
-- =====================================================================

ALTER TABLE authority_ward_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE otp_verifications ENABLE ROW LEVEL SECURITY;

-- Helper functions for strict DB-level jurisdiction checks
CREATE OR REPLACE FUNCTION public.is_active_admin()
RETURNS BOOLEAN AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.profiles
        WHERE id = auth.uid()
          AND role = 'admin'
          AND is_active = TRUE
          AND account_status = 'active'
    );
$$ LANGUAGE sql SECURITY DEFINER STABLE;

CREATE OR REPLACE FUNCTION public.is_verified_authority()
RETURNS BOOLEAN AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.profiles
        WHERE id = auth.uid()
          AND role = 'authority'
          AND is_active = TRUE
          AND account_status = 'active'
          AND phone_verified = TRUE
    );
$$ LANGUAGE sql SECURITY DEFINER STABLE;

CREATE OR REPLACE FUNCTION public.authority_owns_ward(target_ward_id UUID)
RETURNS BOOLEAN AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.authority_ward_assignments awa
        WHERE awa.authority_id = auth.uid()
          AND awa.ward_id = target_ward_id
    );
$$ LANGUAGE sql SECURITY DEFINER STABLE;

-- Tighten profiles RLS: Authorities CANNOT view or edit other authorities' profiles!
DROP POLICY IF EXISTS "Users read own profile" ON profiles;
DROP POLICY IF EXISTS "Users update own profile" ON profiles;
CREATE POLICY "Strict read own or admin profile" ON profiles
    FOR SELECT USING (auth.uid() = id OR public.is_active_admin());
CREATE POLICY "Strict update own non-protected profile or admin" ON profiles
    FOR UPDATE USING (auth.uid() = id OR public.is_active_admin());

-- Authority ward assignments RLS
DROP POLICY IF EXISTS "Authority read own assignments" ON authority_ward_assignments;
DROP POLICY IF EXISTS "Admin manage assignments" ON authority_ward_assignments;
CREATE POLICY "Authority read own assignments" ON authority_ward_assignments
    FOR SELECT USING (authority_id = auth.uid() OR public.is_active_admin());
CREATE POLICY "Admin manage assignments" ON authority_ward_assignments
    FOR ALL USING (public.is_active_admin());

-- Tighten complaints UPDATE RLS to enforce ward jurisdiction at DB level
DROP POLICY IF EXISTS "Authorities and admins update complaints" ON complaints;
CREATE POLICY "Strict jurisdiction update complaints" ON complaints
    FOR UPDATE USING (
        public.is_active_admin()
        OR (public.is_verified_authority() AND public.authority_owns_ward(ward_id))
    );

-- Notifications RLS: users read/update only their own notifications
DROP POLICY IF EXISTS "Users manage own notifications" ON notifications;
CREATE POLICY "Users manage own notifications" ON notifications
    FOR ALL USING (user_id = auth.uid() OR public.is_active_admin());

-- OTP table: strictly deny client access (backend service-role only)
DROP POLICY IF EXISTS "No direct client access to OTP" ON otp_verifications;
CREATE POLICY "No direct client access to OTP" ON otp_verifications
    FOR ALL USING (FALSE);

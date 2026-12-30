-- CivicLens MySQL 8.0+ Schema
-- Compatible with SQLAlchemy ORM in backend/app/models.py
-- Run in MySQL Workbench / CLI:
--   mysql -u root -p < database/mysql_schema.sql

CREATE DATABASE IF NOT EXISTS civiclens
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE civiclens;

-- 1. Municipalities
CREATE TABLE IF NOT EXISTS municipalities (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(200) NOT NULL UNIQUE,
    district VARCHAR(120),
    state VARCHAR(120) NOT NULL,
    country VARCHAR(120) NOT NULL DEFAULT 'India',
    center_lat DOUBLE NOT NULL,
    center_lng DOUBLE NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Wards
CREATE TABLE IF NOT EXISTS wards (
    id VARCHAR(36) PRIMARY KEY,
    municipality_id VARCHAR(36) NOT NULL,
    ward_number VARCHAR(32) NOT NULL,
    name VARCHAR(160) NOT NULL,
    center_lat DOUBLE NOT NULL,
    center_lng DOUBLE NOT NULL,
    boundary_geojson JSON,
    population INT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_muni_ward_number (municipality_id, ward_number),
    CONSTRAINT fk_wards_muni FOREIGN KEY (municipality_id) REFERENCES municipalities(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. Departments
CREATE TABLE IF NOT EXISTS departments (
    id VARCHAR(36) PRIMARY KEY,
    municipality_id VARCHAR(36),
    name VARCHAR(180) NOT NULL UNIQUE,
    code VARCHAR(40) NOT NULL UNIQUE,
    description TEXT,
    contact_email VARCHAR(200),
    sla_hours INT NOT NULL DEFAULT 72,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_departments_muni FOREIGN KEY (municipality_id) REFERENCES municipalities(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- 4. Administration Periods
CREATE TABLE IF NOT EXISTS administration_periods (
    id VARCHAR(36) PRIMARY KEY,
    municipality_id VARCHAR(36) NOT NULL,
    label VARCHAR(120) NOT NULL,
    term_name VARCHAR(220) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE,
    is_current BOOLEAN NOT NULL DEFAULT FALSE,
    data_completeness_note TEXT,
    is_sample_data BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_periods_muni FOREIGN KEY (municipality_id) REFERENCES municipalities(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 5. Issue Categories
CREATE TABLE IF NOT EXISTS issue_categories (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE,
    slug VARCHAR(120) NOT NULL UNIQUE,
    default_department_code VARCHAR(40),
    base_severity_score INT NOT NULL DEFAULT 50,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 6. Profiles
CREATE TABLE IF NOT EXISTS profiles (
    id VARCHAR(36) PRIMARY KEY,
    email VARCHAR(255) UNIQUE,
    password_hash VARCHAR(255),
    full_name VARCHAR(180) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'citizen',
    phone VARCHAR(40) NOT NULL UNIQUE,
    address TEXT,
    municipality_id VARCHAR(36),
    ward_id VARCHAR(36),
    department_id VARCHAR(36),
    assigned_district VARCHAR(120),
    assigned_mandal VARCHAR(120),
    designation VARCHAR(120),
    employee_id VARCHAR(64) UNIQUE,
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    email_verified_at DATETIME,
    phone_verified BOOLEAN NOT NULL DEFAULT FALSE,
    phone_verified_at DATETIME,
    account_status VARCHAR(32) NOT NULL DEFAULT 'active',
    deactivation_reason TEXT,
    deactivated_at DATETIME,
    deactivated_by VARCHAR(36),
    last_login_at DATETIME,
    token_version INT NOT NULL DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_profiles_district (assigned_district),
    INDEX idx_profiles_mandal (assigned_mandal),
    CONSTRAINT fk_profiles_muni FOREIGN KEY (municipality_id) REFERENCES municipalities(id) ON DELETE SET NULL,
    CONSTRAINT fk_profiles_ward FOREIGN KEY (ward_id) REFERENCES wards(id) ON DELETE SET NULL,
    CONSTRAINT fk_profiles_dept FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- 7. Authority Ward Assignments
CREATE TABLE IF NOT EXISTS authority_ward_assignments (
    id VARCHAR(36) PRIMARY KEY,
    authority_id VARCHAR(36) NOT NULL,
    municipality_id VARCHAR(36) NOT NULL,
    ward_id VARCHAR(36) NOT NULL,
    is_shared BOOLEAN NOT NULL DEFAULT FALSE,
    assigned_by VARCHAR(36),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_authority_ward (authority_id, ward_id),
    CONSTRAINT fk_awa_auth FOREIGN KEY (authority_id) REFERENCES profiles(id) ON DELETE CASCADE,
    CONSTRAINT fk_awa_muni FOREIGN KEY (municipality_id) REFERENCES municipalities(id) ON DELETE CASCADE,
    CONSTRAINT fk_awa_ward FOREIGN KEY (ward_id) REFERENCES wards(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 8. Complaints
CREATE TABLE IF NOT EXISTS complaints (
    id VARCHAR(36) PRIMARY KEY,
    tracking_id VARCHAR(40) NOT NULL UNIQUE,
    citizen_id VARCHAR(36) NOT NULL,
    municipality_id VARCHAR(36) NOT NULL,
    ward_id VARCHAR(36),
    ward_name VARCHAR(160),
    district VARCHAR(120),
    mandal VARCHAR(120),
    category VARCHAR(80) NOT NULL,
    ai_predicted_category VARCHAR(80),
    ai_confidence DOUBLE,
    ai_model_mode VARCHAR(120),
    user_corrected_category BOOLEAN NOT NULL DEFAULT FALSE,
    description TEXT NOT NULL,
    before_image_url TEXT,
    after_image_url TEXT,
    image_embedding JSON,
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    address_label VARCHAR(255),
    priority VARCHAR(32) NOT NULL DEFAULT 'Medium',
    priority_score DOUBLE NOT NULL DEFAULT 50.0,
    priority_factors JSON,
    status VARCHAR(40) NOT NULL DEFAULT 'Submitted',
    assigned_department_id VARCHAR(36),
    assigned_officer_id VARCHAR(36),
    administration_period_id VARCHAR(36),
    resolved_in_period_id VARCHAR(36),
    potential_duplicate_of VARCHAR(36),
    confirmed_duplicate_of VARCHAR(36),
    duplicate_similarity_score DOUBLE,
    sla_deadline_at DATETIME,
    is_escalated BOOLEAN NOT NULL DEFAULT FALSE,
    escalated_at DATETIME,
    escalated_by VARCHAR(36),
    escalation_reason TEXT,
    escalation_count INT NOT NULL DEFAULT 0,
    is_sample_data BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    resolved_at DATETIME,
    INDEX idx_complaints_status (status),
    INDEX idx_complaints_district (district),
    INDEX idx_complaints_mandal (mandal),
    INDEX idx_complaints_ward (ward_id),
    CONSTRAINT fk_complaints_citizen FOREIGN KEY (citizen_id) REFERENCES profiles(id),
    CONSTRAINT fk_complaints_muni FOREIGN KEY (municipality_id) REFERENCES municipalities(id),
    CONSTRAINT fk_complaints_ward FOREIGN KEY (ward_id) REFERENCES wards(id) ON DELETE SET NULL,
    CONSTRAINT fk_complaints_dept FOREIGN KEY (assigned_department_id) REFERENCES departments(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- 9. Complaint Assignments
CREATE TABLE IF NOT EXISTS complaint_assignments (
    id VARCHAR(36) PRIMARY KEY,
    complaint_id VARCHAR(36) NOT NULL,
    department_id VARCHAR(36) NOT NULL,
    assigned_by VARCHAR(36) NOT NULL,
    assigned_to VARCHAR(36),
    notes TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ca_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
    CONSTRAINT fk_ca_dept FOREIGN KEY (department_id) REFERENCES departments(id)
) ENGINE=InnoDB;

-- 10. Complaint Status History
CREATE TABLE IF NOT EXISTS complaint_status_history (
    id VARCHAR(36) PRIMARY KEY,
    complaint_id VARCHAR(36) NOT NULL,
    previous_status VARCHAR(40),
    new_status VARCHAR(40) NOT NULL,
    changed_by VARCHAR(36) NOT NULL,
    changed_by_name VARCHAR(180),
    note TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_csh_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 11. Resolution Verifications
CREATE TABLE IF NOT EXISTS resolution_verifications (
    id VARCHAR(36) PRIMARY KEY,
    complaint_id VARCHAR(36) NOT NULL,
    before_image_url TEXT,
    after_image_url TEXT NOT NULL,
    ai_verdict VARCHAR(60) NOT NULL,
    ai_confidence DOUBLE,
    visual_change_score DOUBLE,
    ssim_score DOUBLE,
    ai_notes TEXT,
    human_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    confirmed_by VARCHAR(36),
    confirmed_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_rv_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 12. Complaint Feedback
CREATE TABLE IF NOT EXISTS complaint_feedback (
    id VARCHAR(36) PRIMARY KEY,
    complaint_id VARCHAR(36) NOT NULL UNIQUE,
    citizen_id VARCHAR(36) NOT NULL,
    rating INT NOT NULL,
    comment TEXT,
    issue_resolved_satisfactorily BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_cf_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 13. System Activity Logs
CREATE TABLE IF NOT EXISTS system_activity_logs (
    id VARCHAR(36) PRIMARY KEY,
    actor_id VARCHAR(36),
    actor_email VARCHAR(255),
    action VARCHAR(120) NOT NULL,
    entity_type VARCHAR(80) NOT NULL,
    entity_id VARCHAR(80),
    details JSON,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 14. Notifications
CREATE TABLE IF NOT EXISTS notifications (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    title VARCHAR(180) NOT NULL,
    message TEXT NOT NULL,
    type VARCHAR(48) NOT NULL DEFAULT 'info',
    entity_type VARCHAR(60),
    entity_id VARCHAR(80),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_notif_user (user_id, is_read),
    CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES profiles(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 15. OTP Verifications
CREATE TABLE IF NOT EXISTS otp_verifications (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL,
    phone VARCHAR(40) NOT NULL,
    otp_hash VARCHAR(128) NOT NULL,
    salt VARCHAR(64) NOT NULL,
    purpose VARCHAR(40) NOT NULL DEFAULT 'authority_verify',
    expires_at DATETIME NOT NULL,
    attempts INT NOT NULL DEFAULT 0,
    max_attempts INT NOT NULL DEFAULT 5,
    resend_count INT NOT NULL DEFAULT 0,
    verified_at DATETIME,
    consumed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_otp_user (user_id),
    CONSTRAINT fk_otp_user FOREIGN KEY (user_id) REFERENCES profiles(id) ON DELETE CASCADE
) ENGINE=InnoDB;

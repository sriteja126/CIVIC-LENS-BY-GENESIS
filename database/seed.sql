-- CivicLens Sample Seed Data for Supabase (PostgreSQL)
-- Clearly marked with is_sample_data = TRUE where applicable so governance analytics
-- transparently distinguishes sample demonstration records from live user submissions.

-- 1. Municipality
INSERT INTO municipalities (id, name, state, country, center_lat, center_lng)
VALUES (
    '11111111-1111-1111-1111-111111111101',
    'Metro Civic Corporation',
    'Karnataka',
    'India',
    12.9716,
    77.5946
) ON CONFLICT (name) DO NOTHING;

-- 2. Wards with GeoJSON Polygon Boundaries
INSERT INTO wards (id, municipality_id, ward_number, name, center_lat, center_lng, population, boundary_geojson)
VALUES
(
    '22222222-2222-2222-2222-222222222201',
    '11111111-1111-1111-1111-111111111101',
    'W-01',
    'Central Civic Core',
    12.9760,
    77.5930,
    48500,
    '{"type":"Polygon","coordinates":[[[77.584,12.982],[77.602,12.982],[77.602,12.970],[77.584,12.970],[77.584,12.982]]]}'::jsonb
),
(
    '22222222-2222-2222-2222-222222222202',
    '11111111-1111-1111-1111-111111111101',
    'W-02',
    'Indiranagar East',
    12.9784,
    77.6408,
    62300,
    '{"type":"Polygon","coordinates":[[[77.628,12.987],[77.652,12.987],[77.652,12.969],[77.628,12.969],[77.628,12.987]]]}'::jsonb
),
(
    '22222222-2222-2222-2222-222222222203',
    '11111111-1111-1111-1111-111111111101',
    'W-03',
    'Koramangala South',
    12.9352,
    77.6245,
    71200,
    '{"type":"Polygon","coordinates":[[[77.612,12.946],[77.638,12.946],[77.638,12.924],[77.612,12.924],[77.612,12.946]]]}'::jsonb
),
(
    '22222222-2222-2222-2222-222222222204',
    '11111111-1111-1111-1111-111111111101',
    'W-04',
    'Malleshwaram North',
    13.0031,
    77.5643,
    54800,
    '{"type":"Polygon","coordinates":[[[77.552,13.014],[77.576,13.014],[77.576,12.992],[77.552,12.992],[77.552,13.014]]]}'::jsonb
),
(
    '22222222-2222-2222-2222-222222222205',
    '11111111-1111-1111-1111-111111111101',
    'W-05',
    'Jayanagar West',
    12.9308,
    77.5838,
    58900,
    '{"type":"Polygon","coordinates":[[[77.572,12.942],[77.596,12.942],[77.596,12.920],[77.572,12.920],[77.572,12.942]]]}'::jsonb
)
ON CONFLICT (municipality_id, ward_number) DO NOTHING;

-- 3. Departments
INSERT INTO departments (id, municipality_id, name, code, description, contact_email, sla_hours)
VALUES
('33333333-3333-3333-3333-333333333301', '11111111-1111-1111-1111-111111111101', 'Roads & Surface Maintenance', 'ROADS', 'Pothole patching, resurfacing, and sidewalk repairs', 'roads@civiclens.gov.example', 72),
('33333333-3333-3333-3333-333333333302', '11111111-1111-1111-1111-111111111101', 'Solid Waste & Sanitation', 'SANITATION', 'Waste bin clearance, street sweeping, and collection logistics', 'sanitation@civiclens.gov.example', 24),
('33333333-3333-3333-3333-333333333303', '11111111-1111-1111-1111-111111111101', 'Electrical & Public Lighting', 'LIGHTING', 'Streetlight pole repair, wiring safety, and LED replacement', 'lighting@civiclens.gov.example', 48),
('33333333-3333-3333-3333-333333333304', '11111111-1111-1111-1111-111111111101', 'Stormwater & Drainage Engineering', 'DRAINAGE', 'Culvert clearing, stormwater drains, and flood mitigation', 'drainage@civiclens.gov.example', 36)
ON CONFLICT (code) DO NOTHING;

-- 4. Issue Categories
INSERT INTO issue_categories (name, slug, default_department_code, base_severity_score, description)
VALUES
('Pothole', 'pothole', 'ROADS', 65, 'Road surface cavities, broken asphalt, or sunken utility cuts'),
('Garbage Overflow', 'garbage-overflow', 'SANITATION', 55, 'Overflowing public bins, illegal dumping, or uncollected waste'),
('Damaged Streetlight', 'damaged-streetlight', 'LIGHTING', 60, 'Non-functioning, flickering, tilted, or exposed-wire streetlights'),
('Drainage Problem', 'drainage-problem', 'DRAINAGE', 75, 'Blocked stormwater drains, waterlogging, or broken drain covers')
ON CONFLICT (slug) DO NOTHING;

-- 5. Historical Administration Periods (Politically Neutral)
INSERT INTO administration_periods (id, municipality_id, label, term_name, start_date, end_date, is_current, data_completeness_note, is_sample_data)
VALUES
('44444444-4444-4444-4444-444444444401', '11111111-1111-1111-1111-111111111101', '2018–2022 Term', 'Municipal Administration Term A (2018–2022)', '2018-04-01', '2022-03-31', FALSE, 'Sample demonstration archive (verified format)', TRUE),
('44444444-4444-4444-4444-444444444402', '11111111-1111-1111-1111-111111111101', '2022–2026 Term', 'Municipal Administration Term B (2022–Present)', '2022-04-01', NULL, TRUE, 'Active reporting term (includes sample baseline + live records)', TRUE)
ON CONFLICT DO NOTHING;

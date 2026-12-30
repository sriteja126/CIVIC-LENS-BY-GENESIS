import random
from datetime import date, datetime, timedelta, timezone
import bcrypt
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import settings
from .models import (
    AdministrationPeriod,
    AuthorityWardAssignment,
    Base,
    Complaint,
    ComplaintFeedback,
    ComplaintStatusHistory,
    Department,
    IssueCategory,
    Municipality,
    Notification,
    OTPVerification,
    Profile,
    SystemActivityLog,
    Ward,
)

connect_args = {"check_same_thread": False} if settings.effective_database_url.startswith("sqlite") else {}
engine = create_engine(settings.effective_database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def _migrate_sqlite_profiles_if_needed():
    """Ensures existing local SQLite profiles table allows nullable email and unique non-null phone."""
    if not settings.effective_database_url.startswith("sqlite"):
        return
    with engine.begin() as conn:
        cols = conn.execute(text("PRAGMA table_info(profiles)")).fetchall()
        if not cols:
            return
        email_col = next((c for c in cols if c[1] == "email"), None)
        phone_col = next((c for c in cols if c[1] == "phone"), None)
        # c[3] is 'notnull' flag in SQLite PRAGMA table_info
        if email_col and email_col[3] == 1 or (phone_col and phone_col[3] == 0):
            conn.execute(text("PRAGMA foreign_keys=OFF"))
            conn.execute(
                text(
                    """
                    CREATE TABLE profiles_migrated (
                        id VARCHAR(36) NOT NULL PRIMARY KEY,
                        email VARCHAR(255) UNIQUE,
                        password_hash VARCHAR(255),
                        full_name VARCHAR(180) NOT NULL,
                        role VARCHAR(32) NOT NULL DEFAULT 'citizen',
                        phone VARCHAR(40) NOT NULL UNIQUE,
                        municipality_id VARCHAR(36) REFERENCES municipalities(id) ON DELETE SET NULL,
                        ward_id VARCHAR(36) REFERENCES wards(id) ON DELETE SET NULL,
                        department_id VARCHAR(36) REFERENCES departments(id) ON DELETE SET NULL,
                        is_active BOOLEAN NOT NULL DEFAULT 1,
                        created_at DATETIME,
                        updated_at DATETIME
                    )
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT INTO profiles_migrated
                    SELECT id, email, password_hash, full_name, role,
                           COALESCE(NULLIF(TRIM(phone), ''), '+00-' || substr(id, 1, 8)),
                           municipality_id, ward_id, department_id, is_active, created_at, updated_at
                    FROM profiles
                    """
                )
            )
            conn.execute(text("DROP TABLE profiles"))
            conn.execute(text("ALTER TABLE profiles_migrated RENAME TO profiles"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_profiles_email ON profiles (email)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_profiles_phone ON profiles (phone)"))
            conn.execute(text("PRAGMA foreign_keys=ON"))
            cols = conn.execute(text("PRAGMA table_info(profiles)")).fetchall()

        col_names = {c[1] for c in cols}
        if "address" not in col_names:
            conn.execute(text("ALTER TABLE profiles ADD COLUMN address TEXT"))

        profile_new_cols = {
            "designation": "TEXT",
            "employee_id": "VARCHAR(64)",
            "assigned_district": "VARCHAR(120)",
            "assigned_mandal": "VARCHAR(120)",
            "email_verified": "BOOLEAN NOT NULL DEFAULT 0",
            "email_verified_at": "DATETIME",
            "phone_verified": "BOOLEAN NOT NULL DEFAULT 0",
            "phone_verified_at": "DATETIME",
            "account_status": "VARCHAR(32) NOT NULL DEFAULT 'active'",
            "deactivation_reason": "TEXT",
            "deactivated_at": "DATETIME",
            "deactivated_by": "VARCHAR(36)",
            "last_login_at": "DATETIME",
            "token_version": "INTEGER NOT NULL DEFAULT 1",
        }
        for col_name, col_type in profile_new_cols.items():
            if col_name not in col_names:
                conn.execute(text(f"ALTER TABLE profiles ADD COLUMN {col_name} {col_type}"))

        # Ensure existing municipalities have district column
        muni_cols = {c[1] for c in conn.execute(text("PRAGMA table_info(municipalities)")).fetchall()}
        if muni_cols and "district" not in muni_cols:
            conn.execute(text("ALTER TABLE municipalities ADD COLUMN district VARCHAR(120)"))

        # Ensure existing complaints have SLA & escalation columns
        comp_cols = {c[1] for c in conn.execute(text("PRAGMA table_info(complaints)")).fetchall()}
        if comp_cols:
            comp_new_cols = {
                "district": "VARCHAR(120)",
                "mandal": "VARCHAR(120)",
                "sla_deadline_at": "DATETIME",
                "is_escalated": "BOOLEAN NOT NULL DEFAULT 0",
                "escalated_at": "DATETIME",
                "escalated_by": "VARCHAR(36)",
                "escalation_reason": "TEXT",
                "escalation_count": "INTEGER NOT NULL DEFAULT 0",
            }
            for col_name, col_type in comp_new_cols.items():
                if col_name not in comp_cols:
                    conn.execute(text(f"ALTER TABLE complaints ADD COLUMN {col_name} {col_type}"))


def _backfill_demo_rbac_fields(db: Session):
    """Safely marks pre-existing demo accounts as verified & active and ensures authority ward assignments."""
    now = datetime.now(timezone.utc)
    demo_emails = {"citizen@civiclens.org", "authority@civiclens.org", "admin@civiclens.org"}
    users = db.query(Profile).all()
    changed = False
    for u in users:
        if u.email in demo_emails and not u.phone_verified:
            u.phone_verified = True
            u.phone_verified_at = u.phone_verified_at or now
            u.account_status = "active" if u.is_active else "deactivated"
            changed = True
        if u.email in demo_emails and not u.email_verified:
            u.email_verified = True
            u.email_verified_at = u.email_verified_at or now
            changed = True
        if u.role == "authority" and u.email == "authority@civiclens.org":
            if not u.designation:
                u.designation = "Assistant Executive Engineer"
                changed = True
            if not u.employee_id:
                u.employee_id = "MUN-ENG-1042"
                changed = True
        if u.role == "admin" and u.email == "admin@civiclens.org" and not u.employee_id:
            u.employee_id = "ADM-COM-0001"
            changed = True
        if u.role == "authority" and u.is_active:
            existing_awa = db.query(AuthorityWardAssignment).filter(AuthorityWardAssignment.authority_id == u.id).count()
            if existing_awa == 0:
                if u.ward_id:
                    w = db.query(Ward).filter(Ward.id == u.ward_id).first()
                    if w:
                        db.add(
                            AuthorityWardAssignment(
                                authority_id=u.id,
                                municipality_id=w.municipality_id,
                                ward_id=w.id,
                                is_shared=False,
                            )
                        )
                        changed = True
                elif u.municipality_id:
                    # Assign initial wards of their municipality for demo authority
                    wards = db.query(Ward).filter(Ward.municipality_id == u.municipality_id).all()
                    for w in wards:
                        db.add(
                            AuthorityWardAssignment(
                                authority_id=u.id,
                                municipality_id=w.municipality_id,
                                ward_id=w.id,
                                is_shared=False,
                            )
                        )
                    if wards:
                        changed = True

    # Ensure existing open sample complaints have sla_deadline_at populated
    open_without_sla = (
        db.query(Complaint)
        .filter(Complaint.sla_deadline_at.is_(None), Complaint.status.notin_(["Resolved", "Rejected"]))
        .all()
    )
    for c in open_without_sla:
        base_dt = c.created_at or now
        if base_dt.tzinfo is None:
            base_dt = base_dt.replace(tzinfo=timezone.utc)
        c.sla_deadline_at = base_dt + timedelta(hours=settings.DEFAULT_SLA_HOURS)
        changed = True

    # Backfill district & mandal on existing complaints from real address_label/ward_name if empty
    from .data.telangana_mandals import find_district_mandal_from_text
    no_mandal = db.query(Complaint).filter(Complaint.mandal.is_(None)).all()
    for c in no_mandal:
        d, m = find_district_mandal_from_text(c.address_label or "")
        if not m and c.ward_name:
            d, m = find_district_mandal_from_text(c.ward_name)
        if d and m:
            c.district = d
            c.mandal = m
            changed = True

    if changed:
        db.commit()


def init_db():
    Base.metadata.create_all(bind=engine)
    _migrate_sqlite_profiles_if_needed()
    with SessionLocal() as db:
        seed_reference_and_demo_data(db)
        _backfill_demo_rbac_fields(db)


def seed_reference_and_demo_data(db: Session):
    # Skip if already seeded
    if db.query(Municipality).count() > 0:
        return

    muni_id = "11111111-1111-1111-1111-111111111101"
    muni = Municipality(
        id=muni_id,
        name="Metro Civic Corporation",
        state="Karnataka",
        country="India",
        center_lat=12.9716,
        center_lng=77.5946,
    )
    db.add(muni)

    wards_data = [
        ("22222222-2222-2222-2222-222222222201", "W-01", "Central Civic Core", 12.9760, 77.5930, 48500, [[[77.584, 12.982], [77.602, 12.982], [77.602, 12.970], [77.584, 12.970], [77.584, 12.982]]]),
        ("22222222-2222-2222-2222-222222222202", "W-02", "Indiranagar East", 12.9784, 77.6408, 62300, [[[77.628, 12.987], [77.652, 12.987], [77.652, 12.969], [77.628, 12.969], [77.628, 12.987]]]),
        ("22222222-2222-2222-2222-222222222203", "W-03", "Koramangala South", 12.9352, 77.6245, 71200, [[[77.612, 12.946], [77.638, 12.946], [77.638, 12.924], [77.612, 12.924], [77.612, 12.946]]]),
        ("22222222-2222-2222-2222-222222222204", "W-04", "Malleshwaram North", 13.0031, 77.5643, 54800, [[[77.552, 13.014], [77.576, 13.014], [77.576, 12.992], [77.552, 12.992], [77.552, 13.014]]]),
        ("22222222-2222-2222-2222-222222222205", "W-05", "Jayanagar West", 12.9308, 77.5838, 58900, [[[77.572, 12.942], [77.596, 12.942], [77.596, 12.920], [77.572, 12.920], [77.572, 12.942]]]),
    ]
    wards = []
    for wid, wnum, wname, lat, lng, pop, coords in wards_data:
        w = Ward(
            id=wid,
            municipality_id=muni_id,
            ward_number=wnum,
            name=wname,
            center_lat=lat,
            center_lng=lng,
            population=pop,
            boundary_geojson={"type": "Polygon", "coordinates": coords},
        )
        wards.append(w)
        db.add(w)

    depts_data = [
        ("33333333-3333-3333-3333-333333333301", "Roads & Surface Maintenance", "ROADS", "Pothole patching, resurfacing, and sidewalk repairs", "roads@civiclens.gov.example", 72),
        ("33333333-3333-3333-3333-333333333302", "Solid Waste & Sanitation", "SANITATION", "Waste bin clearance, street sweeping, and collection logistics", "sanitation@civiclens.gov.example", 24),
        ("33333333-3333-3333-3333-333333333303", "Electrical & Public Lighting", "LIGHTING", "Streetlight pole repair, wiring safety, and LED replacement", "lighting@civiclens.gov.example", 48),
        ("33333333-3333-3333-3333-333333333304", "Stormwater & Drainage Engineering", "DRAINAGE", "Culvert clearing, stormwater drains, and flood mitigation", "drainage@civiclens.gov.example", 36),
    ]
    dept_by_code = {}
    for did, name, code, desc, email, sla in depts_data:
        d = Department(id=did, municipality_id=muni_id, name=name, code=code, description=desc, contact_email=email, sla_hours=sla)
        dept_by_code[code] = d
        db.add(d)

    categories_data = [
        ("Pothole", "pothole", "ROADS", 65, "Road surface cavities, broken asphalt, or sunken utility cuts"),
        ("Garbage Overflow", "garbage-overflow", "SANITATION", 55, "Overflowing public bins, illegal dumping, or uncollected waste"),
        ("Damaged Streetlight", "damaged-streetlight", "LIGHTING", 60, "Non-functioning, flickering, tilted, or exposed-wire streetlights"),
        ("Drainage Problem", "drainage-problem", "DRAINAGE", 75, "Blocked stormwater drains, waterlogging, or broken drain covers"),
    ]
    for name, slug, dcode, sev, desc in categories_data:
        db.add(IssueCategory(name=name, slug=slug, default_department_code=dcode, base_severity_score=sev, description=desc))

    period_a = AdministrationPeriod(
        id="44444444-4444-4444-4444-444444444401",
        municipality_id=muni_id,
        label="2018–2022 Term",
        term_name="Municipal Administration Term A (2018–2022)",
        start_date=date(2018, 4, 1),
        end_date=date(2022, 3, 31),
        is_current=False,
        data_completeness_note="Sample historical dataset for transparent period comparison",
        is_sample_data=True,
    )
    period_b = AdministrationPeriod(
        id="44444444-4444-4444-4444-444444444402",
        municipality_id=muni_id,
        label="2022–2026 Term",
        term_name="Municipal Administration Term B (2022–Present)",
        start_date=date(2022, 4, 1),
        end_date=None,
        is_current=True,
        data_completeness_note="Active term combining sample baseline and live citizen submissions",
        is_sample_data=True,
    )
    db.add_all([period_a, period_b])

    # Demo Users across all 3 roles
    citizen_user = Profile(
        id="55555555-5555-5555-5555-555555555501",
        email="citizen@civiclens.org",
        password_hash=hash_password("Citizen@123"),
        full_name="Aarav Nair",
        role="citizen",
        phone="+91-98450-11223",
        phone_verified=True,
        phone_verified_at=datetime.now(timezone.utc),
        account_status="active",
        municipality_id=muni_id,
        ward_id=wards[1].id,
    )
    authority_user = Profile(
        id="55555555-5555-5555-5555-555555555502",
        email="authority@civiclens.org",
        password_hash=hash_password("Authority@123"),
        full_name="Meera Deshmukh (Municipal Engineer)",
        role="authority",
        designation="Assistant Executive Engineer",
        phone="+91-98450-44556",
        phone_verified=True,
        phone_verified_at=datetime.now(timezone.utc),
        account_status="active",
        municipality_id=muni_id,
        department_id=dept_by_code["ROADS"].id,
    )
    admin_user = Profile(
        id="55555555-5555-5555-5555-555555555503",
        email="admin@civiclens.org",
        password_hash=hash_password("Admin@123"),
        full_name="Dr. Vikram Rao (Civic Commissioner)",
        role="admin",
        designation="Civic Commissioner",
        phone="+91-98450-77889",
        phone_verified=True,
        phone_verified_at=datetime.now(timezone.utc),
        account_status="active",
        municipality_id=muni_id,
    )
    db.add_all([citizen_user, authority_user, admin_user])
    db.flush()

    # Deterministic sample historical & current complaints (clearly flagged is_sample_data=True)
    rng = random.Random(2026)
    sample_descriptions = {
        "Pothole": (
            "ROADS",
            [
                "Deep asphalt pothole near main junction causing two-wheeler skids during peak traffic.",
                "Broken road edge and sunken utility trench outside government primary school gate.",
                "Multiple potholes along bus bay lane creating heavy congestion and vehicle damage.",
            ],
        ),
        "Garbage Overflow": (
            "SANITATION",
            [
                "Community waste bin overflowing onto pedestrian footpath for three consecutive days.",
                "Uncollected mixed garbage pile near market entrance attracting stray animals.",
                "Commercial street waste container damaged and spilling debris into roadside gutter.",
            ],
        ),
        "Damaged Streetlight": (
            "LIGHTING",
            [
                "Three consecutive LED streetlight poles non-functional along residential crossroad.",
                "Tilted streetlight pole with exposed junction box near park walkway.",
                "Flickering high-mast street lamp leaving busy pedestrian crossing dark after 7 PM.",
            ],
        ),
        "Drainage Problem": (
            "DRAINAGE",
            [
                "Blocked stormwater drain grate causing ankle-deep waterlogging near hospital road.",
                "Broken concrete drain slab and clogged silt chamber emitting foul odor.",
                "Overflowing roadside culvert submerging low-lying residential lane after rain.",
            ],
        ),
    }

    categories_list = list(sample_descriptions.keys())
    priorities_by_cat = {
        "Pothole": ("High", 72.0),
        "Garbage Overflow": ("Medium", 56.0),
        "Damaged Streetlight": ("High", 68.0),
        "Drainage Problem": ("Critical", 84.0),
    }

    counter = 1001
    # Period A: 2019–2022 sample records (32 complaints; 25 resolved in Period A, 4 carried over & resolved in Period B, 3 still pending/rejected)
    base_a_start = datetime(2019, 1, 15, 9, 0, tzinfo=timezone.utc)
    for idx in range(32):
        cat = categories_list[idx % 4]
        dcode, descs = sample_descriptions[cat]
        ward = wards[idx % len(wards)]
        created = base_a_start + timedelta(days=idx * 34 + rng.randint(0, 12), hours=rng.randint(1, 10))
        prio, pscore = priorities_by_cat[cat]
        if idx < 25:
            status = "Resolved"
            res_hours = rng.randint(28, 168)
            resolved_at = created + timedelta(hours=res_hours)
            res_period_id = period_a.id
        elif idx < 29:
            # Carried over from Term A and resolved during Term B!
            status = "Resolved"
            resolved_at = datetime(2022, 5, 10, 14, 0, tzinfo=timezone.utc) + timedelta(days=(idx - 25) * 18)
            res_period_id = period_b.id
        elif idx == 29:
            status = "Rejected"
            resolved_at = None
            res_period_id = None
        else:
            status = "In Progress"
            resolved_at = None
            res_period_id = None

        cid = f"66666666-6666-6666-6666-{counter:012d}"
        c = Complaint(
            id=cid,
            tracking_id=f"CL-2019-{counter}",
            citizen_id=citizen_user.id,
            municipality_id=muni_id,
            ward_id=ward.id,
            ward_name=ward.name,
            category=cat,
            ai_predicted_category=cat,
            ai_confidence=round(rng.uniform(0.76, 0.94), 2),
            ai_model_mode="sample_historical_record",
            description=descs[idx % len(descs)],
            latitude=round(ward.center_lat + rng.uniform(-0.005, 0.005), 6),
            longitude=round(ward.center_lng + rng.uniform(-0.005, 0.005), 6),
            address_label=f"Near {ward.name} Sector {(idx % 5) + 1}",
            priority=prio,
            priority_score=pscore,
            priority_factors={"note": "Sample historical priority record"},
            status=status,
            assigned_department_id=dept_by_code[dcode].id,
            assigned_officer_id=authority_user.id,
            administration_period_id=period_a.id,
            resolved_in_period_id=res_period_id,
            is_sample_data=True,
            created_at=created,
            updated_at=resolved_at or created,
            resolved_at=resolved_at,
        )
        db.add(c)
        db.add(
            ComplaintStatusHistory(
                complaint_id=cid,
                previous_status=None,
                new_status="Submitted",
                changed_by=citizen_user.id,
                changed_by_name=citizen_user.full_name,
                note="Sample historical submission record",
                created_at=created,
            )
        )
        if status == "Resolved" and resolved_at:
            db.add(
                ComplaintStatusHistory(
                    complaint_id=cid,
                    previous_status="In Progress",
                    new_status="Resolved",
                    changed_by=authority_user.id,
                    changed_by_name=authority_user.full_name,
                    note="Sample historical resolution record",
                    created_at=resolved_at,
                )
            )
        counter += 1

    # Period B: 2023–2026 sample records (38 complaints across recent months so trends look realistic)
    now = datetime.now(timezone.utc)
    for idx in range(38):
        cat = categories_list[(idx + 1) % 4]
        dcode, descs = sample_descriptions[cat]
        # Bias slightly more Drainage in Ward 3 and Pothole in Ward 2 for realistic recurring hotspots
        if idx % 7 == 0:
            ward = wards[2]
            cat = "Drainage Problem"
            dcode, descs = sample_descriptions[cat]
        elif idx % 6 == 0:
            ward = wards[1]
            cat = "Pothole"
            dcode, descs = sample_descriptions[cat]
        else:
            ward = wards[idx % len(wards)]

        months_ago = (37 - idx) // 3
        created = now - timedelta(days=months_ago * 28 + rng.randint(1, 20), hours=rng.randint(1, 12))
        prio, pscore = priorities_by_cat[cat]

        if idx < 28:
            status = "Resolved"
            res_hours = rng.randint(16, 96)
            resolved_at = min(now - timedelta(hours=2), created + timedelta(hours=res_hours))
            res_period_id = period_b.id
        elif idx < 32:
            status = "In Progress"
            resolved_at = None
            res_period_id = None
        elif idx < 35:
            status = "Assigned"
            resolved_at = None
            res_period_id = None
        elif idx < 37:
            status = "Under Verification"
            resolved_at = None
            res_period_id = None
        else:
            status = "Submitted"
            resolved_at = None
            res_period_id = None

        cid = f"66666666-6666-6666-6666-{counter:012d}"
        c = Complaint(
            id=cid,
            tracking_id=f"CL-2026-{counter}",
            citizen_id=citizen_user.id,
            municipality_id=muni_id,
            ward_id=ward.id,
            ward_name=ward.name,
            category=cat,
            ai_predicted_category=cat,
            ai_confidence=round(rng.uniform(0.79, 0.96), 2),
            ai_model_mode="sample_historical_record",
            description=descs[idx % len(descs)],
            latitude=round(ward.center_lat + rng.uniform(-0.0045, 0.0045), 6),
            longitude=round(ward.center_lng + rng.uniform(-0.0045, 0.0045), 6),
            address_label=f"{ward.name} Main Avenue #{10 + idx}",
            priority=prio,
            priority_score=pscore,
            priority_factors={"note": "Sample baseline priority record"},
            status=status,
            assigned_department_id=dept_by_code[dcode].id if status != "Submitted" else None,
            assigned_officer_id=authority_user.id if status in ("Assigned", "In Progress", "Resolved") else None,
            administration_period_id=period_b.id,
            resolved_in_period_id=res_period_id,
            is_sample_data=True,
            created_at=created,
            updated_at=resolved_at or created,
            resolved_at=resolved_at,
        )
        db.add(c)
        db.add(
            ComplaintStatusHistory(
                complaint_id=cid,
                previous_status=None,
                new_status="Submitted",
                changed_by=citizen_user.id,
                changed_by_name=citizen_user.full_name,
                note="Sample civic complaint record",
                created_at=created,
            )
        )
        if status in ("Assigned", "In Progress", "Resolved"):
            db.add(
                ComplaintStatusHistory(
                    complaint_id=cid,
                    previous_status="Submitted",
                    new_status="Assigned",
                    changed_by=authority_user.id,
                    changed_by_name=authority_user.full_name,
                    note=f"Assigned to {dept_by_code[dcode].name}",
                    created_at=created + timedelta(hours=4),
                )
            )
        if status == "Resolved" and resolved_at:
            db.add(
                ComplaintStatusHistory(
                    complaint_id=cid,
                    previous_status="In Progress",
                    new_status="Resolved",
                    changed_by=authority_user.id,
                    changed_by_name=authority_user.full_name,
                    note="Issue inspected and resolved by municipal crew",
                    created_at=resolved_at,
                )
            )
            if idx % 3 == 0:
                db.add(
                    ComplaintFeedback(
                        complaint_id=cid,
                        citizen_id=citizen_user.id,
                        rating=rng.choice([4, 5]),
                        comment="Issue addressed within expected timeline.",
                        issue_resolved_satisfactorily=True,
                        created_at=resolved_at + timedelta(hours=6),
                    )
                )
        counter += 1

    db.add(
        SystemActivityLog(
            actor_id=admin_user.id,
            actor_email=admin_user.email,
            action="SYSTEM_SEED_INITIALIZED",
            entity_type="system",
            entity_id=muni_id,
            details={"message": "Initialized sample municipal dataset (clearly marked is_sample_data=True)."},
        )
    )
    db.commit()

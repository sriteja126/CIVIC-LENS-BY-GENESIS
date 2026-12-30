import asyncio
import os
import sys
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DB = BACKEND_DIR / "data" / "test_enhancements.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["ENVIRONMENT"] = "development"
os.environ["DEV_EXPOSE_OTP"] = "true"
sys.path.insert(0, str(BACKEND_DIR))

from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


async def run_tests():
    init_db()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as c:
        ref = (await c.get("/api/analytics/reference-data")).json()
        ward1 = ref["wards"][0]
        ward2 = ref["wards"][1]
        muni_id = ref["municipalities"][0]["id"]

        admin_tok = (
            await c.post(
                "/api/auth/login",
                json={"identifier": "admin@civiclens.org", "password": "Admin@123"},
            )
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        cit1_tok = (
            await c.post(
                "/api/auth/register",
                json={
                    "full_name": "Citizen One",
                    "phone": "+919111100001",
                    "password": "Password1!",
                    "ward_id": ward1["id"],
                },
            )
        ).json()["access_token"]
        cit1_hdr = {"Authorization": f"Bearer {cit1_tok}"}

        cit2_tok = (
            await c.post(
                "/api/auth/register",
                json={
                    "full_name": "Citizen Two",
                    "phone": "+919111100002",
                    "password": "Password1!",
                    "ward_id": ward1["id"],
                },
            )
        ).json()["access_token"]
        cit2_hdr = {"Authorization": f"Bearer {cit2_tok}"}

        # 1. 'Other' custom category
        other_res = await c.post(
            "/api/complaints",
            headers=cit1_hdr,
            json={
                "category": "Other: Fallen Tree Blocking Footpath",
                "description": "Large fallen tree blocking the pedestrian walkway near the metro station entrance.",
                "latitude": ward1["center_lat"],
                "longitude": ward1["center_lng"],
                "ward_id": ward1["id"],
            },
        )
        assert other_res.status_code == 201, other_res.text
        primary_data = other_res.json()
        primary_id = primary_data["id"]
        initial_score = primary_data["priority_score"]
        print(f"1. Other category OK: {primary_data['category']} (initial score={initial_score})")

        # 2. Duplicate grouping, supporter count, priority weightage & consolidated view
        dup_res = await c.post(
            "/api/complaints",
            headers=cit2_hdr,
            json={
                "category": "Other: Fallen Tree Blocking Footpath",
                "description": "Large fallen tree blocking the pedestrian walkway near the metro station entrance.",
                "latitude": ward1["center_lat"] + 0.0002,
                "longitude": ward1["center_lng"] + 0.0002,
                "ward_id": ward1["id"],
            },
        )
        assert dup_res.status_code == 201, dup_res.text
        assert dup_res.json()["confirmed_duplicate_of"] == primary_id

        primary_after = (await c.get(f"/api/complaints/{primary_id}")).json()
        assert primary_after["report_count"] == 2, primary_after
        assert primary_after["priority_score"] > initial_score, primary_after
        print(
            f"2. Duplicate weightage OK: report_count={primary_after['report_count']}, "
            f"score {initial_score} -> {primary_after['priority_score']} ({primary_after['priority']})"
        )

        admin_list = (await c.get("/api/complaints?category=Other", headers=admin_hdr)).json()["complaints"]
        assert len(admin_list) == 1, f"Expected 1 consolidated entry, got {len(admin_list)}"
        # Citizen 2 still sees their own individual report in mine=true
        cit2_mine = (await c.get("/api/complaints?mine=true", headers=cit2_hdr)).json()["complaints"]
        assert len(cit2_mine) == 1 and cit2_mine[0]["is_grouped_duplicate"] is True
        print("   Consolidated view OK: 1 entry on admin/municipality dashboard, individual report preserved for citizen.")

        # 3. Region-based authority mapping enforced even WITHOUT my_location query param
        auth_create = await c.post(
            "/api/admin/authorities",
            headers=admin_hdr,
            json={
                "full_name": "Ward 1 Officer",
                "phone": "+919111100099",
                "password": "Password1!",
                "municipality_id": muni_id,
                "ward_ids": [ward1["id"]],
                "allow_shared_wards": True,
                "approve_immediately": True,
            },
        )
        assert auth_create.status_code == 201, auth_create.text
        a1_tok = (
            await c.post(
                "/api/auth/login",
                json={"identifier": "+919111100099", "password": "Password1!"},
            )
        ).json()["access_token"]
        a1_hdr = {"Authorization": f"Bearer {a1_tok}"}
        otp_code = (
            await c.post("/api/auth/otp/send", headers=a1_hdr, json={"purpose": "authority_verify"})
        ).json()["dev_otp_preview"]
        assert (
            await c.post(
                "/api/auth/otp/verify",
                headers=a1_hdr,
                json={"otp_code": otp_code, "purpose": "authority_verify"},
            )
        ).status_code == 200

        a1_list = (await c.get("/api/complaints", headers=a1_hdr)).json()["complaints"]
        assert len(a1_list) >= 1 and all(x["ward_id"] == ward1["id"] for x in a1_list)
        assert (await c.get(f"/api/complaints?ward_id={ward2['id']}", headers=a1_hdr)).status_code == 403
        print("3. Strict region-based admin mapping OK (even without my_location param).")


if __name__ == "__main__":
    asyncio.run(run_tests())
    print("\nALL 3 ENHANCEMENT TESTS PASSED!")

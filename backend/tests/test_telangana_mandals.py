import asyncio
import os
import sys
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DB = BACKEND_DIR / "data" / "test_mandal_system.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
sys.path.insert(0, str(BACKEND_DIR))

from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


async def run_tests():
    init_db()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as c:
        tg = (await c.get("/api/location/telangana-districts")).json()
        assert len(tg["districts"]) == 33, len(tg["districts"])
        assert "Ghatkesar" in tg["mandals_by_district"]["Medchal-Malkajgiri"]
        print("1. All 33 Telangana districts loaded cleanly.")

        admin_tok = (
            await c.post(
                "/api/auth/login",
                json={"identifier": "admin@civiclens.org", "password": "Admin@123"},
            )
        ).json()["access_token"]
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}

        # Reject mismatched district/mandal
        bad = await c.post(
            "/api/admin/authorities",
            headers=admin_hdr,
            json={
                "full_name": "Bad",
                "phone": "+919222200001",
                "password": "Password1!",
                "assigned_district": "Hyderabad",
                "assigned_mandal": "Ghatkesar",
                "approve_immediately": True,
            },
        )
        assert bad.status_code == 400

        # Register Ghatkesar Officer
        good = await c.post(
            "/api/admin/authorities",
            headers=admin_hdr,
            json={
                "full_name": "Ghatkesar Officer",
                "phone": "+919222200002",
                "email": "ghatkesar@tg.gov",
                "password": "Password1!",
                "assigned_district": "Medchal-Malkajgiri",
                "assigned_mandal": "Ghatkesar",
                "approve_immediately": True,
            },
        )
        assert good.status_code == 201, good.text

        # Duplicate mandal assignment rejected (409)
        dup = await c.post(
            "/api/admin/authorities",
            headers=admin_hdr,
            json={
                "full_name": "Dup Officer",
                "phone": "+919222200003",
                "password": "Password1!",
                "assigned_district": "Medchal-Malkajgiri",
                "assigned_mandal": "Ghatkesar",
                "approve_immediately": True,
            },
        )
        assert dup.status_code == 409
        print("2. District-Mandal validation & duplicate officer prevention OK.")

        # Citizen posts complaint in Ghatkesar and another in Uppal
        cit_tok = (
            await c.post(
                "/api/auth/register",
                json={"full_name": "TG Citizen", "phone": "+919222200010", "password": "Password1!"},
            )
        ).json()["access_token"]
        cit_hdr = {"Authorization": f"Bearer {cit_tok}"}

        c_gh = await c.post(
            "/api/complaints",
            headers=cit_hdr,
            json={
                "category": "Pothole",
                "description": "Deep pothole near Ghatkesar bus stand main road.",
                "latitude": 17.45,
                "longitude": 78.68,
                "address_label": "Ghatkesar mandal, Medchal-Malkajgiri, Telangana",
            },
        )
        c_up = await c.post(
            "/api/complaints",
            headers=cit_hdr,
            json={
                "category": "Garbage Overflow",
                "description": "Garbage pile near Uppal ring road junction.",
                "latitude": 17.40,
                "longitude": 78.56,
                "address_label": "Uppal mandal, Medchal-Malkajgiri, Telangana",
            },
        )
        assert c_gh.status_code == 201 and c_up.status_code == 201
        assert c_gh.json()["mandal"] == "Ghatkesar" and c_up.json()["mandal"] == "Uppal"
        assert c_gh.json()["assigned_officer_id"] == good.json()["id"]

        up_id = c_up.json()["id"]
        gh_id = c_gh.json()["id"]

        # Ghatkesar officer logs in -> sees ONLY Ghatkesar complaint, blocked (403) from Uppal complaint
        off_tok = (
            await c.post(
                "/api/auth/login",
                json={"identifier": "ghatkesar@tg.gov", "password": "Password1!"},
            )
        ).json()["access_token"]
        off_hdr = {"Authorization": f"Bearer {off_tok}"}

        dash = (await c.get("/api/complaints/authority/dashboard", headers=off_hdr)).json()
        assert dash["summary"]["total"] == 1
        lst = (await c.get("/api/complaints", headers=off_hdr)).json()["complaints"]
        assert len(lst) == 1 and lst[0]["id"] == gh_id
        assert (await c.get(f"/api/complaints/{up_id}", headers=off_hdr)).status_code == 403
        assert (
            await c.patch(
                f"/api/complaints/{up_id}/status", headers=off_hdr, json={"status": "In Progress"}
            )
        ).status_code == 403
        print("3. Mandal officer login, auto-routing & strict cross-mandal blocking (403) OK.")


if __name__ == "__main__":
    asyncio.run(run_tests())
    print("\nALL MANDAL SYSTEM TESTS PASSED!")

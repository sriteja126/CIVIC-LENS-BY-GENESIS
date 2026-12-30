import asyncio
import os
import sys
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parent.parent
SEC_DB = BACKEND_DIR / "data" / "test_rbac_security.db"
if SEC_DB.exists():
    SEC_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{SEC_DB.as_posix()}"
os.environ["ENVIRONMENT"] = "development"
os.environ["DEV_EXPOSE_OTP"] = "true"
sys.path.insert(0, str(BACKEND_DIR))

from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


async def run_security_suite():
    init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        ref = (await client.get("/api/analytics/reference-data")).json()
        muni_id = ref["municipalities"][0]["id"]
        ward_a = ref["wards"][0]
        ward_b = ref["wards"][1]
        dept_id = ref["departments"][0]["id"]

        # Admin login
        admin_login = await client.post(
            "/api/auth/login",
            json={"identifier": "admin@civiclens.org", "password": "Admin@123"},
        )
        assert admin_login.status_code == 200, admin_login.text
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

        # Register Citizen
        cit_reg = await client.post(
            "/api/auth/register",
            json={
                "full_name": "Security Test Citizen",
                "phone": "+919000011111",
                "password": "CitizenPass1!",
                "ward_id": ward_a["id"],
            },
        )
        assert cit_reg.status_code == 201, cit_reg.text
        cit_user = cit_reg.json()["user"]
        cit_headers = {"Authorization": f"Bearer {cit_reg.json()['access_token']}"}
        assert cit_user["role"] == "citizen"

        # Register second Municipality & Ward for cross-municipality test
        muni2_resp = await client.post(
            "/api/admin/municipalities",
            headers=admin_headers,
            json={"name": "Second Civic Corp", "district": "East", "state": "Telangana"},
        )
        assert muni2_resp.status_code == 201, muni2_resp.text
        muni2_id = muni2_resp.json()["id"]

        ward_m2_resp = await client.post(
            "/api/admin/wards",
            headers=admin_headers,
            json={
                "municipality_id": muni2_id,
                "ward_number": "SC-01",
                "name": "East Zone Ward 1",
                "center_lat": 17.42,
                "center_lng": 78.65,
            },
        )
        assert ward_m2_resp.status_code == 201, ward_m2_resp.text
        ward_m2_id = ward_m2_resp.json()["id"]

        # Scenario 5: Admin cannot assign a ward from Municipality 2 to an authority in Municipality 1
        bad_assign = await client.post(
            "/api/admin/authorities",
            headers=admin_headers,
            json={
                "full_name": "Bad Officer",
                "phone": "+919000099999",
                "password": "OfficerPass1!",
                "municipality_id": muni_id,
                "ward_ids": [ward_m2_id],
                "department_id": dept_id,
            },
        )
        assert bad_assign.status_code == 400, f"Expected 400 for cross-municipality ward, got {bad_assign.status_code}"
        print("Check 5 OK: Cross-municipality ward assignment rejected (400).")

        # Register Authority A (Ward A) & Authority B (Ward B) — initially pending_approval & unverified
        auth_a_resp = await client.post(
            "/api/admin/authorities",
            headers=admin_headers,
            json={
                "full_name": "Authority Alpha",
                "phone": "+919000022222",
                "password": "OfficerPass1!",
                "municipality_id": muni_id,
                "ward_ids": [ward_a["id"]],
                "department_id": dept_id,
                "allow_shared_wards": True,
                "approve_immediately": False,
            },
        )
        assert auth_a_resp.status_code == 201, auth_a_resp.text
        auth_a_id = auth_a_resp.json()["id"]

        auth_b_resp = await client.post(
            "/api/admin/authorities",
            headers=admin_headers,
            json={
                "full_name": "Authority Beta",
                "phone": "+919000033333",
                "password": "OfficerPass1!",
                "municipality_id": muni_id,
                "ward_ids": [ward_b["id"]],
                "department_id": dept_id,
                "allow_shared_wards": True,
                "approve_immediately": True,
            },
        )
        assert auth_b_resp.status_code == 201, auth_b_resp.text
        auth_b_id = auth_b_resp.json()["id"]

        # Login as unverified/pending Authority A
        login_a = await client.post(
            "/api/auth/login",
            json={"identifier": "+919000022222", "password": "OfficerPass1!"},
        )
        assert login_a.status_code == 200
        headers_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}

        # Scenario 8: Unverified / pending authority attempts to access dashboard -> 403
        unver_dash = await client.get("/api/complaints/authority/dashboard", headers=headers_a)
        assert unver_dash.status_code == 403, f"Expected 403, got {unver_dash.status_code}"
        print("Check 8 OK: Unverified/pending authority blocked from dashboard (403).")

        # Complete OTP verification for Authority A (and test wrong OTP attempt)
        otp_send_a = await client.post("/api/auth/otp/send", headers=headers_a, json={"purpose": "authority_verify"})
        assert otp_send_a.status_code == 200, otp_send_a.text
        dev_otp_a = otp_send_a.json()["dev_otp_preview"]

        wrong_otp = await client.post("/api/auth/otp/verify", headers=headers_a, json={"otp_code": "000000", "purpose": "authority_verify"})
        assert wrong_otp.status_code == 400

        right_otp = await client.post("/api/auth/otp/verify", headers=headers_a, json={"otp_code": dev_otp_a, "purpose": "authority_verify"})
        assert right_otp.status_code == 200, right_otp.text
        assert right_otp.json()["user"]["phone_verified"] is True

        # Still pending admin approval -> MUST still be blocked with 403!
        still_pending = await client.get("/api/complaints/authority/dashboard", headers=headers_a)
        assert still_pending.status_code == 403
        print("Check OTP + Pending Gate OK: Verified OTP alone still blocked until admin approves (403).")

        # Admin approves Authority A
        approve_a = await client.post(
            f"/api/admin/users/{auth_a_id}/status",
            headers=admin_headers,
            json={"action": "approve"},
        )
        assert approve_a.status_code == 200

        # Verify OTP for Authority B
        login_b = await client.post(
            "/api/auth/login",
            json={"identifier": "+919000033333", "password": "OfficerPass1!"},
        )
        headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}
        otp_b = (await client.post("/api/auth/otp/send", headers=headers_b, json={"purpose": "authority_verify"})).json()["dev_otp_preview"]
        assert (await client.post("/api/auth/otp/verify", headers=headers_b, json={"otp_code": otp_b, "purpose": "authority_verify"})).status_code == 200

        # Create complaint in Ward B (owned by Authority B)
        comp_b_resp = await client.post(
            "/api/complaints",
            headers=cit_headers,
            json={
                "category": "Pothole",
                "description": "Large pothole in Ward B main intersection causing traffic hazard.",
                "latitude": ward_b["center_lat"],
                "longitude": ward_b["center_lng"],
                "ward_id": ward_b["id"],
            },
        )
        assert comp_b_resp.status_code == 201, comp_b_resp.text
        comp_b_id = comp_b_resp.json()["id"]

        # Scenario 1 & 2: Citizen attempts admin & authority APIs -> 403
        assert (await client.get("/api/admin/users", headers=cit_headers)).status_code == 403
        assert (await client.get("/api/complaints/authority/dashboard", headers=cit_headers)).status_code == 403
        assert (await client.patch(f"/api/complaints/{comp_b_id}/status", headers=cit_headers, json={"status": "Resolved"})).status_code == 403
        print("Checks 1 & 2 OK: Citizen blocked from admin & authority endpoints (403).")

        # Scenario 3 & 4: Authority A attempts to access Authority B's complaint OR ward ID -> 403
        assert (await client.get(f"/api/complaints/{comp_b_id}", headers=headers_a)).status_code == 403
        assert (await client.patch(f"/api/complaints/{comp_b_id}/status", headers=headers_a, json={"status": "In Progress"})).status_code == 403
        assert (await client.get(f"/api/complaints/authority/dashboard?ward_id={ward_b['id']}", headers=headers_a)).status_code == 403
        assert (await client.get(f"/api/complaints?my_location=true&ward_id={ward_b['id']}", headers=headers_a)).status_code == 403
        print("Checks 3 & 4 OK: Authority A strictly blocked from Authority B's complaint & ward (403).")

        # Authority B CAN access Ward B complaint
        assert (await client.get(f"/api/complaints/{comp_b_id}", headers=headers_b)).status_code == 200

        # Scenario 9: Authority A attempts privilege escalation to admin via profile update
        esc_role = await client.patch(
            "/api/auth/profile",
            headers=headers_a,
            json={"full_name": "Authority Alpha Edited", "role": "admin", "ward_id": ward_b["id"], "account_status": "active"},
        )
        assert esc_role.status_code == 200
        assert esc_role.json()["role"] == "authority", "Role must NOT change!"
        assert esc_role.json()["ward_id"] == ward_a["id"], "Ward must NOT change!"
        print("Check 9 OK: Self-service profile update strictly blocks role/ward tampering.")

        # Scenario 10 & 11: Citizen cannot activate self; Authority A cannot edit Authority B's jurisdiction
        assert (await client.post(f"/api/admin/users/{cit_user['id']}/status", headers=cit_headers, json={"action": "activate"})).status_code == 403
        assert (
            await client.put(
                f"/api/admin/authorities/{auth_b_id}/jurisdiction",
                headers=headers_a,
                json={"municipality_id": muni_id, "ward_ids": [ward_a["id"]]},
            )
        ).status_code == 403
        print("Checks 10 & 11 OK: Unauthorized account activation & cross-authority jurisdiction edits blocked (403).")

        # Scenario 12: User cannot mark another user's private notification as read
        notifs_cit = (await client.get("/api/notifications", headers=cit_headers)).json()["notifications"]
        assert len(notifs_cit) >= 1
        notif_id = notifs_cit[0]["id"]
        assert (await client.patch(f"/api/notifications/{notif_id}/read", headers=headers_a)).status_code == 403
        print("Check 12 OK: Cross-user private notification tampering blocked (403).")

        # Scenario 6 & 7: Deactivated citizen & authority immediately lose access (existing JWT revoked!)
        deact_cit = await client.post(
            f"/api/admin/users/{cit_user['id']}/status",
            headers=admin_headers,
            json={"action": "deactivate", "reason": "Security test deactivation"},
        )
        assert deact_cit.status_code == 200
        assert (await client.get("/api/auth/me", headers=cit_headers)).status_code == 401
        assert (
            await client.post("/api/auth/login", json={"identifier": "+919000011111", "password": "CitizenPass1!"})
        ).status_code == 403

        deact_auth = await client.post(
            f"/api/admin/users/{auth_a_id}/status",
            headers=admin_headers,
            json={"action": "deactivate", "reason": "Officer transferred"},
        )
        assert deact_auth.status_code == 200
        assert (await client.get("/api/complaints/authority/dashboard", headers=headers_a)).status_code == 401
        print("Checks 6 & 7 OK: Deactivated citizen & authority sessions immediately revoked (401) & re-login blocked (403).")


if __name__ == "__main__":
    asyncio.run(run_security_suite())
    print("\nALL 12 RBAC & JURISDICTION SECURITY TESTS PASSED!")

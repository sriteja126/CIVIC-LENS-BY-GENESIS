import asyncio
import io
import os
import sys
from pathlib import Path

import httpx
from PIL import Image, ImageDraw

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DB = BACKEND_DIR / "data" / "test_e2e.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
sys.path.insert(0, str(BACKEND_DIR))

from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


def make_test_image_bytes(kind: str = "before") -> bytes:
    """Creates a real JPEG image in memory using Pillow for CV pipeline testing."""
    img = Image.new("RGB", (256, 256), color=(110, 115, 120) if kind == "before" else (180, 185, 190))
    draw = ImageDraw.Draw(img)
    if kind == "before":
        draw.ellipse([70, 80, 185, 175], fill=(28, 30, 32), outline=(55, 55, 58), width=4)
        draw.line([50, 120, 210, 140], fill=(40, 40, 42), width=3)
    else:
        draw.rectangle([40, 60, 216, 196], fill=(165, 170, 175), outline=(150, 155, 160), width=2)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


async def run_e2e_journey():
    init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Health & Baseline Analytics
        health = await client.get("/api/health")
        assert health.status_code == 200, health.text
        assert health.json()["status"] == "ok"

        baseline = (await client.get("/api/analytics/overview")).json()
        baseline_received = baseline["summary"]["total_received"]
        baseline_resolved = baseline["summary"]["total_resolved"]
        print(f"Baseline analytics: received={baseline_received}, resolved={baseline_resolved}")

        # 2. Phone-only Citizen registration (email optional) + phone login + GPS ward check
        missing_phone = await client.post(
            "/api/auth/register",
            json={"full_name": "Vijaya", "email": "vijaya@example.org", "password": "Password123"},
        )
        assert missing_phone.status_code == 422, missing_phone.text

        reg_phone_only = await client.post(
            "/api/auth/register",
            json={
                "full_name": "Vijaya",
                "phone": "+91 98765-43210",
                "email": "",
                "password": "Password123",
            },
        )
        assert reg_phone_only.status_code == 201, reg_phone_only.text
        assert reg_phone_only.json()["user"]["phone"] == "+919876543210"
        assert reg_phone_only.json()["user"]["email"] is None

        phone_login = await client.post(
            "/api/auth/login",
            json={"identifier": "9876543210", "password": "Password123"},
        )
        assert phone_login.status_code == 200, phone_login.text
        print("Step 1a OK: Mandatory phone registration (optional email) & phone login verified.")

        # GPS ward resolution (polygon match for Ward 1 coordinates)
        ward_res = await client.post(
            "/api/location/resolve-ward",
            json={"latitude": 12.9760, "longitude": 77.5930},
        )
        assert ward_res.status_code == 200, ward_res.text
        assert ward_res.json()["resolution_source"] == "ward_boundary_geojson"
        print(f"Step 1b OK: GPS ward resolved to '{ward_res.json()['ward']['name']}'.")

        # 2b. Citizen logs in
        cit_login = await client.post(
            "/api/auth/login",
            json={"identifier": "citizen@civiclens.org", "password": "Citizen@123"},
        )
        assert cit_login.status_code == 200, cit_login.text
        cit_headers = {"Authorization": f"Bearer {cit_login.json()['access_token']}"}
        print("Step 1 OK: Citizen logged in.")

        # 3. Citizen uploads civic issue image -> AI predicts category
        before_bytes = make_test_image_bytes("before")
        classify_resp = await client.post(
            "/api/ai/classify",
            headers=cit_headers,
            files={"file": ("pothole_test.jpg", before_bytes, "image/jpeg")},
        )
        assert classify_resp.status_code == 200, classify_resp.text
        cls_data = classify_resp.json()
        assert cls_data["predicted_category"] in {
            "Pothole",
            "Garbage Overflow",
            "Damaged Streetlight",
            "Drainage Problem",
        }
        assert 0.0 <= cls_data["confidence"] <= 1.0
        assert len(cls_data["image_embedding"]) == 56
        assert cls_data["uploaded_image_url"].startswith("/uploads/before/")
        print(
            f"Step 2 OK: AI predicted '{cls_data['predicted_category']}' "
            f"(conf={cls_data['confidence']}, mode={cls_data['model_mode']})."
        )

        # 4. Duplicate check & Priority preview
        ref_data = (await client.get("/api/analytics/reference-data")).json()
        ward_id = ref_data["wards"][0]["id"]
        dept_id = ref_data["departments"][0]["id"]

        dup_resp = await client.post(
            "/api/ai/check-duplicates",
            headers=cit_headers,
            json={
                "category": "Pothole",
                "description": "Deep pothole outside government school gate causing waterlogging and traffic hazard.",
                "latitude": 12.9760,
                "longitude": 77.5930,
                "image_embedding": cls_data["image_embedding"],
            },
        )
        assert dup_resp.status_code == 200, dup_resp.text

        prio_resp = await client.post(
            "/api/ai/recommend-priority",
            headers=cit_headers,
            json={
                "category": "Pothole",
                "description": "Deep pothole outside government school gate causing waterlogging and traffic hazard.",
                "latitude": 12.9760,
                "longitude": 77.5930,
                "ward_id": ward_id,
            },
        )
        assert prio_resp.status_code == 200, prio_resp.text
        assert prio_resp.json()["priority"] in {"High", "Critical"}
        print(f"Step 3 OK: Priority scored as {prio_resp.json()['priority']} ({prio_resp.json()['priority_score']}).")

        # 5. Citizen submits complaint
        create_resp = await client.post(
            "/api/complaints",
            headers=cit_headers,
            json={
                "category": "Pothole",
                "ai_predicted_category": cls_data["predicted_category"],
                "ai_confidence": cls_data["confidence"],
                "ai_model_mode": cls_data["model_mode"],
                "user_corrected_category": cls_data["predicted_category"] != "Pothole",
                "description": "Deep pothole outside government school gate causing waterlogging and traffic hazard.",
                "before_image_url": cls_data["uploaded_image_url"],
                "image_embedding": cls_data["image_embedding"],
                "latitude": 12.9760,
                "longitude": 77.5930,
                "address_label": "School Gate Main Road",
                "ward_id": ward_id,
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        complaint = create_resp.json()
        cid = complaint["id"]
        tracking_id = complaint["tracking_id"]
        assert complaint["status"] == "Submitted"
        assert complaint["is_sample_data"] is False
        print(f"Step 4 OK: Complaint submitted (tracking_id={tracking_id}).")

        # 6. Municipal Authority logs in with dashed demo phone number (+91-98450-44556) and sees the complaint
        auth_login = await client.post(
            "/api/auth/login",
            json={"identifier": "+91-98450-44556", "password": "Authority@123"},
        )
        assert auth_login.status_code == 200, auth_login.text
        auth_headers = {"Authorization": f"Bearer {auth_login.json()['access_token']}"}

        queue_resp = await client.get("/api/complaints?my_location=true", headers=auth_headers)
        assert queue_resp.status_code == 200
        assert any(c["id"] == cid for c in queue_resp.json()["complaints"])
        print("Step 5 OK: Authority demo phone login (+91-98450-44556) & allocated-location queue verified.")

        # 7. Authority assigns department and updates status -> In Progress
        assign_resp = await client.post(
            f"/api/complaints/{cid}/assign",
            headers=auth_headers,
            json={"department_id": dept_id, "notes": "Dispatched road patching crew."},
        )
        assert assign_resp.status_code == 200, assign_resp.text
        assert assign_resp.json()["status"] == "Assigned"

        status_resp = await client.patch(
            f"/api/complaints/{cid}/status",
            headers=auth_headers,
            json={"status": "In Progress", "note": "Asphalt patching started on site."},
        )
        assert status_resp.status_code == 200, status_resp.text
        assert status_resp.json()["status"] == "In Progress"
        print("Step 6 OK: Authority assigned department & updated status to In Progress.")

        # 8. Authority uploads after-resolution image -> AI comparison -> confirms Resolved
        after_bytes = make_test_image_bytes("after")
        ver_resp = await client.post(
            f"/api/ai/verify-resolution/{cid}",
            headers=auth_headers,
            files={"file": ("pothole_fixed.jpg", after_bytes, "image/jpeg")},
        )
        assert ver_resp.status_code == 200, ver_resp.text
        ver_data = ver_resp.json()
        assert ver_data["ai_verdict"] in {
            "Appears resolved",
            "Partially resolved",
            "Issue still visible",
            "Unable to verify",
        }

        res_confirm = await client.post(
            f"/api/complaints/{cid}/confirm-resolution",
            headers=auth_headers,
            json={
                "after_image_url": ver_data["after_image_url"],
                "human_confirmed": True,
                "note": "Verified smooth asphalt patch on site.",
            },
        )
        assert res_confirm.status_code == 200, res_confirm.text
        assert res_confirm.json()["status"] == "Resolved"
        print(
            f"Step 7 OK: Resolution verified ({ver_data['ai_verdict']}, SSIM={ver_data['ssim_score']}) & confirmed Resolved."
        )

        # 9. Citizen submits feedback & tracks by ID
        fb_resp = await client.post(
            f"/api/complaints/{cid}/feedback",
            headers=cit_headers,
            json={"rating": 5, "comment": "Quickly repaired.", "issue_resolved_satisfactorily": True},
        )
        assert fb_resp.status_code == 201, fb_resp.text
        track_resp = await client.get(f"/api/complaints/track/{tracking_id}")
        assert track_resp.status_code == 200
        assert track_resp.json()["feedback"]["rating"] == 5
        print("Step 8 OK: Citizen feedback recorded & public tracking verified.")

        # 10. Governance analytics & AI assistant reflect updated DB records
        updated = (await client.get("/api/analytics/overview")).json()
        assert updated["summary"]["total_received"] == baseline_received + 1
        assert updated["summary"]["total_resolved"] == baseline_resolved + 1

        period_cmp = (await client.get("/api/analytics/compare-periods")).json()
        assert len(period_cmp["comparison"]) == 2

        assistant_resp = await client.post(
            "/api/analytics/assistant",
            json={"question": "Which ward has the highest pending complaints?"},
        )
        assert assistant_resp.status_code == 200, assistant_resp.text
        assert assistant_resp.json()["grounded_on_live_db"] is True
        assert "answer" in assistant_resp.json()
        print(
            f"Step 9 OK: Governance analytics updated (received={updated['summary']['total_received']}, "
            f"resolved={updated['summary']['total_resolved']}) & AI Assistant grounded."
        )

        # 11. RBAC Check: Citizen must NOT be able to access Admin or Authority endpoints
        forbidden_admin = await client.get("/api/admin/users", headers=cit_headers)
        assert forbidden_admin.status_code == 403
        forbidden_status = await client.patch(
            f"/api/complaints/{cid}/status",
            headers=cit_headers,
            json={"status": "Rejected"},
        )
        assert forbidden_status.status_code == 403
        print("Step 10 OK: Role-based access control enforced (403 on unauthorized citizen actions).")


if __name__ == "__main__":
    asyncio.run(run_e2e_journey())
    print("\nALL E2E JOURNEY CHECKS PASSED!")

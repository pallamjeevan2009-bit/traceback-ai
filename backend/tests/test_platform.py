import io

from PIL import Image, ImageDraw


def make_test_image_bytes(color=(20, 20, 25), accent=(45, 95, 195), size=(160, 160)) -> bytes:
    img = Image.new("RGB", size, color=(235, 238, 242))
    draw = ImageDraw.Draw(img)
    # Draw backpack-like shape in center
    draw.rounded_rectangle([35, 25, 125, 140], radius=18, fill=color)
    draw.rectangle([52, 75, 108, 120], fill=accent)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def register_and_login(client, email: str, full_name: str, role: str = "user") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "role": role,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_authentication_and_security(client):
    # 1. Successful registration
    reg = register_and_login(client, "alice.auth@university.edu", "Alice Auth")
    assert reg["user"]["email"] == "alice.auth@university.edu"
    token = reg["access_token"]

    # 2. Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice Dup",
            "email": "alice.auth@university.edu",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "role": "user",
        },
    )
    assert dup.status_code == 409

    # 3. Invalid login rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice.auth@university.edu", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # 4. Unauthorized access rejected
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/admin/dashboard", headers={"Authorization": f"Bearer {token}"}).status_code == 403

    # 5. Invalid token rejected
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401


def test_malicious_file_upload_rejected(client):
    reg = register_and_login(client, "uploader@university.edu", "Uploader User")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    bad_file = ("malware.jpg", io.BytesIO(b"not-an-actual-jpeg-payload-executable"), "image/jpeg")
    resp = client.post(
        "/api/lost-items",
        headers=headers,
        data={
            "item_name": "Wallet",
            "category": "Wallets",
            "description": "Brown leather wallet",
            "colour": "Brown",
            "lost_location": "Cafeteria",
            "city": "Metro City",
            "lost_at": "2026-12-08T10:00:00Z",
        },
        files=[("images", bad_file)],
    )
    assert resp.status_code == 400


def test_ai_matching_dimensions(client):
    from app.ai.embeddings import cosine_similarity, generate_image_embedding, generate_text_embedding
    from app.matching.engine import compute_category_score, compute_location_score

    img1 = make_test_image_bytes(color=(20, 20, 25), accent=(50, 90, 180))
    img2 = make_test_image_bytes(color=(22, 22, 28), accent=(55, 95, 185))
    img3 = make_test_image_bytes(color=(220, 40, 40), accent=(250, 210, 40))

    emb1 = generate_image_embedding(img1)
    emb2 = generate_image_embedding(img2)
    emb3 = generate_image_embedding(img3)

    assert cosine_similarity(emb1, emb1) > 0.99
    assert cosine_similarity(emb1, emb2) > cosine_similarity(emb1, emb3)
    assert compute_category_score("Bags", "Laptops") < compute_category_score("Bags", "Bags")
    assert compute_location_score("University Library", "Metro City", None, None, "University Library 2nd Floor", "Metro City", None, None) > 50.0
    assert cosine_similarity(
        generate_text_embedding("Black backpack lost in university library"),
        generate_text_embedding("Black rucksack found inside university reading hall"),
    ) > 0.25


def test_end_to_end_acceptance_scenario_and_privacy(client):
    """
    Full 15-step Acceptance Scenario:
    Student loses black backpack in University Library -> Finder reports it ->
    AI analyzes images & matches -> Notification sent -> Verification questions (no private leak) ->
    Claimant verifies -> Recovery coordinated & dual-confirmed -> Case Closed -> Admin stats updated.
    """
    # STEP 1: Student registers and logs in
    student = register_and_login(client, "maya.student@university.edu", "Maya Student")
    student_headers = {"Authorization": f"Bearer {student['access_token']}"}

    finder = register_and_login(client, "liam.finder@university.edu", "Liam Finder")
    finder_headers = {"Authorization": f"Bearer {finder['access_token']}"}

    # Login seeded admin & recovery agent
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@traceback.ai", "password": "Password123!"},
    ).json()
    admin_headers = {"Authorization": f"Bearer {admin_login['access_token']}"}

    agent_login = client.post(
        "/api/auth/login",
        json={"email": "agent@traceback.ai", "password": "Password123!"},
    ).json()
    agent_headers = {"Authorization": f"Bearer {agent_login['access_token']}"}

    backpack_photo = make_test_image_bytes(color=(18, 18, 22), accent=(45, 95, 195))

    # STEP 2 & 3: Student submits Lost Item Report with photo
    lost_resp = client.post(
        "/api/lost-items",
        headers=student_headers,
        data={
            "item_name": "Black Backpack",
            "category": "Bags",
            "description": "Black backpack with NorthFace patch, blue carabiner clip, and silver pin",
            "colour": "Black",
            "brand": "NorthFace",
            "distinctive_features": "Blue carabiner clip and NASA sticker inside pocket",
            "lost_location": "University Library",
            "city": "Metro City",
            "lost_at": "2026-12-09T09:00:00Z",
            "run_sync": "true",
        },
        files=[("images", ("backpack_lost.jpg", io.BytesIO(backpack_photo), "image/jpeg"))],
    )
    assert lost_resp.status_code == 201, lost_resp.text
    lost_data = lost_resp.json()
    assert lost_data["report_code"].startswith("LST-")

    # STEP 4, 5, 6, 7: Finder submits Found Item Report with photo & encrypted private features
    found_resp = client.post(
        "/api/found-items",
        headers=finder_headers,
        data={
            "item_name": "Black Backpack",
            "category": "Bags",
            "description": "Black backpack found near study tables in university library",
            "colour": "Black",
            "brand": "NorthFace",
            "private_features": "Blue carabiner clip and NASA sticker inside pocket",
            "public_features": "Black padded straps",
            "found_location": "University Library",
            "city": "Metro City",
            "storage_location": "Library Security Desk Locker 7",
            "found_at": "2026-12-09T10:30:00Z",
            "run_sync": "true",
        },
        files=[("images", ("backpack_found.jpg", io.BytesIO(backpack_photo), "image/jpeg"))],
    )
    assert found_resp.status_code == 201, found_resp.text
    found_data = found_resp.json()
    found_id = found_data["id"]

    # Verify privacy: student cannot see private_features or storage_location!
    public_found_view = client.get(f"/api/found-items/{found_id}", headers=student_headers).json()
    assert public_found_view["private_features"] is None
    assert "Locker 7" not in public_found_view["storage_location"]

    # Check AI matches for student
    matches_resp = client.get("/api/matches", headers=student_headers)
    assert matches_resp.status_code == 200
    matches = matches_resp.json()
    assert len(matches) >= 1
    match = matches[0]
    assert match["overall_score"] >= 70.0
    assert match["image_score"] >= 90.0

    # STEP 8: Notification Agent notified claimant
    notifs = client.get("/api/notifications", headers=student_headers).json()
    assert any(n["notification_type"] in ("high_confidence_match", "potential_match") for n in notifs["items"])

    # STEP 9: Ownership Verification Agent generates challenge without leaking private details
    verif_start = client.post(f"/api/verification/{match['id']}/start", headers=student_headers)
    assert verif_start.status_code == 200
    verif_data = verif_start.json()
    assert "encrypted_reference_data" not in verif_data
    assert "Locker 7" not in str(verif_data["questions"])

    # Test incorrect answers first (attempt 1 -> Additional Information Required / Manual Review)
    wrong_submit = client.post(
        f"/api/verification/{verif_data['id']}/submit",
        headers=student_headers,
        json={
            "answers": [
                {"id": q["id"], "answer": "Red leather Gucci bag with gold chain"}
                for q in verif_data["questions"]
            ]
        },
    )
    assert wrong_submit.status_code == 200
    assert wrong_submit.json()["verification_status"] != "Verification Successful"

    # STEP 10 & 11: Student provides genuine matching answers -> Verification Successful!
    right_submit = client.post(
        f"/api/verification/{verif_data['id']}/submit",
        headers=student_headers,
        json={
            "answers": [
                {"id": q["id"], "answer": "NorthFace black backpack with blue carabiner clip and NASA sticker inside pocket at University Library"}
                for q in verif_data["questions"]
            ]
        },
    )
    assert right_submit.status_code == 200
    assert right_submit.json()["verification_status"] == "Verification Successful"

    # STEP 12: Recovery Coordination Agent created case; schedule & test invalid status transition
    recoveries = client.get("/api/recovery", headers=student_headers).json()
    assert len(recoveries) >= 1
    case = recoveries[0]

    # Invalid backward status transition should return 400
    bad_transition = client.put(
        f"/api/recovery/{case['id']}/status",
        headers=agent_headers,
        json={"recovery_status": "Match Identified"},
    )
    assert bad_transition.status_code == 400

    # Valid handover schedule
    sched = client.put(
        f"/api/recovery/{case['id']}/status",
        headers=agent_headers,
        json={
            "recovery_status": "Handover Scheduled",
            "handover_location": "University Library Main Security Desk",
        },
    )
    assert sched.status_code == 200
    assert sched.json()["recovery_status"] == "Handover Scheduled"

    # STEP 13 & 14: Both parties confirm return -> Case Closed
    c1 = client.post(f"/api/recovery/{case['id']}/confirm", headers=student_headers)
    assert c1.status_code == 200
    assert c1.json()["claimant_confirmed"] is True

    c2 = client.post(f"/api/recovery/{case['id']}/confirm", headers=finder_headers)
    assert c2.status_code == 200
    assert c2.json()["recovery_status"] == "Case Closed"

    # STEP 15: Admin dashboard reflects recovery & agent execution logs
    admin_dash = client.get("/api/admin/dashboard", headers=admin_headers).json()
    assert admin_dash["kpis"]["total_recovered"] >= 1
    assert admin_dash["kpis"]["total_matches"] >= 1

    agent_logs = client.get("/api/admin/agent-logs", headers=admin_headers).json()
    agent_names = {log["agent_name"] for log in agent_logs}
    assert "ReportAnalysisAgent" in agent_names
    assert "ImageIntelligenceAgent" in agent_names
    assert "MatchmakingAgent" in agent_names
    assert "OwnershipVerificationAgent" in agent_names
    assert "NotificationAgent" in agent_names
    assert "RecoveryCoordinationAgent" in agent_names
    assert "FraudDetectionAgent" in agent_names


def test_repeated_verification_failures_create_fraud_alert_and_escalate(client):
    owner = register_and_login(client, "owner.laptop@university.edu", "Owner Laptop")
    owner_h = {"Authorization": f"Bearer {owner['access_token']}"}
    impostor = register_and_login(client, "impostor@university.edu", "Impostor User")
    impostor_h = {"Authorization": f"Bearer {impostor['access_token']}"}
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@traceback.ai", "password": "Password123!"},
    ).json()
    admin_h = {"Authorization": f"Bearer {admin_login['access_token']}"}

    client.post(
        "/api/lost-items",
        headers=impostor_h,
        data={
            "item_name": "Silver Laptop",
            "category": "Laptops",
            "description": "Silver laptop lost on campus",
            "colour": "Silver",
            "lost_location": "Engineering Hall",
            "city": "Metro City",
            "lost_at": "2026-12-09T08:00:00Z",
            "run_sync": "true",
        },
    )
    client.post(
        "/api/found-items",
        headers=owner_h,
        data={
            "item_name": "Silver Laptop",
            "category": "Laptops",
            "description": "Silver laptop found in Engineering Hall",
            "colour": "Silver",
            "brand": "Apple",
            "private_features": "Engraved initials J.K. and green hexagon sticker",
            "found_location": "Engineering Hall",
            "city": "Metro City",
            "storage_location": "Admin Vault 2",
            "found_at": "2026-12-09T09:00:00Z",
            "run_sync": "true",
        },
    )

    matches = client.get("/api/matches", headers=impostor_h).json()
    laptop_match = next(m for m in matches if m["found_item"]["item_name"] == "Silver Laptop")
    verif = client.post(f"/api/verification/{laptop_match['id']}/start", headers=impostor_h).json()

    for _ in range(3):
        res = client.post(
            f"/api/verification/{verif['id']}/submit",
            headers=impostor_h,
            json={"answers": [{"id": q["id"], "answer": "Black Dell laptop with no stickers"} for q in verif["questions"]]},
        )
        assert res.status_code == 200

    assert res.json()["verification_status"] == "Verification Failed"
    alerts = client.get("/api/admin/fraud-alerts", headers=admin_h).json()
    assert any(a["report_id"] == verif["id"] for a in alerts)


def test_report_updates_admin_manual_review_and_recovery_cancellation(client):
    user_a = register_and_login(client, "updates.claimant@university.edu", "Claimant Update")
    h_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    user_b = register_and_login(client, "updates.finder@university.edu", "Finder Update")
    h_b = {"Authorization": f"Bearer {user_b['access_token']}"}
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@traceback.ai", "password": "Password123!"},
    ).json()
    admin_h = {"Authorization": f"Bearer {admin_login['access_token']}"}

    lost = client.post(
        "/api/lost-items",
        headers=h_a,
        data={
            "item_name": "Blue Watch",
            "category": "Watches",
            "description": "Blue analog watch lost at gym",
            "colour": "Blue",
            "lost_location": "Campus Gym",
            "city": "Metro City",
            "lost_at": "2026-12-09T07:00:00Z",
            "run_sync": "true",
        },
    ).json()

    # Update report
    upd = client.put(
        f"/api/lost-items/{lost['id']}",
        headers=h_a,
        json={"brand": "Seiko", "distinctive_features": "Blue nylon strap"},
    )
    assert upd.status_code == 200
    assert upd.json()["brand"] == "Seiko"

    client.post(
        "/api/found-items",
        headers=h_b,
        data={
            "item_name": "Blue Watch",
            "category": "Watches",
            "description": "Blue analog watch found at gym locker room",
            "colour": "Blue",
            "brand": "Seiko",
            "private_features": "Blue nylon strap with scratched clasp",
            "found_location": "Campus Gym",
            "city": "Metro City",
            "storage_location": "Gym Reception Desk",
            "found_at": "2026-12-09T08:30:00Z",
            "run_sync": "true",
        },
    )

    matches = client.get("/api/matches", headers=h_a).json()
    watch_match = next(m for m in matches if m["lost_item_id"] == lost["id"])
    verif = client.post(f"/api/verification/{watch_match['id']}/start", headers=h_a).json()

    # Admin manually approves verification
    rev = client.post(
        f"/api/verification/{verif['id']}/review",
        headers=admin_h,
        json={"decision": "approve", "notes": "Verified receipt in person"},
    )
    assert rev.status_code == 200
    assert rev.json()["verification_status"] == "Verification Successful"

    recoveries = client.get("/api/recovery", headers=h_a).json()
    watch_case = next(r for r in recoveries if r["match_id"] == watch_match["id"])

    # Cancel recovery case
    cancel = client.put(
        f"/api/recovery/{watch_case['id']}/status",
        headers=admin_h,
        json={"recovery_status": "Cancelled", "note": "Claimant withdrew"},
    )
    assert cancel.status_code == 200
    assert cancel.json()["recovery_status"] == "Cancelled"


def test_auth_lifecycle_logout_email_verify_and_password_reset(client, db_session):
    from app.models import User

    reg = register_and_login(client, "lifecycle.user@university.edu", "Lifecycle User")
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile & request deletion
    prof = client.put("/api/auth/me", headers=headers, json={"full_name": "Lifecycle Updated", "phone": "+1-555-8888"})
    assert prof.status_code == 200
    assert prof.json()["full_name"] == "Lifecycle Updated"

    del_req = client.post("/api/auth/request-deletion", headers=headers)
    assert del_req.status_code == 200

    # Verify email using DB verification_token
    u = db_session.query(User).filter(User.email == "lifecycle.user@university.edu").first()
    verif_tok = u.verification_token

    ver = client.post("/api/auth/verify-email", json={"token": verif_tok})
    assert ver.status_code == 200

    # Forgot & Reset Password
    fg = client.post("/api/auth/forgot-password", json={"email": "lifecycle.user@university.edu"})
    assert fg.status_code == 200

    db_session.expire_all()
    u = db_session.query(User).filter(User.email == "lifecycle.user@university.edu").first()
    reset_tok = u.reset_token

    rp = client.post("/api/auth/reset-password", json={"token": reset_tok, "new_password": "NewPassword999!"})
    assert rp.status_code == 200

    # Logout revokes current JWT token
    lo = client.post("/api/auth/logout", headers=headers)
    assert lo.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    # Login with new password works
    new_login = client.post(
        "/api/auth/login",
        json={"email": "lifecycle.user@university.edu", "password": "NewPassword999!"},
    )
    assert new_login.status_code == 200


def test_privacy_redaction_and_pii_sanitization(client):
    finder = register_and_login(client, "id.finder@university.edu", "ID Finder")
    finder_h = {"Authorization": f"Bearer {finder['access_token']}"}
    viewer = register_and_login(client, "public.viewer@university.edu", "Public Viewer")
    viewer_h = {"Authorization": f"Bearer {viewer['access_token']}"}

    id_img = make_test_image_bytes(color=(210, 220, 235), accent=(30, 60, 120))
    resp = client.post(
        "/api/found-items",
        headers=finder_h,
        data={
            "item_name": "Student Identity Card",
            "category": "Identity Cards",
            "description": "Found ID card, contact me at finder.personal@example.com or 555-234-5678",
            "colour": "White",
            "private_features": "ID number 987654321 belongs to John Doe",
            "found_location": "Student Union",
            "city": "Metro City",
            "storage_location": "Security Safe 9",
            "found_at": "2026-12-09T11:00:00Z",
            "run_sync": "true",
        },
        files=[("images", ("id_card.jpg", io.BytesIO(id_img), "image/jpeg"))],
    )
    assert resp.status_code == 201
    created = resp.json()
    assert created["images"][0]["is_redacted"] is True

    public_view = client.get(f"/api/found-items/{created['id']}", headers=viewer_h).json()
    assert "[REDACTED-EMAIL]" in public_view["description"]
    assert "[REDACTED-PHONE]" in public_view["description"]
    assert public_view["private_features"] is None
    assert "Safe 9" not in public_view["storage_location"]


def test_organization_and_admin_management_flows(client):
    mgr = register_and_login(client, "new.mgr@airport.org", "Airport Manager", role="org_manager")
    mgr_h = {"Authorization": f"Bearer {mgr['access_token']}"}
    staff = register_and_login(client, "new.staff@airport.org", "Airport Staff", role="user")
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@traceback.ai", "password": "Password123!"},
    ).json()
    admin_h = {"Authorization": f"Bearer {admin_login['access_token']}"}

    org = client.post(
        "/api/organizations",
        headers=mgr_h,
        json={
            "organization_name": "Metro International Airport",
            "organization_type": "airport",
            "address": "Terminal 1",
            "city": "Metro City",
            "contact_email": "lost@metroairport.org",
        },
    )
    assert org.status_code == 201

    assign = client.post(f"/api/organizations/staff/{staff['user']['id']}", headers=mgr_h)
    assert assign.status_code == 200

    dash = client.get("/api/organizations/dashboard", headers=mgr_h)
    assert dash.status_code == 200
    assert dash.json()["stats"]["staff_count"] >= 2

    # Admin category CRUD + user toggle
    cat = client.post("/api/admin/categories", headers=admin_h, json={"name": "Musical Instruments", "description": "Guitars, cases"})
    assert cat.status_code == 201
    cat_id = cat.json()["id"]
    assert client.delete(f"/api/admin/categories/{cat_id}", headers=admin_h).status_code == 200

    toggle = client.put(f"/api/admin/users/{staff['user']['id']}/toggle-active", headers=admin_h)
    assert toggle.status_code == 200
    assert toggle.json()["is_active"] is False


def test_matching_engine_math_unit_cases(client):
    from datetime import datetime, timedelta, timezone

    from app.matching.engine import (
        classify_confidence_tier,
        compute_colour_score,
        compute_time_score,
        haversine_km,
    )

    assert haversine_km(40.7128, -74.0060, 40.7128, -74.0060) == 0.0
    assert compute_colour_score("black", "charcoal") >= 70.0
    assert compute_colour_score("black", "yellow") < 30.0

    t0 = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
    assert compute_time_score(t0, t0 + timedelta(hours=2)) == 100.0
    assert compute_time_score(t0, t0 - timedelta(days=5)) == 15.0

    assert classify_confidence_tier(90.0) == "Very High Match"
    assert classify_confidence_tier(75.0) == "High Match"
    assert classify_confidence_tier(55.0) == "Possible Match"
    assert classify_confidence_tier(30.0) == "Low Match"


def test_vectorized_candidate_retrieval_and_security_headers(client, db_session):
    from app.ai.embeddings import generate_text_embedding
    from app.matching.engine import fetch_vector_candidates_local
    from app.security.rate_limit import DistributedRateLimiter

    # Verify security headers on API responses
    resp = client.get("/api/public/stats")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in resp.headers
    assert "max-age=15" in (resp.headers.get("Cache-Control") or "")

    # Verify vectorized local top-K candidate lookup returns matches cleanly
    q_vec = generate_text_embedding("black backpack university library")
    candidates = fetch_vector_candidates_local(db_session, "lost", q_vec, limit=10)
    assert isinstance(candidates, list)

    # Verify rate limiter enforces ceiling and isolates keys
    limiter = DistributedRateLimiter(max_requests=2, window_seconds=60)
    assert limiter.is_allowed("ip1:test") is True
    assert limiter.is_allowed("ip1:test") is True
    assert limiter.is_allowed("ip1:test") is False
    assert limiter.is_allowed("ip2:test") is True




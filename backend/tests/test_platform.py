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


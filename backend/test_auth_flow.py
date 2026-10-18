import uuid
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app
from app.database.connection import SessionLocal
from app.models.user import User

client = TestClient(app)

def test_full_auth_flow():
    test_id = str(uuid.uuid4())[:8]
    test_name = f"Test User {test_id}"
    test_email = f"test_{test_id}@example.com"
    test_password = "SecurePassword123!"

    print("=" * 60)
    print("RUNNING WEEK 2 AUTHENTICATION MILESTONE TESTS")
    print("=" * 60)

    # 1. Test Registration
    print("\n[1] Testing Registration API (POST /api/auth/register)...")
    reg_response = client.post(
        "/api/auth/register",
        json={
            "name": test_name,
            "email": test_email,
            "password": test_password,
            "role": "developer",
        },
    )
    assert reg_response.status_code == 201, f"Expected 201, got {reg_response.status_code}: {reg_response.text}"
    user_data = reg_response.json()
    assert user_data["email"] == test_email
    assert user_data["name"] == test_name
    assert "password" not in user_data
    assert "password_hash" not in user_data
    user_id = user_data["id"]
    print(f" -> Registration successful! User ID: {user_id}, Email: {user_data['email']}")

    # Verify password in DB is hashed and NOT plaintext
    db = SessionLocal()
    try:
        user_in_db = db.execute(select(User).where(User.id == user_id)).scalar_one()
        assert user_in_db.password_hash != test_password, "Password is stored in plaintext!"
        assert user_in_db.password_hash.startswith("$2b$") or user_in_db.password_hash.startswith("$2a$"), "Not a valid bcrypt hash!"
        print(" -> Verified: Password stored as bcrypt hash in DB, never plain text.")
    finally:
        db.close()

    # 2. Test Duplicate Registration
    print("\n[2] Testing Duplicate Registration Rejection...")
    dup_response = client.post(
        "/api/auth/register",
        json={
            "name": test_name,
            "email": test_email,
            "password": test_password,
        },
    )
    assert dup_response.status_code == 400, f"Expected 400, got {dup_response.status_code}: {dup_response.text}"
    print(f" -> Duplicate email rejected correctly: {dup_response.json()['detail']}")

    # 3. Test Login with Valid Credentials
    print("\n[3] Testing Login API (POST /api/auth/login)...")
    login_response = client.post(
        "/api/auth/login",
        json={
            "email": test_email,
            "password": test_password,
        },
    )
    assert login_response.status_code == 200, f"Expected 200, got {login_response.status_code}: {login_response.text}"
    login_data = login_response.json()
    assert "access_token" in login_data
    assert login_data["token_type"].lower() == "bearer"
    token = login_data["access_token"]
    print(f" -> Login successful! JWT access token received (length: {len(token)}).")

    # 4. Test Login with Invalid Password
    print("\n[4] Testing Login with Invalid Password...")
    bad_login_response = client.post(
        "/api/auth/login",
        json={
            "email": test_email,
            "password": "WrongPassword!",
        },
    )
    assert bad_login_response.status_code == 401, f"Expected 401, got {bad_login_response.status_code}"
    print(" -> Invalid password correctly rejected with 401 Unauthorized.")

    # 5. Test Login with Non-existent Email
    print("\n[5] Testing Login with Non-existent Email...")
    nonexistent_response = client.post(
        "/api/auth/login",
        json={
            "email": f"nonexistent_{uuid.uuid4()}@example.com",
            "password": test_password,
        },
    )
    assert nonexistent_response.status_code == 401, f"Expected 401, got {nonexistent_response.status_code}"
    print(" -> Non-existent email correctly rejected with 401 Unauthorized.")

    # 6. Test Unauthenticated Requests to Protected API
    print("\n[6] Testing Protected API without Token...")
    unauth_response = client.get("/api/auth/me")
    assert unauth_response.status_code == 401, f"Expected 401, got {unauth_response.status_code}"
    print(" -> Unauthenticated request correctly rejected with 401 Unauthorized.")

    # 7. Test Authenticated Requests with Valid Token
    print("\n[7] Testing Protected API with Valid Bearer Token (GET /api/auth/me)...")
    auth_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert auth_response.status_code == 200, f"Expected 200, got {auth_response.status_code}: {auth_response.text}"
    profile = auth_response.json()
    assert profile["email"] == test_email
    assert profile["id"] == user_id
    print(f" -> Protected endpoint accessed! Authenticated as: {profile['name']} ({profile['email']})")

    # 8. Test Protected Test Endpoint
    print("\n[8] Testing Protected Test API (GET /api/auth/protected-test)...")
    test_endpoint_response = client.get(
        "/api/auth/protected-test",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert test_endpoint_response.status_code == 200
    print(f" -> Protected test response: {test_endpoint_response.json()['message']}")

    # 9. Test Inactive User Handling
    print("\n[9] Testing Inactive User Handling...")
    db = SessionLocal()
    try:
        user_in_db = db.execute(select(User).where(User.id == user_id)).scalar_one()
        user_in_db.is_active = False
        db.commit()
    finally:
        db.close()

    inactive_login_response = client.post(
        "/api/auth/login",
        json={
            "email": test_email,
            "password": test_password,
        },
    )
    assert inactive_login_response.status_code == 403, f"Expected 403, got {inactive_login_response.status_code}"
    print(f" -> Inactive user correctly blocked with 403 Forbidden: {inactive_login_response.json()['detail']}")

    # Cleanup test user
    db = SessionLocal()
    try:
        user_to_delete = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
        if user_to_delete:
            db.delete(user_to_delete)
            db.commit()
            print("\n -> Test user cleaned up from database.")
    finally:
        db.close()

    print("\n" + "=" * 60)
    print("ALL WEEK 2 AUTHENTICATION TESTS PASSED SUCCESSFULLY! (100%)")
    print("=" * 60)

if __name__ == "__main__":
    test_full_auth_flow()

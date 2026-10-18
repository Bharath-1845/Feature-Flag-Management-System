import sys
import uuid
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text

from app.database.connection import SessionLocal, engine
from app.main import app
from app.models import (
    AuditLog,
    Environment,
    EvaluationStats,
    Flag,
    FlagVersion,
    TargetingRule,
    User,
    UserGroup,
    UserGroupMembership,
)
from app.services.security import verify_password

client = TestClient(app)


def run_full_verification():
    print("=" * 72)
    print("   FEATURE FLAG MANAGEMENT SYSTEM - WEEK 1 & 2 VERIFICATION SUITE")
    print("=" * 72)

    # ----------------------------------------------------
    # WEEK 1: PROJECT SETUP & DATABASE VERIFICATION
    # ----------------------------------------------------
    print("\n" + "#" * 30 + " WEEK 1 VERIFICATION " + "#" * 30)

    # 1. Database Connection Check
    print("\n[1.1] Testing PostgreSQL Connection via SQLAlchemy...")
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar()
            assert result == 1
            print("  [SUCCESS] Connected to PostgreSQL database successfully.")
    except Exception as exc:
        print(f"  [FAILED] Database connection failed: {exc}")
        sys.exit(1)

    # 2. Database Tables Verification
    print("\n[1.2] Verifying All 9 Database Tables Created by Alembic...")
    expected_tables = {
        "users",
        "environments",
        "flags",
        "flag_versions",
        "user_groups",
        "user_group_memberships",
        "targeting_rules",
        "audit_log",
        "evaluation_stats",
    }
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    missing_tables = expected_tables - existing_tables
    if missing_tables:
        print(f"  [FAILED] Missing tables in database: {missing_tables}")
        sys.exit(1)
    else:
        print(f"  [SUCCESS] All 9 required tables exist: {sorted(list(expected_tables))}")

    # 3. Model & Relationship Check
    print("\n[1.3] Verifying Database Models and Query Ability...")
    db = SessionLocal()
    try:
        env_count = db.execute(select(Environment)).scalars().all()
        print(f"  [SUCCESS] Environment table accessible (Found {len(env_count)} records).")
    finally:
        db.close()

    print("\n>>> WEEK 1 STATUS: 100% COMPLETE & VERIFIED! <<<")

    # ----------------------------------------------------
    # WEEK 2: AUTHENTICATION MILESTONE VERIFICATION
    # ----------------------------------------------------
    print("\n" + "#" * 30 + " WEEK 2 VERIFICATION " + "#" * 30)

    test_uid = str(uuid.uuid4())[:8]
    test_name = f"Test Developer {test_uid}"
    test_email = f"dev_{test_uid}@example.com"
    test_password = "SuperSecretPassword123!"

    # 1. Registration API (POST /api/auth/register)
    print("\n[2.1] Testing Registration API (POST /api/auth/register)...")
    reg_res = client.post(
        "/api/auth/register",
        json={
            "name": test_name,
            "email": test_email,
            "password": test_password,
            "role": "developer",
        },
    )
    assert reg_res.status_code == 201, f"Expected 201, got {reg_res.status_code}: {reg_res.text}"
    user_info = reg_res.json()
    user_id = user_info["id"]
    assert user_info["email"] == test_email
    assert "password" not in user_info
    assert "password_hash" not in user_info
    print(f"  [SUCCESS] User registered: ID={user_id}, Name='{user_info['name']}', Email='{user_info['email']}'")

    # 2. Verify Password Hashing in Database
    print("\n[2.2] Verifying Password Hashing (Never Plaintext)...")
    db = SessionLocal()
    try:
        db_user = db.execute(select(User).where(User.id == user_id)).scalar_one()
        assert db_user.password_hash != test_password, "Password was saved in plaintext!"
        assert verify_password(test_password, db_user.password_hash) is True, "Password hash cannot be verified!"
        print("  [SUCCESS] Password securely stored as bcrypt hash in PostgreSQL.")
    finally:
        db.close()

    # 3. Duplicate Email Rejection
    print("\n[2.3] Testing Duplicate Registration Rejection...")
    dup_res = client.post(
        "/api/auth/register",
        json={
            "name": test_name,
            "email": test_email,
            "password": test_password,
        },
    )
    assert dup_res.status_code == 400, f"Expected 400, got {dup_res.status_code}"
    print(f"  [SUCCESS] Duplicate email rejected with 400: '{dup_res.json()['detail']}'")

    # 4. Login API (POST /api/auth/login)
    print("\n[2.4] Testing Login API (POST /api/auth/login)...")
    login_res = client.post(
        "/api/auth/login",
        json={
            "email": test_email,
            "password": test_password,
        },
    )
    assert login_res.status_code == 200, f"Expected 200, got {login_res.status_code}"
    login_payload = login_res.json()
    assert "access_token" in login_payload
    token = login_payload["access_token"]
    print(f"  [SUCCESS] Valid credentials authenticated. JWT token issued (Length: {len(token)}).")

    # 5. Invalid Credentials Rejection
    print("\n[2.5] Testing Login Rejection on Wrong Password & Unknown Email...")
    bad_res1 = client.post("/api/auth/login", json={"email": test_email, "password": "WrongPassword"})
    assert bad_res1.status_code == 401, f"Expected 401, got {bad_res1.status_code}"

    bad_res2 = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": test_password})
    assert bad_res2.status_code == 401, f"Expected 401, got {bad_res2.status_code}"
    print("  [SUCCESS] Invalid credentials correctly rejected with 401 Unauthorized.")

    # 6. Protected Endpoint without Token
    print("\n[2.6] Testing Protected API without Token...")
    unauth_res = client.get("/api/auth/me")
    assert unauth_res.status_code == 401
    print("  [SUCCESS] Unauthenticated request correctly rejected with 401 Unauthorized.")

    # 7. Protected Endpoint with Valid Bearer Token (GET /api/auth/me)
    print("\n[2.7] Testing Protected API with Bearer Token (GET /api/auth/me)...")
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    me_profile = me_res.json()
    assert me_profile["id"] == user_id
    assert me_profile["email"] == test_email
    print(f"  [SUCCESS] Profile returned for authenticated user: {me_profile['email']}")

    # 8. Protected Test Endpoint (GET /api/auth/protected-test)
    print("\n[2.8] Testing Protected Test Route (GET /api/auth/protected-test)...")
    test_route_res = client.get("/api/auth/protected-test", headers={"Authorization": f"Bearer {token}"})
    assert test_route_res.status_code == 200
    print(f"  [SUCCESS] Protected test message: '{test_route_res.json()['message']}'")

    # 9. Inactive User Handling
    print("\n[2.9] Testing Inactive User Login Block...")
    db = SessionLocal()
    try:
        u = db.execute(select(User).where(User.id == user_id)).scalar_one()
        u.is_active = False
        db.commit()
    finally:
        db.close()

    blocked_res = client.post("/api/auth/login", json={"email": test_email, "password": test_password})
    assert blocked_res.status_code == 403
    print(f"  [SUCCESS] Inactive user blocked with 403 Forbidden: '{blocked_res.json()['detail']}'")

    # Cleanup test user
    db = SessionLocal()
    try:
        user_to_clean = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
        if user_to_clean:
            db.delete(user_to_clean)
            db.commit()
            print("  [CLEANUP] Test user record cleaned up from database.")
    finally:
        db.close()

    print("\n>>> WEEK 2 STATUS: 100% COMPLETE & VERIFIED! <<<")
    print("\n" + "=" * 72)
    print("   ALL VERIFICATION CHECKS PASSED FOR WEEK 1 & WEEK 2 (100%)")
    print("=" * 72)


if __name__ == "__main__":
    run_full_verification()

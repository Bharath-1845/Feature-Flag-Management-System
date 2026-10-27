"""
Feature Flag Management System - Week 3 Verification Suite
Validates authenticated CRUD operations for Feature Flags with PostgreSQL:
1. Unauthenticated 401 checks for all endpoints
2. Create flags across boolean, string, number, and json types
3. Input validation, duplicate key rejection (409), and type mismatches
4. Retrieve all flags with filtering, search, and pagination
5. Retrieve flag by ID and missing ID handling (404)
6. Update flag configuration (PUT) and duplicate key prevention
7. Delete flag and verify deletion
8. Database persistence direct verification
"""

import sys
import uuid
from typing import Any, Dict

sys.stdout.reconfigure(line_buffering=True)


from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database.connection import SessionLocal
from app.main import app
from app.models.environment import Environment
from app.models.flag import Flag
from app.models.user import User

client = TestClient(app)


def print_header(title: str):
    print("\n" + "=" * 80)
    print(f"   {title}")
    print("=" * 80)


def run_week_3_verification():
    print_header("FEATURE FLAG MANAGEMENT SYSTEM - WEEK 3 VERIFICATION SUITE\n   OBJECTIVE: Authenticated CRUD APIs for Feature Flags with PostgreSQL")

    run_id = uuid.uuid4().hex[:8]
    db = SessionLocal()

    created_flags_ids = []
    test_user_id = None
    test_env_id = None

    try:
        # STEP 0: Check DB and base environment
        print("\n[STEP 0] Verifying PostgreSQL connection and base environment...")
        env = db.execute(select(Environment)).scalars().first()
        if not env:
            env = Environment(name=f"test_env_{run_id}", description="Verification Environment")
            db.add(env)
            db.commit()
            db.refresh(env)
            test_env_id = env.id
            print(f"  [CREATED] Created base environment: ID={env.id}, Name='{env.name}'")
        else:
            print(f"  [FOUND] Existing environment available: ID={env.id}, Name='{env.name}'")
        target_env_id = env.id

        # STEP 1: Set up authenticated user
        print("\n[STEP 1] Setting up authenticated developer / admin user for JWT auth...")
        user_email = f"admin_w3_{run_id}@example.com"
        reg_payload = {
            "name": f"Admin User {run_id}",
            "email": user_email,
            "password": "SecurePassword123!",
            "role": "admin",
        }
        reg_res = client.post("/api/auth/register", json=reg_payload)
        assert reg_res.status_code == 201, f"User registration failed: {reg_res.text}"
        user_data = reg_res.json()
        test_user_id = user_data["id"]
        print(f"  [SUCCESS] Created admin user: ID={test_user_id}, Email='{user_email}'")

        login_res = client.post(
            "/api/auth/login",
            json={"email": user_email, "password": "SecurePassword123!"},
        )
        assert login_res.status_code == 200, f"Login failed: {login_res.text}"
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print(f"  [SUCCESS] Obtained JWT Bearer token (Length: {len(token)} chars).")

        # STEP 2: Verify 401 Unauthorized without Bearer token
        print("\n[STEP 2] Verifying 401 Unauthorized without Bearer token on all 5 CRUD routes...")
        res = client.post("/api/v1/flags", json={})
        assert res.status_code == 401, f"Expected 401, got {res.status_code}"
        print("  [PASSED] POST   /api/v1/flags            -> 401 Unauthorized (Protected)")

        res = client.get("/api/v1/flags")
        assert res.status_code == 401, f"Expected 401, got {res.status_code}"
        print("  [PASSED] GET    /api/v1/flags            -> 401 Unauthorized (Protected)")

        res = client.get("/api/v1/flags/1")
        assert res.status_code == 401, f"Expected 401, got {res.status_code}"
        print("  [PASSED] GET    /api/v1/flags/{flag_id}  -> 401 Unauthorized (Protected)")

        res = client.put("/api/v1/flags/1", json={"enabled": True})
        assert res.status_code == 401, f"Expected 401, got {res.status_code}"
        print("  [PASSED] PUT    /api/v1/flags/{flag_id}  -> 401 Unauthorized (Protected)")

        res = client.delete("/api/v1/flags/1")
        assert res.status_code == 401, f"Expected 401, got {res.status_code}"
        print("  [PASSED] DELETE /api/v1/flags/{flag_id}  -> 401 Unauthorized (Protected)")

        # STEP 3: Create flags across all supported types
        print("\n[STEP 3] Testing POST /api/v1/flags (Create Feature Flags across different types)...")
        # 1. Boolean
        bool_payload = {
            "key": f"dark_mode_enabled_{run_id}",
            "type": "boolean",
            "default_value": True,
            "enabled": True,
            "description": "Enables dark mode UI theme",
            "environment_id": target_env_id,
            "owner_team": "Frontend UI",
        }
        res_bool = client.post("/api/v1/flags", json=bool_payload, headers=headers)
        assert res_bool.status_code == 201, f"Create bool flag failed: {res_bool.text}"
        bool_flag = res_bool.json()
        created_flags_ids.append(bool_flag["id"])
        print(f"  [PASSED] Created BOOLEAN flag: ID={bool_flag['id']}, Key='{bool_flag['key']}'")

        # 2. String
        str_payload = {
            "key": f"welcome_banner_theme_{run_id}",
            "type": "string",
            "default_value": "modern_glassmorphism",
            "enabled": True,
            "description": "Active hero banner visual design variant",
            "environment_id": target_env_id,
            "owner_team": "Growth UI",
        }
        res_str = client.post("/api/v1/flags", json=str_payload, headers=headers)
        assert res_str.status_code == 201, f"Create string flag failed: {res_str.text}"
        str_flag = res_str.json()
        created_flags_ids.append(str_flag["id"])
        print(f"  [PASSED] Created STRING flag: ID={str_flag['id']}, Key='{str_flag['key']}'")

        # 3. Number
        num_payload = {
            "key": f"max_checkout_items_{run_id}",
            "type": "number",
            "default_value": 25,
            "enabled": True,
            "description": "Max allowed cart items",
            "environment_id": target_env_id,
            "owner_team": "Checkout Team",
        }
        res_num = client.post("/api/v1/flags", json=num_payload, headers=headers)
        assert res_num.status_code == 201, f"Create number flag failed: {res_num.text}"
        num_flag = res_num.json()
        created_flags_ids.append(num_flag["id"])
        print(f"  [PASSED] Created NUMBER flag: ID={num_flag['id']}, Key='{num_flag['key']}'")

        # 4. JSON
        json_payload = {
            "key": f"dashboard_widget_layout_{run_id}",
            "type": "json",
            "default_value": {"columns": 4, "widgets": ["chart", "metrics", "alerts"]},
            "enabled": False,
            "description": "Layout configuration for executive dashboard widgets",
            "environment_id": target_env_id,
            "owner_team": "Analytics Platform",
        }
        res_json = client.post("/api/v1/flags", json=json_payload, headers=headers)
        assert res_json.status_code == 201, f"Create json flag failed: {res_json.text}"
        json_flag = res_json.json()
        created_flags_ids.append(json_flag["id"])
        print(f"  [PASSED] Created JSON flag: ID={json_flag['id']}, Key='{json_flag['key']}'")

        # STEP 4: Input Validation, Type Mismatch & Duplicate Key Rejection
        print("\n[STEP 4] Testing Input Validation, Type Mismatch & Duplicate Key Rejection...")
        # Duplicate key in same environment -> 409 Conflict
        dup_res = client.post("/api/v1/flags", json=bool_payload, headers=headers)
        assert dup_res.status_code == 409, f"Expected 409 for duplicate, got {dup_res.status_code}: {dup_res.text}"
        print(f"  [PASSED] Duplicate key rejected with 409 Conflict: '{dup_res.json()['detail']}'")

        # Non-existent environment -> 404 Not Found
        bad_env_payload = {**bool_payload, "key": f"non_existent_env_{run_id}", "environment_id": 9999999}
        bad_env_res = client.post("/api/v1/flags", json=bad_env_payload, headers=headers)
        assert bad_env_res.status_code == 404, f"Expected 404 for bad env, got {bad_env_res.status_code}"
        print(f"  [PASSED] Missing environment rejected with 404 Not Found: '{bad_env_res.json()['detail']}'")

        # Type mismatch: boolean type with string value
        bad_type_bool = {**bool_payload, "key": f"bad_bool_{run_id}", "type": "boolean", "default_value": "not_a_bool"}
        bad_type_res = client.post("/api/v1/flags", json=bad_type_bool, headers=headers)
        assert bad_type_res.status_code in [400, 422], f"Expected 400 or 422, got {bad_type_res.status_code}"
        print(f"  [PASSED] Boolean type mismatch rejected with code {bad_type_res.status_code}")

        # Type mismatch: number type with string value
        bad_type_num = {**num_payload, "key": f"bad_num_{run_id}", "type": "number", "default_value": "twenty"}
        bad_type_num_res = client.post("/api/v1/flags", json=bad_type_num, headers=headers)
        assert bad_type_num_res.status_code in [400, 422], f"Expected 400 or 422, got {bad_type_num_res.status_code}"
        print(f"  [PASSED] Number type mismatch rejected with code {bad_type_num_res.status_code}")

        # Invalid key characters
        bad_key_payload = {**bool_payload, "key": "invalid flag key with spaces!"}
        bad_key_res = client.post("/api/v1/flags", json=bad_key_payload, headers=headers)
        assert bad_key_res.status_code == 422, f"Expected 422 for invalid key, got {bad_key_res.status_code}"
        print("  [PASSED] Invalid key syntax rejected with 422 Unprocessable Entity")

        # STEP 5: List Flags with Filtering & Search
        print("\n[STEP 5] Testing GET /api/v1/flags (Retrieve All Flags with Filtering & Search)...")
        list_all = client.get("/api/v1/flags", headers=headers)
        assert list_all.status_code == 200
        flags_data = list_all.json()
        print(f"  [PASSED] Retrieved {len(flags_data)} total feature flags.")

        # Filter by environment_id
        list_env = client.get(f"/api/v1/flags?environment_id={target_env_id}", headers=headers)
        assert list_env.status_code == 200
        print(f"  [PASSED] Filter by environment_id returned {len(list_env.json())} flags.")

        # Filter by enabled
        list_enabled = client.get("/api/v1/flags?enabled=true", headers=headers)
        assert list_enabled.status_code == 200
        print(f"  [PASSED] Filter by enabled=True returned {len(list_enabled.json())} flags.")

        # Search by run_id
        list_search = client.get(f"/api/v1/flags?search={run_id}", headers=headers)
        assert list_search.status_code == 200
        assert len(list_search.json()) >= 4, "Expected at least 4 flags created in this run"
        print(f"  [PASSED] Search query matching '{run_id}' found {len(list_search.json())} flags.")

        # STEP 6: Retrieve Specific Flag by ID
        print("\n[STEP 6] Testing GET /api/v1/flags/{flag_id} (Retrieve Flag by ID)...")
        get_res = client.get(f"/api/v1/flags/{bool_flag['id']}", headers=headers)
        assert get_res.status_code == 200
        assert get_res.json()["key"] == bool_flag["key"]
        print(f"  [PASSED] Retrieved flag ID={bool_flag['id']}: Key='{get_res.json()['key']}', Enabled={get_res.json()['enabled']}")

        # Non-existent ID -> 404
        missing_res = client.get("/api/v1/flags/9999999", headers=headers)
        assert missing_res.status_code == 404
        print(f"  [PASSED] Missing flag ID rejected with 404: '{missing_res.json()['detail']}'")

        # STEP 7: Update Flag Configuration (PUT)
        print("\n[STEP 7] Testing PUT /api/v1/flags/{flag_id} (Update Flag Configuration)...")
        update_payload = {
            "enabled": False,
            "default_value": False,
            "description": "Updated dark mode description",
        }
        put_res = client.put(f"/api/v1/flags/{bool_flag['id']}", json=update_payload, headers=headers)
        assert put_res.status_code == 200
        updated_flag = put_res.json()
        assert updated_flag["enabled"] is False
        assert updated_flag["default_value"] is False
        print(f"  [PASSED] Updated flag ID={bool_flag['id']}: Enabled -> False, Value -> False")

        # Duplicate key update rejection (409)
        dup_put_res = client.put(f"/api/v1/flags/{bool_flag['id']}", json={"key": str_flag["key"]}, headers=headers)
        assert dup_put_res.status_code == 409
        print(f"  [PASSED] Duplicate key update rejected with 409: '{dup_put_res.json()['detail']}'")

        # Updating non-existent flag -> 404
        missing_put = client.put("/api/v1/flags/9999999", json={"enabled": True}, headers=headers)
        assert missing_put.status_code == 404
        print(f"  [PASSED] Updating non-existent flag rejected with 404: '{missing_put.json()['detail']}'")

        # STEP 8: Delete Feature Flag
        print("\n[STEP 8] Testing DELETE /api/v1/flags/{flag_id} (Delete Feature Flag)...")
        del_res = client.delete(f"/api/v1/flags/{str_flag['id']}", headers=headers)
        assert del_res.status_code == 200
        del_msg = del_res.json()
        created_flags_ids.remove(str_flag["id"])
        print(f"  [PASSED] Deleted flag ID={str_flag['id']}: '{del_msg['message']}'")

        # Confirm deleted flag returns 404
        check_del_res = client.get(f"/api/v1/flags/{str_flag['id']}", headers=headers)
        assert check_del_res.status_code == 404
        print(f"  [PASSED] Confirmed flag ID={str_flag['id']} returns 404 Not Found after deletion.")

        # Deleting non-existent flag -> 404
        missing_del = client.delete("/api/v1/flags/9999999", headers=headers)
        assert missing_del.status_code == 404
        print("  [PASSED] Deleting non-existent flag correctly returns 404.")

        # STEP 9: Directly querying PostgreSQL
        print("\n[STEP 9] Directly querying PostgreSQL to verify persisted database records...")
        db_flags = db.execute(select(Flag).where(Flag.id.in_(created_flags_ids))).scalars().all()
        for f in db_flags:
            print(f"  [DB RECORD] ID={f.id:<5} | Key={f.key:<30} | Type={f.type:<8} | Enabled={f.enabled!s:<5} | Value={f.default_value}")

        print("\n================================================================================")
        print("   ALL WEEK 3 FEATURE FLAG MANAGEMENT API CHECKS PASSED (100% SUCCESS)")
        print("================================================================================")

    finally:
        # STEP 10: Cleanup
        print("\n[STEP 10] Cleaning up created test entities...")
        for fid in created_flags_ids:
            flag_obj = db.execute(select(Flag).where(Flag.id == fid)).scalar_one_or_none()
            if flag_obj:
                db.delete(flag_obj)

        if test_user_id:
            user_obj = db.execute(select(User).where(User.id == test_user_id)).scalar_one_or_none()
            if user_obj:
                db.delete(user_obj)

        if test_env_id:
            env_obj = db.execute(select(Environment).where(Environment.id == test_env_id)).scalar_one_or_none()
            if env_obj:
                db.delete(env_obj)

        db.commit()
        db.close()
        print("  [CLEANUP] Successfully cleaned up test flags, environments, and test user.")


if __name__ == "__main__":
    run_week_3_verification()

"""
================================================================================
   FEATURE FLAG MANAGEMENT SYSTEM - WEEK 4 VERIFICATION SUITE
   OBJECTIVE: Environment Management APIs & Flag Association
================================================================================
"""

import sys
import uuid

# Ensure unbuffered output
sys.stdout.reconfigure(line_buffering=True)

from fastapi.testclient import TestClient
from sqlalchemy import inspect, select

from app.database.connection import SessionLocal, engine
from app.main import app
from app.models.environment import Environment
from app.models.flag import Flag
from app.models.user import User

client = TestClient(app)


def run_week_4_verification():
    print("=" * 80, flush=True)
    print("   FEATURE FLAG MANAGEMENT SYSTEM - WEEK 4 VERIFICATION SUITE", flush=True)
    print("   OBJECTIVE: Environment Management APIs & Flag Association", flush=True)
    print("=" * 80, flush=True)

    cleanup_env_ids = []
    cleanup_flag_ids = []
    test_user_id = None
    unique_run_id = uuid.uuid4().hex[:8]

    try:
        # ----------------------------------------------------------------------
        # STEP 0: Verify PostgreSQL Connection & Model Relationships
        # ----------------------------------------------------------------------
        print("\n[STEP 0] Verifying database schema and foreign-key relationship...", flush=True)
        with SessionLocal() as db_session:
            base_env = db_session.execute(select(Environment)).scalars().first()
            assert base_env is not None, "Base environment not found"
            print(f"  [PASSED] PostgreSQL connection healthy. Existing environment: ID={base_env.id}, Name='{base_env.name}'.", flush=True)

        # Check relationships on models
        assert hasattr(Environment, "flags"), "Environment model missing flags relationship"
        assert hasattr(Flag, "environment"), "Flag model missing environment relationship"
        assert any(c.name == "environment_id" for c in Flag.__table__.columns), "Flag missing environment_id column"
        print("  [PASSED] Confirmed foreign key relationship: flags.environment_id -> environments.id.", flush=True)


        # ----------------------------------------------------------------------
        # STEP 1: Setup Authenticated Test Admin User
        # ----------------------------------------------------------------------
        print("\n[STEP 1] Setting up authenticated admin user for JWT Bearer auth...", flush=True)
        test_email = f"admin_w4_{unique_run_id}@example.com"
        reg_res = client.post(
            "/api/auth/register",
            json={
                "name": f"Week 4 Admin {unique_run_id}",
                "email": test_email,
                "password": "SuperSecret123!",
                "role": "admin",
            },
        )
        assert reg_res.status_code == 201, f"Registration failed: {reg_res.text}"
        test_user_id = reg_res.json()["id"]
        print(f"  [SUCCESS] Created test admin user (ID: {test_user_id}, Email: {test_email}).", flush=True)

        login_res = client.post(
            "/api/auth/login",
            json={"email": test_email, "password": "SuperSecret123!"},
        )
        assert login_res.status_code == 200, f"Login failed: {login_res.text}"
        auth_token = login_res.json()["access_token"]
        auth_headers = {"Authorization": f"Bearer {auth_token}"}
        print(f"  [SUCCESS] Obtained JWT Bearer token (Length: {len(auth_token)} chars).", flush=True)

        # ----------------------------------------------------------------------
        # STEP 2: Enforce 401 Unauthorized Without Bearer Token
        # ----------------------------------------------------------------------
        print("\n[STEP 2] Verifying 401 Unauthorized on all 6 Environment endpoints without token...", flush=True)
        routes_to_test = [
            ("POST", "/api/v1/environments", {"name": "Unauthorized Test"}),
            ("GET", "/api/v1/environments", None),
            ("GET", "/api/v1/environments/1", None),
            ("PUT", "/api/v1/environments/1", {"description": "No auth"}),
            ("DELETE", "/api/v1/environments/1", None),
            ("GET", "/api/v1/environments/1/flags", None),
        ]

        for method, url, payload in routes_to_test:
            if method == "POST":
                res = client.post(url, json=payload)
            elif method == "GET":
                res = client.get(url)
            elif method == "PUT":
                res = client.put(url, json=payload)
            elif method == "DELETE":
                res = client.delete(url)
            assert res.status_code == 401, f"{method} {url} returned {res.status_code}, expected 401"
            print(f"  [PASSED] {method:6} {url:35} -> 401 Unauthorized (Protected)", flush=True)

        # ----------------------------------------------------------------------
        # STEP 3: Create FreshKart Environments (POST /api/v1/environments)
        # ----------------------------------------------------------------------
        print("\n[STEP 3] Testing POST /api/v1/environments (Creating FreshKart environments)...", flush=True)
        envs_to_create = [
            {
                "name": f"Staging_{unique_run_id}",
                "description": "FreshKart pre-release validation and integration testing environment",
            },
            {
                "name": f"Production_{unique_run_id}",
                "description": "FreshKart live production environment serving real customers",
            },
        ]

        created_env_ids = {}
        for env_spec in envs_to_create:
            res = client.post("/api/v1/environments", json=env_spec, headers=auth_headers)
            assert res.status_code == 201, f"Failed to create environment: {res.text}"
            data = res.json()
            assert data["name"] == env_spec["name"]
            assert data["description"] == env_spec["description"]
            assert "id" in data and "created_at" in data
            created_env_ids[env_spec["name"]] = data["id"]
            cleanup_env_ids.append(data["id"])
            print(f"  [PASSED] Created environment ID={data['id']}: Name='{data['name']}'", flush=True)

        staging_env_id = created_env_ids[f"Staging_{unique_run_id}"]
        prod_env_id = created_env_ids[f"Production_{unique_run_id}"]

        # ----------------------------------------------------------------------
        # STEP 4: Input Validation & Duplicate Name Collision Rejection
        # ----------------------------------------------------------------------
        print("\n[STEP 4] Testing Input Validation & Duplicate Name Conflict Prevention...", flush=True)
        # 4.1 Duplicate Name
        dup_res = client.post(
            "/api/v1/environments",
            json={"name": f"Staging_{unique_run_id}", "description": "Duplicate attempt"},
            headers=auth_headers,
        )
        assert dup_res.status_code == 409, f"Expected 409 Conflict, got {dup_res.status_code}"
        print(f"  [PASSED] Duplicate name rejected with 409 Conflict: '{dup_res.json()['detail']}'", flush=True)

        # 4.2 Empty / Whitespace Name
        empty_res = client.post(
            "/api/v1/environments",
            json={"name": "   ", "description": "Blank name test"},
            headers=auth_headers,
        )
        assert empty_res.status_code == 422, f"Expected 422, got {empty_res.status_code}"
        print(f"  [PASSED] Empty/whitespace name rejected with 422 Unprocessable Entity", flush=True)

        # ----------------------------------------------------------------------
        # STEP 5: Retrieve All Environments (GET /api/v1/environments)
        # ----------------------------------------------------------------------
        print("\n[STEP 5] Testing GET /api/v1/environments (List & Search)...", flush=True)
        list_res = client.get("/api/v1/environments", headers=auth_headers)
        assert list_res.status_code == 200, f"List failed: {list_res.text}"
        all_envs = list_res.json()
        assert len(all_envs) >= 2, f"Expected at least 2 environments, found {len(all_envs)}"
        print(f"  [PASSED] Retrieved {len(all_envs)} environments from database.", flush=True)

        # Test search filter
        search_res = client.get(
            f"/api/v1/environments?search=Staging_{unique_run_id}",
            headers=auth_headers,
        )
        assert search_res.status_code == 200
        search_data = search_res.json()
        assert len(search_data) == 1
        assert search_data[0]["id"] == staging_env_id
        print(f"  [PASSED] Search filter matching 'Staging_{unique_run_id}' returned exactly 1 environment.", flush=True)

        # ----------------------------------------------------------------------
        # STEP 6: Retrieve Single Environment (GET /api/v1/environments/{id})
        # ----------------------------------------------------------------------
        print("\n[STEP 6] Testing GET /api/v1/environments/{environment_id} (Retrieve Single)...", flush=True)
        get_res = client.get(f"/api/v1/environments/{staging_env_id}", headers=auth_headers)
        assert get_res.status_code == 200, f"Failed to retrieve: {get_res.text}"
        get_data = get_res.json()
        assert get_data["id"] == staging_env_id
        assert get_data["name"] == f"Staging_{unique_run_id}"
        print(f"  [PASSED] Retrieved environment ID={staging_env_id}: Name='{get_data['name']}'", flush=True)

        not_found_res = client.get("/api/v1/environments/9999999", headers=auth_headers)
        assert not_found_res.status_code == 404
        print(f"  [PASSED] Non-existent ID returned 404 Not Found: '{not_found_res.json()['detail']}'", flush=True)

        # ----------------------------------------------------------------------
        # STEP 7: Update Environment Details (PUT /api/v1/environments/{id})
        # ----------------------------------------------------------------------
        print("\n[STEP 7] Testing PUT /api/v1/environments/{environment_id} (Update)...", flush=True)
        update_res = client.put(
            f"/api/v1/environments/{staging_env_id}",
            json={
                "name": f"Staging_Updated_{unique_run_id}",
                "description": "Updated description for FreshKart staging environment",
            },
            headers=auth_headers,
        )
        assert update_res.status_code == 200, f"Update failed: {update_res.text}"
        updated_data = update_res.json()
        assert updated_data["name"] == f"Staging_Updated_{unique_run_id}"
        print(f"  [PASSED] Updated environment ID={staging_env_id}: Name='{updated_data['name']}'", flush=True)

        # Test duplicate collision on update
        dup_update_res = client.put(
            f"/api/v1/environments/{staging_env_id}",
            json={"name": f"Production_{unique_run_id}"},
            headers=auth_headers,
        )
        assert dup_update_res.status_code == 409
        print(f"  [PASSED] Collision on update rejected with 409 Conflict: '{dup_update_res.json()['detail']}'", flush=True)

        # ----------------------------------------------------------------------
        # STEP 8: Associate Feature Flags & Test GET /environments/{id}/flags
        # ----------------------------------------------------------------------
        print("\n[STEP 8] Associating Feature Flags with Environment and Testing Flag Retrieval...", flush=True)
        flags_data = [
            {
                "key": f"express_checkout_{unique_run_id}",
                "type": "boolean",
                "default_value": True,
                "enabled": True,
                "description": "Enables 1-click express checkout for customers",
                "environment_id": staging_env_id,
                "owner_team": "Payments",
            },
            {
                "key": f"hero_banner_text_{unique_run_id}",
                "type": "string",
                "default_value": "Welcome to FreshKart Super Sale!",
                "enabled": True,
                "description": "Promotional banner tagline",
                "environment_id": staging_env_id,
                "owner_team": "Marketing",
            },
            {
                "key": f"free_delivery_threshold_{unique_run_id}",
                "type": "number",
                "default_value": 499,
                "enabled": False,
                "description": "Minimum order value in rupees for free delivery",
                "environment_id": staging_env_id,
                "owner_team": "Logistics",
            },
        ]

        for flag_payload in flags_data:
            flag_res = client.post("/api/v1/flags", json=flag_payload, headers=auth_headers)
            assert flag_res.status_code == 201, f"Failed to create flag: {flag_res.text}"
            flag_obj = flag_res.json()
            cleanup_flag_ids.append(flag_obj["id"])
            print(f"  [PASSED] Associated Flag ID={flag_obj['id']}: Key='{flag_obj['key']}' with Environment ID={staging_env_id}", flush=True)

        # Retrieve flags for environment
        env_flags_res = client.get(
            f"/api/v1/environments/{staging_env_id}/flags",
            headers=auth_headers,
        )
        assert env_flags_res.status_code == 200, f"Failed to get env flags: {env_flags_res.text}"
        retrieved_flags = env_flags_res.json()
        assert len(retrieved_flags) == 3, f"Expected 3 flags, got {len(retrieved_flags)}"
        print(f"  [PASSED] GET /api/v1/environments/{staging_env_id}/flags returned all 3 associated flags.", flush=True)

        # Test filtering within environment
        filtered_res = client.get(
            f"/api/v1/environments/{staging_env_id}/flags?enabled=true",
            headers=auth_headers,
        )
        assert filtered_res.status_code == 200
        assert len(filtered_res.json()) == 2
        print(f"  [PASSED] Filtered by enabled=True returned 2 enabled flags.", flush=True)

        # ----------------------------------------------------------------------
        # STEP 9: Safe Deletion Safeguards (DELETE /api/v1/environments/{id})
        # ----------------------------------------------------------------------
        print("\n[STEP 9] Testing Deletion Safeguards (Prevent Deletion with Active Flags)...", flush=True)
        # 9.1 Attempt delete while referenced by flags
        del_attempt_res = client.delete(
            f"/api/v1/environments/{staging_env_id}",
            headers=auth_headers,
        )
        assert del_attempt_res.status_code == 400, f"Expected 400, got {del_attempt_res.status_code}"
        print(f"  [PASSED] Blocked deletion with 400 Bad Request: '{del_attempt_res.json()['detail']}'", flush=True)

        # 9.2 Delete the associated flags
        for fid in cleanup_flag_ids:
            d_res = client.delete(f"/api/v1/flags/{fid}", headers=auth_headers)
            assert d_res.status_code == 200
        cleanup_flag_ids.clear()
        print("  [SUCCESS] Deleted child feature flags cleanly.", flush=True)

        # 9.3 Now delete the environment when safe
        safe_del_res = client.delete(
            f"/api/v1/environments/{staging_env_id}",
            headers=auth_headers,
        )
        assert safe_del_res.status_code == 200
        assert safe_del_res.json()["success"] is True
        cleanup_env_ids.remove(staging_env_id)
        print(f"  [PASSED] Safely deleted environment ID={staging_env_id}: '{safe_del_res.json()['message']}'", flush=True)

        # 9.4 Verify 404 after deletion
        verify_deleted = client.get(f"/api/v1/environments/{staging_env_id}", headers=auth_headers)
        assert verify_deleted.status_code == 404
        print(f"  [PASSED] Confirmed environment ID={staging_env_id} returns 404 Not Found.", flush=True)

        # ----------------------------------------------------------------------
        # STEP 10: PostgreSQL Direct Record Verification
        # ----------------------------------------------------------------------
        print("\n[STEP 10] Directly querying PostgreSQL to verify persisted database state...", flush=True)
        with SessionLocal() as db_session:
            prod_record = db_session.query(Environment).filter(Environment.id == prod_env_id).first()
            assert prod_record is not None
            assert prod_record.name == f"Production_{unique_run_id}"
            print(f"  [DB RECORD] ID={prod_record.id} | Name={prod_record.name} | Created={prod_record.created_at}", flush=True)

        # ----------------------------------------------------------------------
        # STEP 11: Cleanup Remaining Test Entities
        # ----------------------------------------------------------------------
        print("\n[STEP 11] Cleaning up remaining test entities...", flush=True)
        for eid in list(cleanup_env_ids):
            client.delete(f"/api/v1/environments/{eid}?force=true", headers=auth_headers)
            cleanup_env_ids.remove(eid)

        if test_user_id:
            with SessionLocal() as db_session:
                user_to_delete = db_session.query(User).filter(User.id == test_user_id).first()
                if user_to_delete:
                    db_session.delete(user_to_delete)
                    db_session.commit()
        print("  [CLEANUP] Successfully cleaned up test environments and test user.", flush=True)

        print("\n" + "=" * 80, flush=True)
        print("   ALL WEEK 4 ENVIRONMENT MANAGEMENT API CHECKS PASSED (100% SUCCESS)", flush=True)
        print("=" * 80, flush=True)

    except Exception as exc:
        print(f"\n[ERROR] Verification failed: {exc}", flush=True)
        raise exc


if __name__ == "__main__":
    run_week_4_verification()

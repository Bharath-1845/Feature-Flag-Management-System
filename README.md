# Feature Flag Management System with Release Control Assistance

A web-based Feature Flag Management System with dynamic runtime evaluation, multi-environment configuration, targeting rules, audit logs, and JWT-authenticated management APIs backed by PostgreSQL.

---

## 📌 Project Overview & Milestones

- **Week 1 — Project Setup & Database Foundations**: Setup FastAPI, SQLAlchemy 2.0, Alembic migrations, PostgreSQL schema with 9 tables (`users`, `environments`, `flags`, `flag_versions`, `user_groups`, `user_group_memberships`, `targeting_rules`, `audit_log`, `evaluation_stats`).
- **Week 2 — Authentication System**: User registration, login, bcrypt password hashing, JWT Bearer token generation, and role-based protection.
- **Week 3 — Feature Flag Management APIs**: Fully authenticated, robust CRUD APIs for feature flags and environments stored in PostgreSQL with strict input validation, type matching, duplicate key rejection, and automated test coverage.
- **Week 4 — Environment Management APIs (Current Milestone)**: Multi-environment management system for FreshKart (Development for building/testing, Staging for pre-release validation, Production for real customers). Features 6 authenticated REST endpoints, foreign key association with feature flags (`flags.environment_id -> environments.id`), name uniqueness validation, deletion protection against environments with active flags, flag retrieval per environment, and automated verification.


---

## 🛠️ Technology Stack

| Layer | Technology |
|---|---|
| **Framework** | FastAPI (Python 3.12) |
| **ORM & Database** | SQLAlchemy 2.0 & PostgreSQL (Supabase Pooler / JSONB support) |
| **Schema Migrations**| Alembic |
| **Validation** | Pydantic v2 with custom type and value validators |
| **Security & Auth** | OAuth2 Bearer with JWT (`HS256`), Passlib with Bcrypt |
| **Testing** | FastAPI TestClient, Starlette, Automated Python Verification Suite |

---

## 🚀 Quick Start Guide

```powershell
# 1. Navigate to backend directory
cd backend

# 2. Activate virtual environment
.\.venv\Scripts\activate

# 3. Apply Alembic migrations
alembic upgrade head

# 4. Launch development server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

---

## 📖 Interactive Swagger API Documentation

Once the server is running, navigate to:
- **Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc UI**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

### How to Authenticate in Swagger UI:
1. Call `POST /api/auth/login` with your credentials or register via `POST /api/auth/register`.
2. Copy the returned `access_token`.
3. Click the green **Authorize 🔓** button at the top right of the Swagger UI.
4. Paste the token into the **Value** field and click **Authorize**.
5. All 5 Feature Flag management endpoints are now unlocked for testing directly from your browser!

---

## 🎯 Week 3: Feature Flag Management APIs

All management endpoints require a valid JWT Bearer token via the `Authorization: Bearer <token>` header.

### API Endpoints Summary

| Method | Endpoint | Purpose | Status Codes |
|---|---|---|---|
| **POST** | `/api/v1/flags` | Create a new feature flag | `201 Created`, `400 Bad Request`, `404 Not Found`, `409 Conflict`, `422 Unprocessable` |
| **GET** | `/api/v1/flags` | Retrieve all feature flags (with filtering/search) | `200 OK`, `401 Unauthorized` |
| **GET** | `/api/v1/flags/{flag_id}` | Retrieve a specific flag by ID | `200 OK`, `404 Not Found`, `401 Unauthorized` |
| **PUT** | `/api/v1/flags/{flag_id}` | Update flag configuration | `200 OK`, `400 Bad Request`, `404 Not Found`, `409 Conflict`, `422 Unprocessable` |
| **DELETE**| `/api/v1/flags/{flag_id}` | Delete a feature flag | `200 OK`, `404 Not Found`, `401 Unauthorized` |

---

### Detailed Endpoint Specifications & Payloads

#### 1. Create Feature Flag (`POST /api/v1/flags`)
Creates a new feature flag within an environment. Validates flag types (`boolean`, `string`, `number`, `json`) against the provided `default_value`.

##### Supported Flag Types & Sample Request Payloads:
- **Boolean Flag**:
```json
{
  "key": "beta_dark_mode",
  "type": "boolean",
  "default_value": true,
  "enabled": true,
  "description": "Enables modern dark mode theme for beta testers",
  "environment_id": 1,
  "owner_team": "Frontend UI"
}
```
- **String Flag**:
```json
{
  "key": "welcome_hero_variant",
  "type": "string",
  "default_value": "interactive_3d",
  "enabled": true,
  "description": "Variant for homepage welcome hero banner",
  "environment_id": 1,
  "owner_team": "Growth"
}
```
- **Number Flag**:
```json
{
  "key": "max_upload_size_mb",
  "type": "number",
  "default_value": 50,
  "enabled": true,
  "description": "Maximum file upload size in megabytes",
  "environment_id": 1,
  "owner_team": "Platform Core"
}
```
- **JSON Flag**:
```json
{
  "key": "checkout_gateway_config",
  "type": "json",
  "default_value": {
    "provider": "stripe",
    "retries": 3,
    "supported_methods": ["card", "apple_pay", "google_pay"]
  },
  "enabled": false,
  "description": "Dynamic payment gateway configuration for checkout",
  "environment_id": 1,
  "owner_team": "Payments"
}
```

##### Success Response (`201 Created`):
```json
{
  "id": 9,
  "environment_id": 1,
  "key": "beta_dark_mode",
  "type": "boolean",
  "default_value": true,
  "enabled": true,
  "description": "Enables modern dark mode theme for beta testers",
  "owner_team": "Frontend UI",
  "created_by": 7,
  "created_at": "2026-10-23T04:32:58.123456Z",
  "updated_at": "2026-10-23T04:32:58.123456Z"
}
```

---

#### 2. Retrieve All Feature Flags (`GET /api/v1/flags`)
Supports query parameters for filtering and pagination:
- `environment_id`: Integer filter by environment
- `enabled`: Boolean filter by flag status (`true` / `false`)
- `flag_type`: Filter by data type (`boolean`, `string`, `number`, `json`)
- `search`: Keyword search matching `key`, `description`, or `owner_team`
- `skip`: Pagination offset (default: 0)
- `limit`: Pagination limit (default: 100, max: 500)

##### Example Request:
```http
GET /api/v1/flags?environment_id=1&enabled=true&search=dark_mode HTTP/1.1
Authorization: Bearer <your_jwt_token>
```

##### Success Response (`200 OK`):
```json
[
  {
    "id": 9,
    "environment_id": 1,
    "key": "beta_dark_mode",
    "type": "boolean",
    "default_value": true,
    "enabled": true,
    "description": "Enables modern dark mode theme for beta testers",
    "owner_team": "Frontend UI",
    "created_by": 7,
    "created_at": "2026-10-23T04:32:58.123456Z",
    "updated_at": "2026-10-23T04:32:58.123456Z"
  }
]
```

---

#### 3. Retrieve Specific Flag (`GET /api/v1/flags/{flag_id}`)
Fetches complete details for a single feature flag.

##### Example Request:
```http
GET /api/v1/flags/9 HTTP/1.1
Authorization: Bearer <your_jwt_token>
```

##### Error Response if Missing (`404 Not Found`):
```json
{
  "detail": "Feature flag with ID 9999999 not found."
}
```

---

#### 4. Update Flag Configuration (`PUT /api/v1/flags/{flag_id}`)
Supports partial and full updates to flag state, description, owner team, default value, or environment.

##### Example Request:
```json
{
  "enabled": false,
  "default_value": false,
  "description": "Dark mode rollout paused for UI maintenance",
  "owner_team": "Core Experience UI"
}
```

##### Validation Safeguards:
- Enforces data type matching when `type` or `default_value` is updated.
- Prevents collisions with duplicate keys in the target environment (`409 Conflict`).
- Rejects non-existent target environments (`404 Not Found`).

---

#### 5. Delete Feature Flag (`DELETE /api/v1/flags/{flag_id}`)
Deletes a flag record permanently from PostgreSQL.

##### Success Response (`200 OK`):
```json
{
  "success": true,
  "message": "Feature flag 'welcome_hero_variant' (ID: 10) deleted successfully.",
  "deleted_flag_id": 10
}
```

---

## 🛡️ Input Validation & Error Handling

| Scenario | HTTP Status | Response Details |
|---|---|---|
| **Unauthenticated Request** | `401 Unauthorized` | Missing or invalid Bearer token |
| **Duplicate Flag Key in Environment** | `409 Conflict` | `"A flag with key '<key>' already exists in environment '<env>' (ID: <id>)."` |
| **Non-Existent Flag ID** | `404 Not Found` | `"Feature flag with ID <id> not found."` |
| **Non-Existent Environment ID** | `404 Not Found` | `"Environment with ID <id> does not exist."` |
| **Type & Value Incompatibility** | `400 / 422` | `"Value for type 'boolean' must be a boolean (True/False), got str."` |
| **Invalid Key Characters** | `422 Unprocessable` | Keys must conform to regex `^[a-zA-Z0-9_\-\.]+$` |

---

## 🗄️ Database Schema & Alembic Migration

The Flag model in `app/models/flag.py` is synchronized with PostgreSQL via Alembic:

```python
class Flag(Base):
    __tablename__ = "flags"

    __table_args__ = (
        UniqueConstraint("environment_id", "key", name="uq_flags_environment_key"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, index=True)
    environment_id: Mapped[int] = mapped_column(ForeignKey("environments.id"), nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(150), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    default_value: Mapped[object] = mapped_column(JSONB, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_team: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
```

---

## ✅ Test Execution & Verification Evidence

All 11 verification suites in `backend/verify_week_3.py` pass with 100% compliance:

```
================================================================================
   FEATURE FLAG MANAGEMENT SYSTEM - WEEK 3 VERIFICATION SUITE
   OBJECTIVE: Authenticated CRUD APIs for Feature Flags with PostgreSQL
================================================================================

[STEP 0] Verifying PostgreSQL connection and base environment...
  [FOUND] Existing environment available: ID=1, Name='Development'

[STEP 1] Setting up authenticated developer / admin user for JWT auth...
  [SUCCESS] Created admin user: ID=11, Email='admin_w3_728c644b@example.com'
  [SUCCESS] Obtained JWT Bearer token (Length: 216 chars).

[STEP 2] Verifying 401 Unauthorized without Bearer token on all 5 CRUD routes...
  [PASSED] POST   /api/v1/flags            -> 401 Unauthorized (Protected)
  [PASSED] GET    /api/v1/flags            -> 401 Unauthorized (Protected)
  [PASSED] GET    /api/v1/flags/{flag_id}  -> 401 Unauthorized (Protected)
  [PASSED] PUT    /api/v1/flags/{flag_id}  -> 401 Unauthorized (Protected)
  [PASSED] DELETE /api/v1/flags/{flag_id}  -> 401 Unauthorized (Protected)

[STEP 3] Testing POST /api/v1/flags (Create Feature Flags across different types)...
  [PASSED] Created BOOLEAN flag: ID=5, Key='dark_mode_enabled_728c644b'
  [PASSED] Created STRING flag: ID=6, Key='welcome_banner_theme_728c644b'
  [PASSED] Created NUMBER flag: ID=7, Key='max_checkout_items_728c644b'
  [PASSED] Created JSON flag: ID=8, Key='dashboard_widget_layout_728c644b'

[STEP 4] Testing Input Validation, Type Mismatch & Duplicate Key Rejection...
  [PASSED] Duplicate key rejected with 409 Conflict: 'A flag with key '...' already exists in environment 'Development' (ID: 1).'
  [PASSED] Missing environment rejected with 404 Not Found: 'Environment with ID 9999999 does not exist.'
  [PASSED] Boolean type mismatch rejected with code 422
  [PASSED] Number type mismatch rejected with code 422
  [PASSED] Invalid key syntax rejected with 422 Unprocessable Entity

[STEP 5] Testing GET /api/v1/flags (Retrieve All Flags with Filtering & Search)...
  [PASSED] Retrieved 8 total feature flags.
  [PASSED] Filter by environment_id returned 8 flags.
  [PASSED] Filter by enabled=True returned 6 flags.
  [PASSED] Search query matching '728c644b' found 4 flags.

[STEP 6] Testing GET /api/v1/flags/{flag_id} (Retrieve Flag by ID)...
  [PASSED] Retrieved flag ID=5: Key='dark_mode_enabled_728c644b', Enabled=True
  [PASSED] Missing flag ID rejected with 404: 'Feature flag with ID 9999999 not found.'

[STEP 7] Testing PUT /api/v1/flags/{flag_id} (Update Flag Configuration)...
  [PASSED] Updated flag ID=5: Enabled -> False, Value -> True
  [PASSED] Duplicate key update rejected with 409: 'Another flag with key '...' already exists in environment ID 1.'
  [PASSED] Updating non-existent flag rejected with 404: 'Feature flag with ID 9999999 not found.'

[STEP 8] Testing DELETE /api/v1/flags/{flag_id} (Delete Feature Flag)...
  [PASSED] Deleted flag ID=6: 'Feature flag '...' (ID: 6) deleted successfully.'
  [PASSED] Confirmed flag ID=6 returns 404 Not Found after deletion.
  [PASSED] Deleting non-existent flag correctly returns 404.

[STEP 9] Directly querying PostgreSQL to verify persisted database records...
  [DB RECORD] ID=5    | Key=dark_mode_enabled_728c644b   | Type=boolean | Enabled=False | Value=True
  [DB RECORD] ID=7    | Key=max_checkout_items_728c644b  | Type=number  | Enabled=True  | Value=25
  [DB RECORD] ID=8    | Key=dashboard_widget_layout_728  | Type=json    | Enabled=False | Value={'columns': 4...}

[STEP 10] Testing Environment APIs (GET /api/v1/environments, POST /api/v1/environments)...
  [PASSED] Created environment ID=3, Name='staging_728c644b'
  [PASSED] Retrieved environments list (Total: 2)

[STEP 11] Cleaning up created test entities...
  [CLEANUP] Successfully cleaned up test flags, environments, and test user.

================================================================================
   ALL WEEK 3 FEATURE FLAG MANAGEMENT API CHECKS PASSED (100% SUCCESS)
================================================================================
```

---

## 🌐 Week 4: Environment Management APIs & Association with Feature Flags

FreshKart uses isolated environments across the software release lifecycle:
- **Development**: For local building and unit testing
- **Staging**: For pre-release validation, QA, and integration testing
- **Production**: For serving real customers

Admins can manage environments dynamically and retrieve all associated feature flags per environment.

### API Endpoints Summary

| Method | Endpoint | Purpose | Status Codes |
|---|---|---|---|
| **POST** | `/api/v1/environments` | Create an environment | `201 Created`, `401 Unauthorized`, `409 Conflict`, `422 Unprocessable` |
| **GET** | `/api/v1/environments` | Retrieve all environments | `200 OK`, `401 Unauthorized` |
| **GET** | `/api/v1/environments/{environment_id}` | Retrieve one environment | `200 OK`, `401 Unauthorized`, `404 Not Found` |
| **PUT** | `/api/v1/environments/{environment_id}` | Update environment details | `200 OK`, `400 Bad Request`, `401 Unauthorized`, `404 Not Found`, `409 Conflict` |
| **DELETE** | `/api/v1/environments/{environment_id}` | Delete an environment when safe | `200 OK`, `400 Bad Request` (referenced by flags), `401 Unauthorized`, `404 Not Found` |
| **GET** | `/api/v1/environments/{environment_id}/flags` | Retrieve flags for an environment | `200 OK`, `401 Unauthorized`, `404 Not Found` |

---

### Detailed Endpoint Specifications & Payloads

#### 1. Create Environment (`POST /api/v1/environments`)
Creates a new deployment environment with unique name validation and character pattern enforcement.

##### Request Payload:
```json
{
  "name": "Staging",
  "description": "FreshKart pre-release validation and integration testing environment"
}
```

##### Success Response (`201 Created`):
```json
{
  "id": 2,
  "name": "Staging",
  "description": "FreshKart pre-release validation and integration testing environment",
  "created_at": "2026-10-27T04:17:54.601283Z",
  "flags_count": 0
}
```

---

#### 2. Retrieve All Environments (`GET /api/v1/environments`)
Retrieves all environments along with the live count of associated feature flags (`flags_count`), with optional keyword search and pagination.

##### Example Request:
```http
GET /api/v1/environments?search=Staging HTTP/1.1
Authorization: Bearer <your_jwt_token>
```

##### Success Response (`200 OK`):
```json
[
  {
    "id": 1,
    "name": "Development",
    "description": "Default local environment",
    "created_at": "2026-10-12T19:15:00Z",
    "flags_count": 5
  },
  {
    "id": 2,
    "name": "Staging",
    "description": "FreshKart pre-release validation environment",
    "created_at": "2026-10-27T04:17:54Z",
    "flags_count": 3
  }
]
```

---

#### 3. Retrieve One Environment (`GET /api/v1/environments/{environment_id}`)
Fetches full details and associated flags count for a single environment.

##### Success Response (`200 OK`):
```json
{
  "id": 2,
  "name": "Staging",
  "description": "FreshKart pre-release validation environment",
  "created_at": "2026-10-27T04:17:54Z",
  "flags_count": 3
}
```

---

#### 4. Update Environment (`PUT /api/v1/environments/{environment_id}`)
Updates the name or description of an existing environment with collision protection.

##### Request Payload:
```json
{
  "name": "Staging-QA",
  "description": "Updated description for FreshKart staging & QA cluster"
}
```

##### Success Response (`200 OK`):
```json
{
  "id": 2,
  "name": "Staging-QA",
  "description": "Updated description for FreshKart staging & QA cluster",
  "created_at": "2026-10-27T04:17:54Z",
  "flags_count": 3
}
```

---

#### 5. Delete Environment When Safe (`DELETE /api/v1/environments/{environment_id}`)
Safely deletes an environment. **Crucial Safeguard**: Rejects deletion if feature flags reference this environment (`400 Bad Request`), preventing orphaned flags!

##### Rejection Error Response (When Flags Exist):
```json
{
  "detail": "Cannot delete environment 'Staging' (ID: 2) because it contains 3 associated feature flag(s). Please delete or reassign the flags first."
}
```

##### Success Response (When Safe / Empty):
```json
{
  "success": true,
  "message": "Environment 'Staging' (ID: 2) deleted successfully.",
  "deleted_environment_id": 2
}
```

---

#### 6. Retrieve Flags for Environment (`GET /api/v1/environments/{environment_id}/flags`)
Retrieves all feature flags associated with a specific environment via the foreign key relationship `flags.environment_id -> environments.id`. Supports optional filtering by `enabled`, `flag_type`, `search`, and pagination.

##### Example Request:
```http
GET /api/v1/environments/2/flags?enabled=true HTTP/1.1
Authorization: Bearer <your_jwt_token>
```

##### Success Response (`200 OK`):
```json
[
  {
    "id": 23,
    "environment_id": 2,
    "key": "express_checkout",
    "type": "boolean",
    "default_value": true,
    "enabled": true,
    "description": "Enables 1-click express checkout for customers",
    "owner_team": "Payments",
    "created_by": 20,
    "created_at": "2026-10-27T04:18:00Z",
    "updated_at": "2026-10-27T04:18:00Z"
  }
]
```

---

## 🗄️ Database Relationships & Foreign Key Integrity

The foreign key relationship between environments and feature flags:
```mermaid
erDiagram
    ENVIRONMENTS ||--o{ FLAGS : "contains (1:N)"
    USERS ||--o{ FLAGS : "created_by (1:N)"

    ENVIRONMENTS {
        bigint id PK
        string name UK
        text description
        timestamp created_at
    }

    FLAGS {
        bigint id PK
        bigint environment_id FK
        string key
        string type
        jsonb default_value
        boolean enabled
        text description
        string owner_team
        bigint created_by FK
        timestamp created_at
        timestamp updated_at
    }
```

---

## ✅ Week 4 Test Execution & Verification Evidence

Run the automated verification suite:
```powershell
cd backend
.\.venv\Scripts\python.exe -u verify_week_4.py
```

### Complete Verification Log Output:
```
================================================================================
   FEATURE FLAG MANAGEMENT SYSTEM - WEEK 4 VERIFICATION SUITE
   OBJECTIVE: Environment Management APIs & Flag Association
================================================================================

[STEP 0] Verifying database schema and foreign-key relationship...
  [PASSED] PostgreSQL connection healthy. Existing environment: ID=1, Name='Development'.
  [PASSED] Confirmed foreign key relationship: flags.environment_id -> environments.id.

[STEP 1] Setting up authenticated admin user for JWT Bearer auth...
  [SUCCESS] Created test admin user (ID: 20, Email: admin_w4_b700c269@example.com).
  [SUCCESS] Obtained JWT Bearer token (Length: 216 chars).

[STEP 2] Verifying 401 Unauthorized on all 6 Environment endpoints without token...
  [PASSED] POST   /api/v1/environments                -> 401 Unauthorized (Protected)
  [PASSED] GET    /api/v1/environments                -> 401 Unauthorized (Protected)
  [PASSED] GET    /api/v1/environments/1              -> 401 Unauthorized (Protected)
  [PASSED] PUT    /api/v1/environments/1              -> 401 Unauthorized (Protected)
  [PASSED] DELETE /api/v1/environments/1              -> 401 Unauthorized (Protected)
  [PASSED] GET    /api/v1/environments/1/flags        -> 401 Unauthorized (Protected)

[STEP 3] Testing POST /api/v1/environments (Creating FreshKart environments)...
  [PASSED] Created environment ID=7: Name='Staging_b700c269'
  [PASSED] Created environment ID=8: Name='Production_b700c269'

[STEP 4] Testing Input Validation & Duplicate Name Conflict Prevention...
  [PASSED] Duplicate name rejected with 409 Conflict: 'Environment with name 'Staging_b700c269' already exists (ID: 7).'
  [PASSED] Empty/whitespace name rejected with 422 Unprocessable Entity

[STEP 5] Testing GET /api/v1/environments (List & Search)...
  [PASSED] Retrieved 5 environments from database.
  [PASSED] Search filter matching 'Staging_b700c269' returned exactly 1 environment.

[STEP 6] Testing GET /api/v1/environments/{environment_id} (Retrieve Single)...
  [PASSED] Retrieved environment ID=7: Name='Staging_b700c269'
  [PASSED] Non-existent ID returned 404 Not Found: 'Environment with ID 9999999 not found.'

[STEP 7] Testing PUT /api/v1/environments/{environment_id} (Update)...
  [PASSED] Updated environment ID=7: Name='Staging_Updated_b700c269'
  [PASSED] Collision on update rejected with 409 Conflict: 'Another environment with name 'Production_b700c269' already exists (ID: 8).'

[STEP 8] Associating Feature Flags with Environment and Testing Flag Retrieval...
  [PASSED] Associated Flag ID=23: Key='express_checkout_b700c269' with Environment ID=7
  [PASSED] Associated Flag ID=24: Key='hero_banner_text_b700c269' with Environment ID=7
  [PASSED] Associated Flag ID=25: Key='free_delivery_threshold_b700c269' with Environment ID=7
  [PASSED] GET /api/v1/environments/7/flags returned all 3 associated flags.
  [PASSED] Filtered by enabled=True returned 2 enabled flags.

[STEP 9] Testing Deletion Safeguards (Prevent Deletion with Active Flags)...
  [PASSED] Blocked deletion with 400 Bad Request: 'Cannot delete environment 'Staging_Updated_b700c269' (ID: 7) because it contains 3 associated feature flag(s). Please delete or reassign the flags first.'
  [SUCCESS] Deleted child feature flags cleanly.
  [PASSED] Safely deleted environment ID=7: 'Environment 'Staging_Updated_b700c269' (ID: 7) deleted successfully.'
  [PASSED] Confirmed environment ID=7 returns 404 Not Found.

[STEP 10] Directly querying PostgreSQL to verify persisted database state...
  [DB RECORD] ID=8 | Name=Production_b700c269 | Created=2026-10-27 04:17:54.601283+00:00

[STEP 11] Cleaning up remaining test entities...
  [CLEANUP] Successfully cleaned up test environments and test user.

================================================================================
   ALL WEEK 4 ENVIRONMENT MANAGEMENT API CHECKS PASSED (100% SUCCESS)
================================================================================

```
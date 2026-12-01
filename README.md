# Feature Flag Management System with Release Control Assistance

A modern, full-stack, enterprise-grade Feature Flag Management System featuring dynamic runtime evaluation, multi-environment configuration, priority-based targeting rules, deterministic percentage rollouts, global kill switches, audit logs, and JWT-authenticated management APIs backed by PostgreSQL and FastAPI with an interactive Vite dashboard.

---

## 📌 Project Overview & Milestones

The system decouples **code deployment** from **feature release**, enabling software engineering teams to safely deploy code to production while dynamically controlling feature exposure, running targeted beta tests, executing gradual rollouts, and activating emergency kill switches without redeployment or service restarts.

### 🚀 Milestone Implementation Status

| Milestone / Phase | Focus Area | Status | Key Features Delivered |
|---|---|:---:|---|
| **Milestone 1 (Week 1)** | **Database Foundations & Schema** | ✅ **Completed** | FastAPI setup, SQLAlchemy 2.0 ORM, Alembic migrations, PostgreSQL schema with 9 core relational tables. |
| **Milestone 2 (Week 2)** | **Authentication & Security** | ✅ **Completed** | OAuth2 password flow, JWT Bearer tokens (`HS256`), Bcrypt password hashing, and role-based route guards. |
| **Milestone 3 (Week 3)** | **Feature Flag CRUD Engine** | ✅ **Completed** | Multi-type flags (`boolean`, `string`, `number`, `json`), strict Pydantic v2 type validation, key collision prevention, and owner metadata. |
| **Milestone 4 (Week 4)** | **Multi-Environment Isolation** | ✅ **Completed** | Environment management (`Development`, `Staging`, `Production`), foreign key binding (`flags.environment_id`), per-environment flag filtering, and deletion safety rails. |
| **Milestone 5 (Current)**| **Targeting, Rollout & Evaluation** | ✅ **Completed** | Priority-ordered targeting rules, user group segmentation, deterministic hashing rollout (0–100%), instant global kill switch, runtime evaluation engine, and interactive frontend dashboard. |

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Backend Framework** | **FastAPI** (Python 3.12) | High-performance asynchronous REST API framework |
| **ORM & Persistence** | **SQLAlchemy 2.0** & **PostgreSQL** | Relational mapping, foreign key constraints, JSONB attribute storage |
| **Schema Migrations** | **Alembic** | Version-controlled database schema migrations |
| **Data Validation** | **Pydantic v2** | Strict schema validation for typed flag values and evaluation payloads |
| **Security & Auth** | **OAuth2 Bearer** + **JWT** + **Passlib (Bcrypt)** | Token-based authentication and secure credential hashing |
| **Frontend UI** | **Vite + Vanilla JS + CSS3 + Three.js** | Fast, responsive single-page management dashboard with 3D accents |
| **Testing & Quality** | **FastAPI TestClient**, **Pytest**, **Playwright** | End-to-end API testing and automated UI verification suites |

---

## 📐 Architecture & Evaluation Pipeline

The runtime evaluation engine processes feature flag requests deterministically in sub-millisecond execution time according to strict precedence rules:

```mermaid
flowchart TD
    A["Incoming Evaluation Request (POST /flags/{id}/evaluate)"] --> B{"Is Global Flag Enabled?"}
    B -- "No (Kill Switch Active)" --> K["Serve Fallback (reason: KILL_SWITCH)"]
    B -- "Yes" --> C{"Matches Active Targeting Rule?"}
    C -- "Rule Matches (User ID, Group, Attribute)" --> R["Serve Rule Variant (reason: TARGETING_RULE)"]
    C -- "No Rule Matched" --> D{"Rollout Percentage > 0%?"}
    D -- "Hash(user_id, flag_key) < rollout_percentage" --> P["Serve Enabled Variant (reason: PERCENTAGE_ROLLOUT)"]
    D -- "Hash >= rollout_percentage" --> F["Serve Fallback (reason: DEFAULT_FALLBACK)"]
```

---

## 🗄️ Database Schema & Relational Model

The relational PostgreSQL schema enforces strict data integrity, foreign key references, and cascade protection across 9 tables:

```mermaid
erDiagram
    ENVIRONMENTS ||--o{ FLAGS : "isolates (1:N)"
    USERS ||--o{ FLAGS : "created_by (1:N)"
    FLAGS ||--o{ TARGETING_RULES : "governed by (1:N)"
    FLAGS ||--o{ FLAG_VERSIONS : "tracks history (1:N)"
    USER_GROUPS ||--o{ USER_GROUP_MEMBERSHIPS : "contains (1:N)"
    USERS ||--o{ USER_GROUP_MEMBERSHIPS : "belongs to (1:N)"
    FLAGS ||--o{ EVALUATION_STATS : "records metrics (1:N)"
    USERS ||--o{ AUDIT_LOG : "audited by (1:N)"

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
        integer rollout_percentage
        text description
        string owner_team
        bigint created_by FK
        timestamp created_at
        timestamp updated_at
    }

    TARGETING_RULES {
        bigint id PK
        bigint flag_id FK
        string rule_type
        jsonb conditions
        jsonb served_value
        integer priority
        boolean is_active
        timestamp created_at
    }

    USER_GROUPS {
        bigint id PK
        string name UK
        text description
        timestamp created_at
    }

    USER_GROUP_MEMBERSHIPS {
        bigint id PK
        bigint group_id FK
        string user_id
        timestamp added_at
    }
```

---

## ⚡ Quick Start & Run Guide

### 1. Backend Setup & Startup

```powershell
# Step 1: Navigate to backend directory
cd backend

# Step 2: Activate virtual environment
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Windows CMD:
.\.venv\Scripts\activate.bat
# Linux / macOS:
source .venv/bin/activate

# Step 3: Synchronize database migrations
# Note: If database was modified on another branch, stamp head first:
alembic stamp head
alembic upgrade head

# Step 4: Start development API server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- **API Base URL**: `http://127.0.0.1:8000`
- **Interactive Swagger Documentation**: `http://127.0.0.1:8000/docs`
- **ReDoc Documentation**: `http://127.0.0.1:8000/redoc`

### 2. Frontend Setup & Startup

Open a second terminal window:

```powershell
# Step 1: Navigate to frontend directory
cd frontend

# Step 2: Install dependencies (first time only)
npm install

# Step 3: Start Vite development server
npm run dev
```
- **Management Dashboard UI**: `http://localhost:5173`

---

## 📖 API Documentation Reference

All management endpoints (except login, register, and runtime evaluation) require authentication via `Authorization: Bearer <access_token>`.

### 1. Authentication APIs (`/api/auth`)

| Method | Endpoint | Description | Status Codes |
|---|---|---|---|
| `POST` | `/api/auth/register` | Register a new administrator or developer user | `201 Created`, `409 Conflict` |
| `POST` | `/api/auth/login` | Authenticate with email/password and obtain JWT token | `200 OK`, `401 Unauthorized` |
| `GET` | `/api/auth/me` | Retrieve current authenticated user profile | `200 OK`, `401 Unauthorized` |

---

### 2. Environment Management APIs (`/api/v1/environments`)

| Method | Endpoint | Description | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/environments` | Create an environment (`Development`, `Staging`, `Production`) | `201 Created`, `409 Conflict` |
| `GET` | `/api/v1/environments` | List all environments with flag counts and search filter | `200 OK` |
| `GET` | `/api/v1/environments/{id}` | Retrieve specific environment details | `200 OK`, `404 Not Found` |
| `PUT` | `/api/v1/environments/{id}` | Update environment name or description | `200 OK`, `409 Conflict` |
| `DELETE` | `/api/v1/environments/{id}` | Safely delete environment (**blocks deletion if flags exist**) | `200 OK`, `400 Bad Request` |
| `GET` | `/api/v1/environments/{id}/flags` | Retrieve all feature flags associated with this environment | `200 OK`, `404 Not Found` |

---

### 3. Feature Flag Management APIs (`/api/v1/flags`)

| Method | Endpoint | Description | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/flags` | Create a new typed flag (`boolean`, `string`, `number`, `json`) | `201 Created`, `400 Bad Request`, `409 Conflict` |
| `GET` | `/api/v1/flags` | List flags with filters (`environment_id`, `enabled`, `type`, `search`) | `200 OK` |
| `GET` | `/api/v1/flags/{id}` | Retrieve flag by ID with complete metadata | `200 OK`, `404 Not Found` |
| `PUT` | `/api/v1/flags/{id}` | Update flag configurations with strict type validation | `200 OK`, `400 Bad Request` |
| `PUT` | `/api/v1/flags/{id}/toggle` | Emergency kill switch or toggle for a feature flag | `200 OK`, `404 Not Found` |
| `PUT` | `/api/v1/flags/{id}/rollout` | Set deterministic percentage rollout allocation (0–100%) | `200 OK`, `422 Unprocessable` |
| `DELETE` | `/api/v1/flags/{id}` | Permanently delete a feature flag | `200 OK`, `404 Not Found` |
| `POST` | `/api/v1/flags/{id}/evaluate` | Runtime evaluation engine for client applications / SDKs | `200 OK`, `404 Not Found` |

---

### 4. Targeting Rules APIs (`/api/v1`)

| Method | Endpoint | Description | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/flags/{flag_id}/rules` | Attach a targeting rule to a flag (user, group, attribute) | `201 Created`, `404 Not Found` |
| `GET` | `/api/v1/flags/{flag_id}/rules` | List all targeting rules for a flag ordered by priority | `200 OK` |
| `GET` | `/api/v1/rules/{rule_id}` | Retrieve targeting rule details | `200 OK`, `404 Not Found` |
| `PUT` | `/api/v1/rules/{rule_id}` | Update rule conditions, served value, priority, or active status | `200 OK`, `400 Bad Request` |
| `DELETE` | `/api/v1/rules/{rule_id}` | Delete a targeting rule | `200 OK`, `404 Not Found` |

---

### 5. User Groups Management APIs (`/api/v1/groups`)

| Method | Endpoint | Description | Status Codes |
|---|---|---|---|
| `POST` | `/api/v1/groups` | Create a user group segment (e.g., `Beta Testers`, `Internal QA`) | `201 Created`, `409 Conflict` |
| `GET` | `/api/v1/groups` | List all user groups with active membership counts | `200 OK` |
| `GET` | `/api/v1/groups/{id}` | Retrieve user group details and member list | `200 OK`, `404 Not Found` |
| `POST` | `/api/v1/groups/{id}/members` | Enroll an end-user identifier into a group segment | `201 Created`, `400 Bad Request` |
| `DELETE` | `/api/v1/groups/{id}/members/{user_id}` | Remove a user from a group segment | `200 OK`, `404 Not Found` |
| `DELETE` | `/api/v1/groups/{id}` | Delete a user group | `200 OK`, `404 Not Found` |

---

## 🎯 Runtime Evaluation Engine Example

### Sample Evaluation Request (`POST /api/v1/flags/{flag_id}/evaluate`)
```json
{
  "user_id": "usr_alpha_9481",
  "environment": "Production",
  "custom_attributes": {
    "country": "IN",
    "subscription_tier": "premium",
    "app_version": "3.4.1"
  }
}
```

### Sample Evaluation Response:
```json
{
  "flag_key": "checkout_v2",
  "enabled": true,
  "value": {
    "variant": "one_click_express",
    "show_wallet": true
  },
  "reason": "TARGETING_RULE",
  "matched_rule_id": 14,
  "evaluation_time_ms": 0.42
}
```

---

## 🛡️ Enterprise Governance & Safeguards

1. **Deterministic User Bucketing**: Uses deterministic hashing (`MD5` / `SHA-256` of `user_id + flag_key`) mapped modulo 100 to guarantee that a user consistently stays in their assigned percentage rollout bucket without requiring sticky database sessions.
2. **Instant Global Kill Switch**: Disables flag evaluation in sub-milliseconds during production emergencies, overriding all targeting rules.
3. **Cascading Deletion Prevention**: Prevents deleting environments that contain active feature flags (`400 Bad Request`), preventing orphaned flags.
4. **Strict Schema Matching**: Flags enforce that the stored variant matches the declared schema (`boolean`, `string`, `number`, `json`) via Pydantic validators.
5. **Auditing**: All flag modifications, state toggles, and rollout percentage shifts are recorded in `audit_log` with user identification and timestamps.

---

## 🧪 Testing & Automated Verification

Run the test suite from the backend directory:
```powershell
cd backend
.\.venv\Scripts\pytest -v
```
All unit, integration, and security checks are designed to run cleanly with isolated database sessions.

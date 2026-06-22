# PRD: Database-Driven Price Checking System for Retail Stores

**Source document:** *Design and Implementation of a Database-Driven Price Checking System for Retail Stores* (undergraduate project report, Chapters 1–3 supplied; Chapters 4–5 not yet written).

**Note on stack translation:** The source doc specifies a PHP + HTML/CSS + MySQL stack (§3.5.1, §3.5.2). This PRD's brief mandates a Python/Streamlit implementation plan. Per instruction, the implementation sections below (§9) translate the source's architecture, functional scope, and data model into Python/Streamlit equivalents while preserving every behavior described in the source doc. This substitution is treated as a **standing assumption** and is not re-flagged at every occurrence below.

---

## 1. Executive Summary

**Problem.** Small and medium retail stores run pricing across disconnected components — physical shelf tags, standalone POS software, and isolated spreadsheets — with no synchronization mechanism. This produces mismatches between shelf-displayed prices and prices charged at the till. *Source: "a fragmented legacy configuration in which physical price tags, standalone POS software, and isolated back-office spreadsheets operate without inter-component communication, producing persistent pricing discrepancies" (§3.6, summarizing §3.1.1).*

**Target users.**
- **Administrator** — manages product/category records, prices, and user accounts; reviews audit logs. *Source: "Use Case Diagram delineated the permitted interactions of the two primary system actors, the Administrator and the Store Staff" (§3.6).*
- **Store Staff** — looks up current prices at point of sale or on the shop floor. *Source: same citation.*

**Goals.**
- Provide real-time, single-source-of-truth price retrieval by product identifier/barcode. *Source: §1.4 "enables efficient real-time product price retrieval, update, and management."*
- Provide administrative product/category management with automated synchronization. *Source: §1.4, Objectives bullet 4 ("implement automated price update and synchronization mechanisms").*
- Provide role-based access control and a price-change audit trail. *Source: §3.6 ("role-based access control, and price modification logging").*

**Non-goals.** (assumption, scoped from §1.6 "Scope of the Study," which limits the system to database schema, admin modules, and a price-lookup interface for SME stores)
- No payment processing / POS transaction completion.
- No multi-store / multi-tenant deployment in v1.
- No supplier/procurement or inventory-quantity management (the source schema tracks price, not stock levels).
- No native mobile barcode-scanner hardware integration in v1 (camera-based barcode entry via browser is in scope as an assumption — see FR-001).

**North Star:** *Every person who looks up a price — staff or system — sees the same, current, correct number, instantly.*

**Success metrics** (industry standard, thresholds are assumptions unless noted):

| # | Metric | Target | Source |
|---|--------|--------|--------|
| 1 | Price lookup response time (p95) | < 1.5s | (industry standard) — operationalizes §3.2.2 "low-latency query response times" |
| 2 | Price discrepancy rate (shelf vs. system) | 0% for Is_Active=true products | Derived from §1.2 problem statement (eliminate shelf/POS mismatch) |
| 3 | System availability during store hours | ≥ 99.5% | (industry standard) — operationalizes §3.2.2 "high system availability" |
| 4 | Audit log completeness (price changes logged) | 100% of writes to Current_Price | Derived from §3.2.1 "price modification logging" + Table 3.3 schema |
| 5 | Staff task success rate, unassisted price lookup | ≥ 95% on first attempt | (industry standard) — operationalizes §3.2.2 "interface usability for non-technical personnel" |

---

## 2. Scope & Out-of-Scope

**In scope** (source: §1.6 Scope of the Study, §3.2.1 Functional Requirements):
- Relational database schema for products, categories, users, and audit logs.
- Real-time price retrieval by product identifier / barcode.
- Administrative CRUD on product and category records.
- User accounts with role-based access control (Administrator, Store Staff).
- Automated propagation of price updates to all read paths (no caching staleness).
- Audit logging of every price modification (old price, new price, user, timestamp).
- A staff-facing lookup interface and an admin-facing management interface.

**Out of scope** (assumption, derived from absence in §1.6 and §3.2.1):
- Payment/transaction processing.
- Inventory quantity / stock-level tracking.
- Supplier management, purchase orders.
- Multi-currency support.
- Native mobile app (web-based interface only, per §3.5.1's browser-accessible rationale).
- Offline-first operation (system assumes networked terminals per §3.5.1).

---

## 3. Users & Use Cases

### 3.1 Personas

| Persona | Role | Capabilities | Constraints |
|---|---|---|---|
| Administrator | Primary | Full CRUD on products, categories, users; views audit log; triggers price updates | Must authenticate; assumed non-technical-to-moderate computer literacy (assumption) |
| Store Staff | Primary | Read-only price lookup by barcode/ID | Must authenticate; assumed low technical literacy — source: §3.2.2 "interface usability for non-technical personnel" |
| System (scheduled/background) | Secondary | Synchronizes price reads across terminals | No UI; service-layer only (assumption) |

### 3.2 Use-case matrix

| Persona | Goal | Frequency | Priority (MoSCoW) |
|---|---|---|---|
| Store Staff | Look up current price by barcode/ID | Very high (per-transaction) | Must |
| Store Staff | Handle "not found" / inactive product gracefully | Medium | Must |
| Administrator | Create/update/deactivate a product | Daily | Must |
| Administrator | Create/update a category | Weekly | Must |
| Administrator | View price-change audit history for a product | Weekly | Should |
| Administrator | Manage staff/admin user accounts | Monthly | Must |
| Administrator | Bulk import/export product list | — | Could (assumption — not in source doc; flagged as nice-to-have) |
| System | Propagate a price change to all terminals immediately | Per price change | Must |

### 3.3 Roles & permissions (CRUD)

| Object | Administrator | Store Staff |
|---|---|---|
| Product | C R U D | R (price lookup only) |
| Category | C R U D | R (implicit, for browsing) |
| User account | C R U D | — |
| Audit log | R (no U/D — immutable) | — |


---

## 4. Functional Requirements (exhaustive)

### FR-001: Real-Time Price Retrieval by Identifier/Barcode

**Description.** Any user can enter or scan a product identifier (barcode) and instantly retrieve the current authoritative price.
**Rationale.** Source: §3.2.1 "real-time price retrieval via unique product identifiers"; Table 3.2 defines `Barcode` as "Optical scan identifier for price retrieval queries."
**Preconditions & dependencies.** PRODUCT_TABLE populated; user authenticated (assumption — source doesn't state lookup requires login, but §3.2.2 implies credential-based security applies system-wide).
**Detailed behavior.**
- States: Idle → Querying → Found / Not Found / Inactive-Product / Error.
- Edge cases: barcode not in system → "Not Found" empty state; product `Is_Active = false` → treated as not purchasable, shown with a distinct "discontinued" state, not the live price (assumption, since Table 3.2 defines `Is_Active` but source doesn't specify lookup behavior for inactive items); duplicate barcode → prevented at write-time by `Unique` constraint (Table 3.2), so not a runtime case; malformed/partial barcode input → validation error before query fires.
- Empty state: no barcode entered yet — show scan/type prompt.
- Error state: DB unreachable — show retry affordance, do not show stale cached price (ties to NFR data-accuracy requirement, §3.2.2).
**Data inputs/outputs.**
- Input: `barcode: str` (matches `VARCHAR(50)`, Table 3.2).
- Output: `{ product_id, product_name, current_price: Decimal(10,2), unit, is_active }`.
**Acceptance criteria.**
1. GIVEN an active product with barcode `"5012345678900"` exists, WHEN staff enters that barcode, THEN the current price is displayed within 1.5s (p95).
2. GIVEN a barcode that does not exist in PRODUCT_TABLE, WHEN it is queried, THEN a "Product not found" message is shown with no price displayed.
3. GIVEN a product where `Is_Active = false`, WHEN its barcode is queried, THEN the system shows a "discontinued / inactive" state instead of `Current_Price`.
4. GIVEN the database connection fails, WHEN a lookup is attempted, THEN the system shows an error state and does not display a previously cached price.
5. GIVEN an admin has just updated `Current_Price` for a product, WHEN any terminal queries that barcode immediately after, THEN the new price (not the old one) is returned.
**Telemetry.** `price_lookup_requested {barcode}`, `price_lookup_result {barcode, status: found|not_found|inactive|error, latency_ms}`.
**Open questions.** Does lookup require staff login, or is it a kiosk-mode unauthenticated screen? (assumption used below: requires login, see §11).

### FR-002: Administrative Product Record Management

**Description.** Administrators create, read, update, and deactivate product records, including price.
**Rationale.** Source: §3.2.1 "administrative product record management"; Table 3.2 PRODUCT_TABLE schema.
**Preconditions & dependencies.** Administrator role; CATEGORY_TABLE record exists for `Category_ID` assignment.
**Detailed behavior.**
- States: List → Create/Edit form → Save (success/validation error) → Confirmation.
- Edge cases: duplicate barcode on create/edit → rejected with inline error (enforces `Unique` constraint); negative or zero price → rejected; deactivating a product sets `Is_Active=false` rather than hard delete (assumption, to preserve audit log referential integrity per Table 3.3's FK to `Product_ID`).
- Empty state: no products yet → prompt to add first product.
**Data inputs/outputs.** Per Table 3.2: `Product_ID (PK, system-generated)`, `Category_ID (FK)`, `Barcode (unique, not null, ≤50 chars)`, `Product_Name (not null, ≤150 chars)`, `Current_Price (decimal 10,2, not null, > 0)`, `Unit (nullable, ≤30 chars)`, `Is_Active (bool, not null, default true — assumption)`.
**Acceptance criteria.**
1. GIVEN valid product data, WHEN an admin submits the create form, THEN a new PRODUCT_TABLE row is persisted and a success confirmation is shown.
2. GIVEN a barcode that already exists, WHEN an admin tries to save a new product with it, THEN the save is rejected with a "barcode already in use" error.
3. GIVEN an admin changes `Current_Price` on an existing product, WHEN the save succeeds, THEN a corresponding AUDIT_LOG_TABLE row is created (see FR-005) in the same transaction.
4. GIVEN an admin sets `Is_Active = false`, WHEN the product is queried via FR-001, THEN it returns the inactive state, not its price.
5. GIVEN a price of `0` or a negative value is submitted, WHEN the form is saved, THEN the save is rejected with a validation error.
**Telemetry.** `product_created {product_id}`, `product_updated {product_id, fields_changed}`, `product_deactivated {product_id}`.

### FR-003: Category Management

**Description.** Administrators create and manage product categories.
**Rationale.** Source: Table 3.2 references `Category_ID` as FK to "CATEGORY_TABLE," and the ER Diagram (Figure 3.6) defines CATEGORY as one of four core entities (§3.6 "PRODUCT, CATEGORY, USER, and AUDIT_LOG"). Exact CATEGORY_TABLE schema is **not given** in the source — fields below are an **assumption**.
**Detailed behavior.** States: List → Create/Edit → Save. Edge case: cannot delete a category with assigned products (referential integrity) — must reassign or block deletion (assumption).
**Data inputs/outputs (assumption).** `Category_ID (PK)`, `Category_Name (not null, unique, ≤100 chars)`, `Description (nullable)`.
**Acceptance criteria.**
1. GIVEN a unique category name, WHEN an admin creates it, THEN it becomes selectable on the product form.
2. GIVEN a category has 1+ products assigned, WHEN an admin attempts to delete it, THEN deletion is blocked with an explanatory message.
3. GIVEN a duplicate category name, WHEN submitted, THEN the save is rejected.
**Telemetry.** `category_created {category_id}`, `category_deletion_blocked {category_id, product_count}`.

### FR-004: Role-Based Access Control

**Description.** The system restricts functionality by role (Administrator vs. Store Staff).
**Rationale.** Source: §3.2.1 "role-based access control"; §3.6 confirms two actor types with "respective functional privileges."
**Detailed behavior.** States: Login → Role resolved → Route to permitted screens only. Edge cases: staff account attempting to reach an admin URL directly → blocked, redirected with "insufficient permissions"; expired/invalid session → forced re-login; account locked/disabled by admin → login rejected (assumption).
**Data inputs/outputs (assumption — USER_TABLE not detailed in source).** `User_ID (PK)`, `Username (unique, not null)`, `Password_Hash (not null)`, `Role (enum: admin, staff, not null)`, `Is_Active (bool, not null)`.
**Acceptance criteria.**
1. GIVEN a Store Staff login, WHEN they navigate to the admin product-management URL, THEN access is denied.
2. GIVEN an Administrator login, WHEN they access any screen, THEN all admin and staff functionality is available.
3. GIVEN three consecutive failed login attempts (assumption, industry standard), WHEN the fourth attempt is made, THEN the account is temporarily locked.
4. GIVEN a disabled user account, WHEN login is attempted, THEN access is denied with a generic "invalid credentials" message (no account-status leak — security best practice).
**Telemetry.** `login_success {user_id, role}`, `login_failed {username}`, `permission_denied {user_id, attempted_route}`.

### FR-005: Price Modification Audit Logging

**Description.** Every change to `Current_Price` is recorded immutably with old value, new value, actor, and timestamp.
**Rationale.** Source: §3.2.1 "price modification logging"; Table 3.3 AUDIT_LOG_TABLE schema explicitly; §3.3.4 Activity Diagram "incorporating input validation, database commit, and automated audit log generation."
**Detailed behavior.** Triggered automatically and atomically whenever `Current_Price` changes via FR-002; not user-editable or deletable (immutability per Table 3.3 having no update/delete path defined).
**Data inputs/outputs.** Per Table 3.3: `Log_ID (PK)`, `Product_ID (FK)`, `User_ID (FK)`, `Old_Price (decimal 10,2, not null)`, `New_Price (decimal 10,2, not null)`, `Timestamp (datetime, not null)`.
**Acceptance criteria.**
1. GIVEN an admin changes a product's price from 10.00 to 12.00, WHEN the save commits, THEN an AUDIT_LOG_TABLE row with `Old_Price=10.00, New_Price=12.00` is created in the same transaction.
2. GIVEN the price-update transaction fails partway, WHEN it rolls back, THEN no orphaned audit log row is created (atomicity).
3. GIVEN an admin views a product's history, WHEN the audit log loads, THEN entries are shown in reverse chronological order with the responsible user identified.
4. GIVEN an audit log entry exists, WHEN any user (including admin) attempts to edit or delete it via the UI, THEN no such control is exposed (immutability by design).
**Telemetry.** `audit_log_created {log_id, product_id, user_id}`.

### FR-006: Automated Data Synchronization

**Description.** Price changes are visible from every terminal/session immediately after commit — no manual refresh or stale cache propagation.
**Rationale.** Source: Objectives bullet 4, §1.4 "implement automated price update and synchronization mechanisms"; §3.6 "automated data synchronisation."
**Detailed behavior.** Single authoritative database (§3.6 "a single authoritative relational database governs all price retrieval and update operations across connected terminals"); no client-side caching of price values beyond the lifetime of a single query (assumption — to guarantee freshness, ties to FR-001 AC5).
**Acceptance criteria.**
1. GIVEN two terminals are open on the same product, WHEN admin updates its price from one terminal, THEN the other terminal returns the new price on its next lookup (no manual cache-bust needed).
2. GIVEN a cache layer is introduced for performance (see §9), WHEN a price changes, THEN the cache entry for that product is invalidated synchronously with the write.
**Telemetry.** `cache_invalidated {product_id}` (only if caching implemented, see §9.5).


---

## 5. Information Architecture & Navigation

**Sitemap of Streamlit pages.**

```
/                       → Login page (unauthenticated landing)
/lookup                 → Price Lookup (Store Staff home; also accessible to Admin)
/admin                  → Admin Dashboard (role-gated)
/admin/products         → Product list (table, search, filter by category/active)
/admin/products/new     → Create product (dialog/modal)
/admin/products/{id}    → Edit product (dialog/modal) + "Price History" tab (FR-005)
/admin/categories       → Category list + create/edit
/admin/users            → User account management (admin-only)
/admin/audit-log        → Global audit log view (filterable by product, user, date)
```

**Navigation rules.**
- Unauthenticated users are routed only to `/` (login). (industry standard)
- Store Staff are routed to `/lookup` post-login and cannot reach `/admin/*` (FR-004 AC1); any direct URL entry to an admin route is intercepted server-side, not just hidden in the UI.
- Administrators land on `/admin` and can also reach `/lookup`.
- "Back" within Streamlit is handled via `st.session_state`-tracked view stack, since Streamlit has no native browser history per page (industry standard / Streamlit constraint).
- Modals (create/edit product, create/edit category) are implemented as `st.dialog` overlays, not separate routes, to avoid losing list-page scroll/filter state.

---

## 6. UX & Content Specifications

| Screen | Purpose | Primary actions | Components | Layout | Pagination/virtualization |
|---|---|---|---|---|---|
| Login | Authenticate user | Submit username/password | Form, error banner | Centered single-column card | N/A |
| Price Lookup | Find current price fast | Enter/scan barcode, view result | Search input, result card, recent-lookups list | Single column, large input, result prominent | Recent lookups capped at 10 (assumption) |
| Product List | Browse/manage products | Search, filter, create, edit, deactivate | Data table, filter chips, "New Product" button | Full-width table w/ sticky header | Server-side pagination, 25 rows/page (industry standard) |
| Product Create/Edit | Add or modify a product | Fill form, save, cancel | Form fields, category dropdown, save/cancel buttons | Modal dialog | N/A |
| Price History (tab on Edit) | Show audit trail for one product | Scroll history | Read-only table | Embedded table in dialog | Paginated 20 rows/page |
| Category List | Manage categories | Create, edit, delete (if unassigned) | Data table | Full-width table | Client-side, typically <100 rows |
| User Management | Manage accounts | Create, edit role, disable | Data table, role badge | Full-width table | Server-side pagination |
| Audit Log (global) | Compliance/oversight view | Filter by product/user/date | Filterable table | Full-width table w/ filter bar | Server-side pagination, default last 30 days |

**Content guidelines.**
- Empty states: plain language, action-oriented ("No products yet — add your first product to get started").
- Loading states: `st.spinner` for queries <2s; `st.status` with step text for anything longer (e.g., bulk import, if built).
- Error copy: never expose raw DB errors to end users; map to plain language (e.g., "We couldn't save this product. Please check the barcode isn't already in use.").

**Accessibility (WCAG 2.1 AA checklist — industry standard, Streamlit-constrained):**
- [ ] All interactive elements reachable via Tab in logical order.
- [ ] Form fields have visible labels (not placeholder-only).
- [ ] Color is not the sole indicator of state (e.g., "inactive" badge uses text + icon, not just gray color).
- [ ] Error messages are programmatically associated with their field.
- [ ] Minimum contrast ratio 4.5:1 for body text.
- [ ] Focus indicator visible on all custom components.
- Note: native Streamlit widgets have known accessibility gaps (e.g., limited ARIA labeling); custom HTML components must be used where default widgets fail AA — flagged as a delivery risk in §14.


---

## 7. Data Model & Storage

### 7.1 Entities & relationships (ER table)

Source: §3.4.1 "Entity-Relationship (ER) Diagram defining the four core entities, PRODUCT, CATEGORY, USER, and AUDIT_LOG, and their relational cardinalities" (§3.6). Cardinalities below are an **assumption** since the diagram image itself isn't available in extracted text.

| Entity | Related to | Cardinality | Notes |
|---|---|---|---|
| CATEGORY | PRODUCT | 1 : N | One category has many products |
| PRODUCT | AUDIT_LOG | 1 : N | One product has many audit log entries |
| USER | AUDIT_LOG | 1 : N | One user (admin) performs many price changes |
| USER | PRODUCT (created/modified by) | not modeled in source schema | (assumption: not tracked on PRODUCT_TABLE directly, only via AUDIT_LOG) |

### 7.2 Schemas

**PRODUCT_TABLE** (source: Table 3.2, verbatim):

| Attribute | Type | Constraint | Description |
|---|---|---|---|
| Product_ID | INT | PK | Unique identifier for each product record |
| Category_ID | INT | FK → CATEGORY_TABLE | References CATEGORY_TABLE |
| Barcode | VARCHAR(50) | Unique, Not Null | Optical scan identifier for price retrieval |
| Product_Name | VARCHAR(150) | Not Null | Descriptive product name |
| Current_Price | DECIMAL(10,2) | Not Null | Authoritative current selling price |
| Unit | VARCHAR(30) | Nullable | Unit of measurement (kg, piece, litre) |
| Is_Active | BOOLEAN | Not Null | Whether the record is active |

**AUDIT_LOG_TABLE** (source: Table 3.3, verbatim):

| Attribute | Type | Constraint | Description |
|---|---|---|---|
| Log_ID | INT | PK | Unique identifier per log entry |
| Product_ID | INT | FK → PRODUCT_TABLE | Product affected |
| User_ID | INT | FK → USER_TABLE | User who made the change |
| Old_Price | DECIMAL(10,2) | Not Null | Price before change |
| New_Price | DECIMAL(10,2) | Not Null | Price after change |
| Timestamp | DATETIME | Not Null | When the change occurred |

**CATEGORY_TABLE** (assumption — not detailed in source, inferred from FK reference in Table 3.2 and ER entity list in §3.6):

| Attribute | Type | Constraint | Description |
|---|---|---|---|
| Category_ID | INT | PK | Unique identifier |
| Category_Name | VARCHAR(100) | Unique, Not Null | Display name |
| Description | VARCHAR(255) | Nullable | Optional description |

**USER_TABLE** (assumption — not detailed in source, inferred from FK reference in Table 3.3 and §3.2.1's RBAC requirement):

| Attribute | Type | Constraint | Description |
|---|---|---|---|
| User_ID | INT | PK | Unique identifier |
| Username | VARCHAR(50) | Unique, Not Null | Login identifier |
| Password_Hash | VARCHAR(255) | Not Null | Bcrypt/argon2 hash, never plaintext |
| Role | ENUM('admin','staff') | Not Null | Drives RBAC (FR-004) |
| Is_Active | BOOLEAN | Not Null | Account enabled/disabled |
| Created_At | DATETIME | Not Null | (industry standard audit field) |

### 7.3 Pydantic models (Python/Streamlit translation layer — see §9)

```python
from pydantic import BaseModel, Field
from decimal import Decimal
from datetime import datetime
from enum import Enum

class Role(str, Enum):
    ADMIN = "admin"
    STAFF = "staff"

class Category(BaseModel):
    category_id: int | None = None
    category_name: str = Field(..., max_length=100)
    description: str | None = Field(None, max_length=255)

class Product(BaseModel):
    product_id: int | None = None
    category_id: int
    barcode: str = Field(..., max_length=50)
    product_name: str = Field(..., max_length=150)
    current_price: Decimal = Field(..., gt=0, max_digits=10, decimal_places=2)
    unit: str | None = Field(None, max_length=30)
    is_active: bool = True

class User(BaseModel):
    user_id: int | None = None
    username: str = Field(..., max_length=50)
    password_hash: str
    role: Role
    is_active: bool = True
    created_at: datetime | None = None

class AuditLogEntry(BaseModel):
    log_id: int | None = None
    product_id: int
    user_id: int
    old_price: Decimal
    new_price: Decimal
    timestamp: datetime | None = None
```

### 7.4 Persistence choice

- **Recommendation: PostgreSQL** for production; **SQLite** for local dev/test.
- **Rationale (assumption, deviates from source's MySQL pick, §3.5.2):** the PRD's mandated stack is Python/Streamlit, and PostgreSQL has stronger native support in the Python ecosystem (psycopg2/asyncpg, SQLAlchemy) than MySQL, while preserving every constraint the source specifies (PK/FK enforcement, ACID transactions, DECIMAL precision for money). This is flagged as a deliberate, documented deviation — not a silent one. If the team prefers strict parity with the source's MySQL choice, swap the driver only; the schema and constraints above are DB-agnostic.
- **Migration plan:** Alembic migrations versioned alongside the `models/` package; one migration per schema change; `Current_Price` changes never go through a raw `UPDATE` — only through the audited service function (FR-005 AC2).
- **Retention:** AUDIT_LOG_TABLE is retained indefinitely (no source-stated retention policy; assumption, since it's a compliance/trust record). PRODUCT_TABLE soft-deletes via `Is_Active`, never hard-deletes (preserves FK integrity with AUDIT_LOG).
- **PII handling:** USER_TABLE holds only username + password hash — no PII beyond what's needed for authentication (industry standard minimization). Passwords are never logged or stored in plaintext.

---

## 8. APIs & Integrations

The source doc does not describe any third-party integrations (no payment gateway, no external barcode API, no SMS/email mentioned). The system is self-contained (§3.5.1 confirms only an internal PHP↔MySQL stack). Accordingly, "APIs" here refers to the **internal service-layer interface** the Streamlit UI calls — there is no public REST API in v1 (assumption).

| Service function | Purpose | Request | Response | Errors |
|---|---|---|---|---|
| `get_price_by_barcode(barcode)` | FR-001 | `str` | `Product \| None` | `NotFoundError`, `InactiveProductError` |
| `create_product(product, actor)` | FR-002 | `Product` | `Product` (with ID) | `DuplicateBarcodeError`, `ValidationError` |
| `update_product(product_id, changes, actor)` | FR-002 + FR-005 | `dict` | `Product` | `NotFoundError`, `ValidationError` |
| `deactivate_product(product_id, actor)` | FR-002 | `int` | `Product` | `NotFoundError` |
| `create_category(category)` | FR-003 | `Category` | `Category` | `DuplicateNameError` |
| `delete_category(category_id)` | FR-003 | `int` | `None` | `CategoryInUseError` |
| `authenticate(username, password)` | FR-004 | `str, str` | `User` (session) | `InvalidCredentialsError`, `AccountLockedError` |
| `get_audit_log(product_id=None, user_id=None, date_range=None)` | FR-005 | filters | `list[AuditLogEntry]` | — |

**Failure handling/retry:** all service functions wrap DB calls in a single transaction; on failure, raise a typed exception caught at the page layer and rendered as a plain-language error (per §6 content guidelines). No automatic retries on writes (avoids double-charges/double-writes); reads may retry once on transient connection error (industry standard).

**Rate limiting/idempotency:** Out of scope for v1 — single-store, low-concurrency deployment per §3.5.1's stated target environment (small/medium stores on constrained hardware). Flagged as a future consideration if multi-store/API-exposed deployment is pursued.


---

## 9. Python + Streamlit Implementation Plan

**Architecture (textual diagram):**

```
[Browser] ←→ [Streamlit app (Presentation + light controller)]
                      ↓
              [Service layer: services/*.py — business logic, validation, RBAC checks]
                      ↓
              [Data layer: models/*.py (Pydantic) + SQLAlchemy engine]
                      ↓
              [PostgreSQL / SQLite]
```

This preserves the source's Three-Tier Architecture (§3.3.1, Figure 3.2: Presentation / Application Logic / Data) — Streamlit + service layer together fulfill the "Application Logic Tier" role that PHP played in the source.

### 9.1 Project structure

```
/app.py
/pages/
  1_lookup.py
  2_admin_products.py
  3_admin_categories.py
  4_admin_users.py
  5_admin_audit_log.py
/components/
  product_form.py
  price_result_card.py
  data_table.py
/services/
  auth_service.py
  product_service.py
  category_service.py
  audit_service.py
/models/
  schemas.py        # Pydantic models from §7.3
  db.py             # SQLAlchemy engine/session
/data/
  migrations/       # Alembic
/tests/
  test_product_service.py
  test_auth_service.py
  test_audit_service.py
/.streamlit/config.toml
requirements.txt
```

### 9.2 State management (`st.session_state`)

| Key | Purpose | Lifecycle |
|---|---|---|
| `session_state.user` | Authenticated `User` object | Set on login, cleared on logout |
| `session_state.role` | Cached role for fast route gating | Set on login |
| `session_state.recent_lookups` | Last 10 barcode lookups | Capped, FIFO, cleared on logout |
| `session_state.product_filter` | Active filters on product list | Persists across pagination, cleared on nav away |
| `session_state.editing_product_id` | Which row a dialog is editing | Cleared on dialog close |

Naming convention: lowercase snake_case, namespaced by feature (`product_*`, `auth_*`) to avoid collisions (industry standard).

### 9.3 Caching strategy

| Data | Cache type | TTL | Invalidation |
|---|---|---|---|
| Category list (for dropdowns) | `st.cache_data` | 60s | Manually cleared on `create_category`/`delete_category` calls (ties to FR-006 AC2) |
| Live product price | **No caching** | N/A | Always read fresh — freshness is a hard requirement (FR-001 AC5, FR-006) |
| DB engine/connection pool | `st.cache_resource` | N/A (resource, not data) | Recreated only on app restart |

### 9.4 Long-running tasks

No long-running tasks identified in v1 scope (no bulk import in MVP). If bulk import is added (backlog item from §3.2): wrap in `st.status("Importing products…")` with row-by-row progress, and validate every row before committing any (all-or-nothing transaction, industry standard for data imports).

### 9.5 File handling

Not applicable to core MVP (no file uploads in scope). If bulk import/export is added later: CSV only, max 5MB (assumption), MIME-type validated server-side (not by extension alone), staged to a temp file and deleted after processing.

### 9.6 Secrets & config

- DB connection string, via `st.secrets["database"]["url"]` — never hardcoded.
- No secrets committed to the repo; `.streamlit/secrets.toml` is gitignored.
- Password hashing salt/algorithm config (bcrypt rounds) via environment variable, not hardcoded.

### 9.7 Minimal code skeleton

```python
# app.py
import streamlit as st
from services.auth_service import get_current_user

st.set_page_config(page_title="Price Checking System", layout="wide")

user = get_current_user()
if user is None:
    st.switch_page("pages/0_login.py")
elif user.role == "staff":
    st.switch_page("pages/1_lookup.py")
else:
    st.switch_page("pages/2_admin_products.py")
```

```python
# components/price_result_card.py
import streamlit as st
from models.schemas import Product

def render_price_result(product: Product | None, status: str):
    if status == "not_found":
        st.warning("Product not found. Check the barcode and try again.")
    elif status == "inactive":
        st.info(f"{product.product_name} is discontinued and no longer sold.")
    elif status == "found":
        st.metric(label=product.product_name, value=f"${product.current_price:.2f}")
        if product.unit:
            st.caption(f"per {product.unit}")
    elif status == "error":
        st.error("Couldn't reach the database. Please try again.")
```

```python
# services/product_service.py
from decimal import Decimal
from models.schemas import Product
from models.db import get_session
from services.audit_service import log_price_change

class NotFoundError(Exception): ...
class InactiveProductError(Exception): ...
class DuplicateBarcodeError(Exception): ...

def get_price_by_barcode(barcode: str) -> Product:
    with get_session() as session:
        row = session.query(ProductORM).filter_by(barcode=barcode).first()
        if row is None:
            raise NotFoundError(barcode)
        product = Product.model_validate(row)
        if not product.is_active:
            raise InactiveProductError(product.product_id)
        return product

def update_product_price(product_id: int, new_price: Decimal, actor_user_id: int) -> Product:
    with get_session() as session:
        row = session.query(ProductORM).filter_by(product_id=product_id).first()
        if row is None:
            raise NotFoundError(product_id)
        old_price = row.current_price
        row.current_price = new_price
        log_price_change(session, product_id, actor_user_id, old_price, new_price)  # FR-005, same transaction
        session.commit()
        return Product.model_validate(row)
```

### 9.8 Testing

- `pytest` unit tests per service function: at minimum, one happy-path + one error-path test each (mirrors the GIVEN-WHEN-THEN acceptance criteria in §4).
- Critical case: `test_update_product_price_writes_audit_log_atomically` — asserts that a forced DB failure mid-transaction leaves zero audit rows (FR-005 AC2).
- E2E smoke (Playwright, against a running Streamlit instance): login → lookup → see price; login as admin → edit price → confirm change reflected on lookup page (covers FR-006 AC1 end-to-end).

### 9.9 Performance targets

- Cold start (first page load after deploy): < 3s (industry standard for internal tools).
- Price lookup p95: < 1.5s (restated from §1 success metrics).
- Profiling plan: log query latency at the service layer; alert if p95 exceeds target for 3 consecutive 5-minute windows (industry standard).

### 9.10 I18n / timezone / number format

Not addressed in source doc. Assumption: single-locale deployment (store's local currency and timezone), `Decimal` used throughout for money to avoid float rounding errors (industry standard, also matches source's choice of `DECIMAL(10,2)` in Table 3.2/3.3 "to prevent floating-point inaccuracies in price values," §3.4.2).


---

## 10. Non-Functional Requirements (NFRs)

| Category | Requirement | Threshold | Verification | Source |
|---|---|---|---|---|
| Performance | Low-latency price queries | p95 < 1.5s | Load test + production telemetry | §3.2.2 "low-latency query response times" |
| Reliability/SLO | High availability during store hours | ≥ 99.5% uptime | Uptime monitor | §3.2.2 "high system availability" |
| Scalability | Schema scales with catalogue growth | Supports 100k+ products without redesign | Index review, query plan analysis | §3.2.2 "schema scalability" |
| Security | Credential-based access | All non-login routes require valid session | Pen test / manual route audit | §3.2.2 "credential-based data security" |
| Privacy/PII | Minimal data collection | Only username + hash stored for users | Schema review | (industry standard, extending §3.2.2) |
| Usability | Non-technical staff can use lookup unaided | ≥95% task success, first attempt | Usability test (ties to Objective 5, §1.4) | §3.2.2 "interface usability for non-technical personnel" |
| Maintainability | Service layer decoupled from UI | 100% of DB writes go through `services/`, none directly from page code | Code review checklist | (industry standard) |
| Observability | All price changes traceable | 100% audit log coverage | Automated test (FR-005 AC1) | §3.2.1 "price modification logging" |

---

## 11. Security & Privacy

**Threat model (STRIDE-style):**

| Threat | Vector | Mitigation |
|---|---|---|
| Spoofing | Credential stuffing / weak passwords | Bcrypt/argon2 hashing, lockout after failed attempts (FR-004 AC3), minimum password complexity (industry standard) |
| Tampering | Direct manipulation of `Current_Price` bypassing audit log | All writes routed through `update_product_price()`; no raw SQL UPDATE path exposed to UI |
| Repudiation | Admin denies making a price change | Immutable AUDIT_LOG_TABLE with `User_ID` + `Timestamp` (FR-005) |
| Information disclosure | Error messages leaking schema/DB details | Generic user-facing error copy (§6); detailed errors only in server logs |
| Denial of service | Mass invalid barcode queries | Basic rate limiting on lookup endpoint (industry standard; not stated in source) |
| Elevation of privilege | Staff account reaching admin routes | Server-side route guard checked on every request, not just UI hiding (FR-004 AC1) |

**AuthN/AuthZ.** Session-based auth via `st.session_state`, role stored server-side at login time and re-validated on each privileged action (never trust a client-supplied role).

**Input sanitization.** All inputs validated via Pydantic models (§7.3) before reaching the service layer; parameterized queries only (SQLAlchemy ORM) — no string-concatenated SQL, eliminating SQL injection risk (industry standard; not addressed in source).

**Dependency scanning / SBOM.** `pip-audit` in CI (see §13); `requirements.txt` pinned versions.

---

## 12. Analytics & Experimentation

**Event taxonomy** (consolidated from §4 telemetry call-outs):

| Event | When | Properties |
|---|---|---|
| `price_lookup_requested` | User submits a barcode | `barcode` |
| `price_lookup_result` | Lookup resolves | `barcode, status, latency_ms` |
| `product_created` / `product_updated` / `product_deactivated` | Admin saves a product | `product_id, fields_changed` |
| `category_created` / `category_deletion_blocked` | Admin manages categories | `category_id` |
| `login_success` / `login_failed` | Auth attempt | `user_id\|username, role` |
| `permission_denied` | RBAC block | `user_id, attempted_route` |
| `audit_log_created` | Price change committed | `log_id, product_id, user_id` |

**Core dashboards** (industry standard): lookup volume & latency over time; price-discrepancy/not-found rate; login failure rate (security signal); audit log volume per admin (oversight).

**Guardrail metrics:** lookup p95 latency must not regress beyond the 1.5s target as catalogue size grows.

**A/B testing.** Not applicable — single-store internal tool, no experimentation surface in v1 (assumption).

---

## 13. Rollout & Operations

**Environments.** Dev (SQLite, local), Staging (Postgres, seeded test data), Prod (Postgres, real store data). (industry standard; not specified in source.)

**Deployment options:**
- *Option A — Streamlit Community Cloud:* fastest path, push to GitHub → connect repo → set secrets in dashboard. Best for a single pilot store.
- *Option B — Docker on a cloud VM:* `Dockerfile` running `streamlit run app.py`, fronted by nginx/Caddy for TLS; preferred once multiple terminals/stores are involved, since it gives control over uptime SLO (§10) that a free-tier host can't guarantee.

**CI/CD (GitHub Actions):** `lint` (ruff) → `type-check` (mypy) → `test` (pytest) → `build` (docker build) → `deploy` (on `main` merge, to staging; manual promotion to prod).

**Monitoring/alerting.** Alert if p95 lookup latency > 1.5s for 3 consecutive windows (§9.9); alert on repeated `login_failed` from one account (brute-force signal); alert on DB connection errors.

**Runbooks (industry standard):**
- *Lookup returning errors:* check DB connectivity → check connection pool exhaustion → restart app service.
- *Audit log missing entries:* check for direct-write code paths bypassing `product_service.update_product_price()` — this should never happen if code review (§10 maintainability NFR) is enforced.

---

## 14. Timeline & Resourcing

| Milestone | Depends on | Effort (assumption, person-weeks) |
|---|---|---|
| Schema + models + migrations | — | 1 |
| Auth + RBAC | Schema | 1 |
| Product/Category CRUD + service layer | Schema, Auth | 2 |
| Price lookup page | Product service | 1 |
| Audit logging | Product service | 0.5 |
| Admin audit-log view | Audit logging | 0.5 |
| Testing (unit + e2e smoke) | All above | 1.5 |
| Deployment + CI/CD | All above | 1 |
| **Total** | | **~8.5 person-weeks** |

**Risks & mitigations:**

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Streamlit widget accessibility gaps fail WCAG AA | Medium | Medium | Custom HTML components where needed (§6) |
| MySQL→Postgres stack deviation rejected by stakeholders | Low | High | Document deviation explicitly (§7.4); offer MySQL driver swap as a drop-in alternative |
| Audit log bypassed by future direct-DB code | Low | High | Code review gate enforcing all writes go through `services/` (§10) |
| Single-server deployment can't hit 99.5% uptime | Medium | Medium | Choose Docker-on-VM with managed Postgres over free-tier hosting for production (§13) |


---

## 15. Traceability & Coverage

| Source Doc Requirement | PRD Section(s) | Feature ID(s) | Test Case IDs |
|---|---|---|---|
| Real-time price retrieval via unique product identifiers (§3.2.1) | §4, §9.7 | FR-001 | FR-001 AC1–5 |
| Administrative product record management (§3.2.1) | §4, §9.7 | FR-002 | FR-002 AC1–5 |
| CATEGORY entity (§3.6, ER Diagram) | §4, §7.2 | FR-003 | FR-003 AC1–3 |
| Role-based access control (§3.2.1) | §4, §11 | FR-004 | FR-004 AC1–4 |
| Price modification logging (§3.2.1, Table 3.3) | §4, §7.2 | FR-005 | FR-005 AC1–4 |
| Automated data synchronization (§1.4 Objective 4) | §4, §9.3 | FR-006 | FR-006 AC1–2 |
| Low-latency query response (§3.2.2) | §10 | NFR-perf | §9.9 |
| High system availability (§3.2.2) | §10, §13 | NFR-reliability | Uptime monitor |
| Credential-based security (§3.2.2) | §10, §11 | NFR-security | FR-004 AC1–4 |
| Usability for non-technical personnel (§3.2.2) | §10, §6 | NFR-usability | Usability test |
| Schema scalability (§3.2.2) | §10, §7 | NFR-scalability | Index/query plan review |
| PHP + MySQL stack (§3.5.1, §3.5.2) | §9 (stack translation note, header) | — | — (intentional deviation, documented) |

**Gaps & assumptions register:**

| Gap/Assumption | Section | Owner | Due to resolve |
|---|---|---|---|
| CATEGORY_TABLE exact schema not specified in source | §7.2 | Product owner | Before schema freeze |
| USER_TABLE exact schema not specified in source | §7.2 | Product owner | Before schema freeze |
| Whether price lookup requires login (kiosk mode vs. authenticated) | §4 FR-001 | Product owner | Before §9 build starts |
| ER diagram cardinalities (image not extractable from source text) | §7.1 | Product owner | Before schema freeze |
| Bulk import/export — desired or not | §3, §9.4 | Product owner | Before v1.1 planning |
| Stack deviation MySQL→Postgres acceptance | §7.4 | Stakeholders | Before infra provisioning |

---

## 16. Appendix

### 16.1 Glossary

| Term | Definition |
|---|---|
| RBAC | Role-Based Access Control — restricting functionality based on a user's assigned role |
| SME | Small and Medium-sized Enterprise — the target deployment context per §1.6 |
| Audit log | Immutable record of price changes (Table 3.3) |
| Is_Active | Flag distinguishing live/sellable products from discontinued ones (Table 3.2) |
| p95 | 95th percentile — a latency value below which 95% of requests fall |

### 16.2 Wireframe-style sketch — Price Lookup

```
+--------------------------------------------+
|  Price Checking System            [Logout] |
+--------------------------------------------+
|  Scan or enter barcode:  [_______________] |
|                                              |
|   ┌────────────────────────────────────┐   |
|   │  Whole Milk 1L                      │   |
|   │  $2.49 / litre                      │   |
|   └────────────────────────────────────┘   |
|                                              |
|  Recent lookups:                            |
|   • Whole Milk 1L — $2.49                   |
|   • Brown Bread 700g — $1.89                |
+--------------------------------------------+
```

### 16.3 Example configs

`.streamlit/config.toml`:
```toml
[server]
headless = true
port = 8501

[theme]
primaryColor = "#2563EB"
```

`requirements.txt`:
```
streamlit>=1.38
sqlalchemy>=2.0
pydantic>=2.7
psycopg2-binary>=2.9
bcrypt>=4.1
alembic>=1.13
pytest>=8.0
```

### 16.4 Sample `.env` keys (names only)

```
DATABASE_URL=
SESSION_SECRET=
PASSWORD_HASH_ROUNDS=
```

---

## Final Checklist

- [x] All source-doc requirements are represented and traceable (§15).
- [x] All features have acceptance criteria and telemetry (§4).
- [x] Python/Streamlit plan is production-ready — state, caching, secrets, tests, deploy (§9, §13).
- [x] Security, privacy, accessibility, and performance targets are specified (§6, §10, §11).
- [x] Risks, open questions, and owners are listed (§14, §15).

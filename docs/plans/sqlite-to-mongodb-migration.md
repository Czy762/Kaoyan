# SQLite to MongoDB Migration Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove SQLite dependency and migrate all data to MongoDB, making MongoDB the single source of truth for all persisted data.

**Architecture:** The current system uses SQLite for users, profiles, meal_plans, sessions_log, and audit_logs, while MongoDB is used for recipes, conversations, uploads, and mirror copies of profiles. This plan removes SQLite and moves all data to MongoDB collections.

**Tech Stack:** Python 3.11, FastAPI, MongoDB (pymongo), Pydantic

## Global Constraints

- SQLite database file is at `/data/diet.db` (mounted as `zx-diet-data` volume)
- MongoDB connection: `mongodb://mongodb:27017/?replicaSet=rs0`
- Database name: `shanshi`
- All existing data must be preserved during migration
- The `users` table has columns: id, username, password_hash, role, display_name, frozen, created_at
- The `profiles` table has columns: id, owner_id, name, age, sex, height_cm, weight_kg, bmi, indicators, chronic, allergens, preferences, nutrition_goals, updated_at
- The `meal_plans` table has columns: id, owner_id, kind, params, dishes, group_profile_ids, total_nutrition, per_person_nutrition, blacklist_applied, notes, created_at
- The `sessions_log` table has columns: id, user_id, session_key, turn, utterance, response, menu_state, latency_ms, created_at
- The `audit_logs` table has columns: id, actor_id, level, category, message, detail, created_at

---

## Task 1: Create MongoDB Service Layer

**Files:**
- Create: `backend/app/core/mongo_db.py`
- Modify: `backend/app/core/config.py` (add MongoDB helper function)

**Interfaces:**
- Produces: `get_mongo()` async generator that yields MongoDB database object
- Produces: `get_collection(collection_name)` helper

**Steps:**
- [ ] **Step 1: Create mongo_db.py**
  Create `backend/app/core/mongo_db.py` with async MongoDB connection using pymongo:
  ```python
  """MongoDB async database setup."""
  from __future__ import annotations
  from motor.motor_asyncio import AsyncIOMotorClient
  from .config import settings

  _mongo_client: AsyncIOMotorClient | None = None

  async def get_mongo():
      """Yield MongoDB database."""
      global _mongo_client
      if _mongo_client is None:
          _mongo_client = AsyncIOMotorClient(settings.MONGODB_URI)
      db = _mongo_client[settings.MONGODB_DATABASE]
      try:
          yield db
      finally:
          pass

  async def get_collection(collection_name: str):
      """Get a MongoDB collection."""
      mongo = await get_mongo().__anext__()
      return mongo[collection_name]
  ```

- [ ] **Step 2: Add MongoDB index initialization**
  Add index creation for commonly queried fields in `init_mongo()` function:
  - `users`: index on `username` (unique), `role`
  - `profiles`: index on `owner_id`
  - `meal_plans`: index on `owner_id`, `created_at`
  - `sessions_log`: index on `user_id`, `session_key`
  - `audit_logs`: index on `category`, `created_at`

- [ ] **Step 3: Verify MongoDB connection works**
  Run: `docker exec zx-diet-backend python -c "from app.core.mongo_db import get_mongo; import asyncio; asyncio.run(get_mongo().__anext__())"`
  Expected: No errors, MongoDB connection successful

---

## Task 2: Data Migration Script

**Files:**
- Create: `backend/scripts/migrate_sqlite_to_mongo.py`

**Interfaces:**
- Consumes: SQLite database at `/data/diet.db`
- Produces: Migrated data in MongoDB collections

**Steps:**
- [ ] **Step 1: Create migration script**
  Create `backend/scripts/migrate_sqlite_to_mongo.py`:
  ```python
  """Migrate data from SQLite to MongoDB."""
  import asyncio
  import sqlite3
  from motor.motor_asyncio import AsyncIOMotorClient
  from app.core.config import settings

  async def migrate():
      # Connect to SQLite
      conn = sqlite3.connect(settings.SQLITE_PATH)
      conn.row_factory = sqlite3.Row
      
      # Connect to MongoDB
      mongo = AsyncIOMotorClient(settings.MONGODB_URI)[settings.MONGODB_DATABASE]
      
      # Migrate users
      users = conn.execute("SELECT * FROM users").fetchall()
      for user in users:
          await mongo["users"].update_one(
              {"id": user["id"]},
              {"$set": dict(user)},
              upsert=True
          )
      print(f"Migrated {len(users)} users")
      
      # Migrate profiles
      profiles = conn.execute("SELECT * FROM profiles").fetchall()
      for p in profiles:
          doc = dict(p)
          # Parse JSON fields
          for field in ["indicators", "chronic", "allergens", "preferences", "nutrition_goals"]:
              if doc.get(field):
                  import json
                  doc[field] = json.loads(doc[field])
          await mongo["profiles"].update_one(
              {"id": p["id"]},
              {"$set": doc},
              upsert=True
          )
      print(f"Migrated {len(profiles)} profiles")
      
      # Migrate meal_plans
      plans = conn.execute("SELECT * FROM meal_plans").fetchall()
      for plan in plans:
          doc = dict(plan)
          for field in ["params", "dishes", "group_profile_ids", "total_nutrition", "per_person_nutrition", "blacklist_applied"]:
              if doc.get(field):
                  import json
                  try:
                      doc[field] = json.loads(doc[field])
                  except:
                      pass
          await mongo["meal_plans"].update_one(
              {"id": plan["id"]},
              {"$set": doc},
              upsert=True
          )
      print(f"Migrated {len(plans)} meal plans")
      
      # Migrate sessions_log
      sessions = conn.execute("SELECT * FROM sessions_log").fetchall()
      for s in sessions:
          doc = dict(s)
          await mongo["sessions_log"].insert_one(doc)
      print(f"Migrated {len(sessions)} sessions")
      
      # Migrate audit_logs
      audits = conn.execute("SELECT * FROM audit_logs").fetchall()
      for a in audits:
          doc = dict(a)
          await mongo["audit_logs"].insert_one(doc)
      print(f"Migrated {len(audits)} audit logs")
      
      conn.close()
      print("Migration completed!")

  if __name__ == "__main__":
      asyncio.run(migrate())
  ```

- [ ] **Step 2: Run migration**
  Run: `docker exec zx-diet-backend python /app/scripts/migrate_sqlite_to_mongo.py`
  Expected: All tables migrated successfully

- [ ] **Step 3: Verify migration**
  Check MongoDB collections:
  ```bash
  docker exec zx-diet-mongodb mongosh --eval 'db.getCollectionNames()' shanshi
  docker exec zx-diet-mongodb mongosh --eval 'db.users.countDocuments()' shanshi
  docker exec zx-diet-mongodb mongosh --eval 'db.profiles.countDocuments()' shanshi
  ```
  Expected: Counts match SQLite data

---

## Task 3: Update auth.py to use MongoDB

**Files:**
- Modify: `backend/app/routers/auth.py`

**Steps:**
- [ ] **Step 1: Replace SQLite with MongoDB in auth.py**
  Replace all `db=Depends(get_db)` with MongoDB operations:
  - `register`: Check username existence with `find_one`, insert with `insert_one`
  - `login`: Find user with `find_one`, verify password
  - `get_me`: Find user with `find_one`
  - `change_password`: Find user, update password_hash with `update_one`

- [ ] **Step 2: Test authentication**
  Run: `Invoke-RestMethod -Uri 'http://localhost/api/auth/login' -Method POST -ContentType 'application/json' -Body '{\"username\":\"admin\",\"password\":\"Admin@123\",\"role\":\"admin\"}'`
  Expected: Returns access_token

---

## Task 4: Update profile.py to use MongoDB

**Files:**
- Modify: `backend/app/routers/profile.py`

**Steps:**
- [ ] **Step 1: Replace SQLite with MongoDB in profile.py**
  Replace all SQLite operations with MongoDB:
  - `list_profiles`: Use `find()` with filter, `count_documents()`
  - `create_profile`: Use `insert_one()`
  - `get_profile`: Use `find_one()`
  - `update_profile`: Use `update_one()`
  - `delete_profile`: Use `delete_one()`

- [ ] **Step 2: Remove dual-write to MongoDB**
  Since we're now using MongoDB as primary, remove the mirror writes to MongoDB in create/update/delete

- [ ] **Step 3: Test profile operations**
  Run: `Invoke-RestMethod -Uri 'http://localhost/api/profiles' -Headers @{Authorization='Bearer <token>'}`
  Expected: Returns profile list

---

## Task 5: Update admin.py to use MongoDB

**Files:**
- Modify: `backend/app/routers/admin.py`

**Steps:**
- [ ] **Step 1: Replace SQLite with MongoDB in admin.py**
  Replace all SQLite operations:
  - User list/freeze/reset/delete
  - Profile list/import/delete
  - Audit logs query
  - Performance metrics

- [ ] **Step 2: Update audit logging**
  Change from SQLite `audit_logs` table to MongoDB collection

- [ ] **Step 3: Test admin operations**
  Verify admin API endpoints work correctly

---

## Task 6: Update recommendation.py to use MongoDB

**Files:**
- Modify: `backend/app/routers/recommendation.py`

**Steps:**
- [ ] **Step 1: Replace SQLite with MongoDB**
  - Profile lookup: Use MongoDB `find_one()`
  - Meal plan creation: Use MongoDB `insert_one()`
  - Session log: Use MongoDB `insert_one()` instead of SQLite

- [ ] **Step 2: Test recommendation API**
  Verify single and multi-person recommendation works

---

## Task 7: Update meals.py to use MongoDB

**Files:**
- Modify: `backend/app/routers/meals.py`

**Steps:**
- [ ] **Step 1: Replace SQLite with MongoDB**
  - `get_meal_history`: Use MongoDB `find()` with filter
  - `get_meal_stats`: Use MongoDB `count_documents()`

- [ ] **Step 2: Test meal history API**
  Verify meal history and stats endpoints work

---

## Task 8: Update eval.py to use MongoDB

**Files:**
- Modify: `backend/app/routers/eval.py`

**Steps:**
- [ ] **Step 1: Replace SQLite with MongoDB**
  - Profile import: Use MongoDB `insert_many()` or `update_one()` with upsert
  - Profile lookup: Use MongoDB `find_one()`
  - Compliance check: Use MongoDB `find_one()`

- [ ] **Step 2: Test eval API**
  Verify evaluation endpoints work

---

## Task 9: Update multimodal.py to use MongoDB

**Files:**
- Modify: `backend/app/routers/multimodal.py`

**Steps:**
- [ ] **Step 1: Replace SQLite with MongoDB**
  - Profile lookup in `recommend_by_image`: Use MongoDB `find_one()`

- [ ] **Step 2: Test multimodal API**
  Verify image recommendation works

---

## Task 10: Remove SQLite dependencies

**Files:**
- Modify: `backend/app/core/db.py` (or remove)
- Modify: `backend/app/main.py`
- Modify: `backend/app/requirements.txt`

**Steps:**
- [ ] **Step 1: Remove or deprecate db.py**
  Either remove `backend/app/core/db.py` or keep it as empty stub for backward compatibility

- [ ] **Step 2: Remove SQLite startup code**
  Remove `init_db()` call from `main.py` lifespan

- [ ] **Step 3: Remove aiosqlite from requirements**
  Remove `aiosqlite` from `backend/app/requirements.txt`

- [ ] **Step 4: Ensure motor is in requirements**
  Add `motor` to `backend/app/requirements.txt` if not present

---

## Task 11: Rebuild and test

**Steps:**
- [ ] **Step 1: Rebuild backend image**
  Run: `docker build -f Dockerfile.backend --no-cache -t rag-shanshi-starter-backend .`

- [ ] **Step 2: Restart services**
  Run: `docker compose up -d backend`

- [ ] **Step 3: Run full test suite**
  - Login as admin
  - List profiles
  - Create profile
  - Update profile
  - Delete profile
  - Get meal history
  - Test recommendation
  - Test admin operations

- [ ] **Step 4: Verify no SQLite errors in logs**
  Run: `docker logs zx-diet-backend --tail 50`
  Expected: No SQLite-related errors

---

## Task 12: Clean up (optional)

**Steps:**
- [ ] **Step 1: Backup SQLite database**
  Copy `/data/diet.db` to a backup location

- [ ] **Step 2: Delete SQLite database**
  After confirming MongoDB has all data, delete the SQLite file

- [ ] **Step 3: Remove SQLite volume**
  Optional: Remove `zx-diet-data` volume if no longer needed for SQLite

---

## Verification Checklist

- [ ] All users migrated to MongoDB
- [ ] All profiles migrated to MongoDB
- [ ] All meal plans migrated to MongoDB
- [ ] All sessions logged to MongoDB
- [ ] All audit logs migrated to MongoDB
- [ ] Login works (admin / Admin@123)
- [ ] Profile CRUD works
- [ ] Admin operations work
- [ ] Meal history works
- [ ] Recommendation works
- [ ] No SQLite errors in logs
- [ ] Backend image rebuilt successfully

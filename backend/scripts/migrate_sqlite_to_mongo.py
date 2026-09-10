"""Migrate data from SQLite to MongoDB."""
import asyncio
import json
import sqlite3
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from motor.motor_asyncio import AsyncIOMotorClient
from app.core.config import settings


async def migrate():
    sqlite_path = settings.SQLITE_PATH
    mongo_uri = settings.MONGODB_URI
    db_name = settings.MONGODB_DATABASE

    # Connect to SQLite
    conn = sqlite3.connect(sqlite_path)
    conn.row_factory = sqlite3.Row
    print(f"Connected to SQLite: {sqlite_path}")

    # Connect to MongoDB
    mongo = AsyncIOMotorClient(mongo_uri)[db_name]
    print(f"Connected to MongoDB: {mongo_uri}/{db_name}")

    # Migrate users
    users = conn.execute("SELECT * FROM users").fetchall()
    for user in users:
        doc = dict(user)
        await mongo["users"].update_one({"id": doc["id"]}, {"$set": doc}, upsert=True)
    print(f"Migrated {len(users)} users")

    # Migrate profiles
    profiles = conn.execute("SELECT * FROM profiles").fetchall()
    for p in profiles:
        doc = dict(p)
        # Parse JSON fields
        for field in ["indicators", "chronic", "allergens", "preferences", "nutrition_goals"]:
            if doc.get(field):
                try:
                    doc[field] = json.loads(doc[field])
                except:
                    doc[field] = {}
        await mongo["profiles"].update_one({"id": doc["id"]}, {"$set": doc}, upsert=True)
    print(f"Migrated {len(profiles)} profiles")

    # Migrate meal_plans
    plans = conn.execute("SELECT * FROM meal_plans").fetchall()
    for plan in plans:
        doc = dict(plan)
        for field in ["params", "dishes", "group_profile_ids", "total_nutrition", "per_person_nutrition", "blacklist_applied"]:
            if doc.get(field):
                try:
                    doc[field] = json.loads(doc[field])
                except:
                    pass
        await mongo["meal_plans"].update_one({"id": doc["id"]}, {"$set": doc}, upsert=True)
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
    print("Migration completed successfully!")

    # Verify
    print("\nVerification:")
    print(f"MongoDB users: {await mongo['users'].count_documents({})}")
    print(f"MongoDB profiles: {await mongo['profiles'].count_documents({})}")
    print(f"MongoDB meal_plans: {await mongo['meal_plans'].count_documents({})}")
    print(f"MongoDB sessions_log: {await mongo['sessions_log'].count_documents({})}")
    print(f"MongoDB audit_logs: {await mongo['audit_logs'].count_documents({})}")


if __name__ == "__main__":
    asyncio.run(migrate())

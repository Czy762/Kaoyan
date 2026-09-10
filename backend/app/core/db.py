"""SQLite async database setup."""
import aiosqlite
from pathlib import Path
from .config import settings


async def get_db():
    """Yield an aiosqlite connection."""
    conn = await aiosqlite.connect(settings.SQLITE_PATH)
    conn.row_factory = aiosqlite.Row
    try:
        yield conn
    finally:
        await conn.close()


async def init_db():
    """Create tables if not exists."""
    path = Path(settings.SQLITE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(str(path)) as db:
        db.row_factory = aiosqlite.Row
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            display_name TEXT,
            frozen INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS profiles (
            id TEXT PRIMARY KEY,
            owner_id TEXT NOT NULL REFERENCES users(id),
            name TEXT NOT NULL,
            age INTEGER,
            sex TEXT,
            height_cm REAL,
            weight_kg REAL,
            bmi REAL,
            indicators TEXT DEFAULT '{}',
            chronic TEXT DEFAULT '[]',
            allergens TEXT DEFAULT '[]',
            preferences TEXT DEFAULT '{}',
            nutrition_goals TEXT DEFAULT '{}',
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_profiles_owner ON profiles(owner_id);
        CREATE TABLE IF NOT EXISTS sessions_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL REFERENCES users(id),
            session_key TEXT NOT NULL,
            turn INTEGER NOT NULL,
            utterance TEXT NOT NULL,
            response TEXT,
            menu_state TEXT,
            latency_ms INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions_log(user_id, session_key);
        CREATE TABLE IF NOT EXISTS meal_plans (
            id TEXT PRIMARY KEY,
            owner_id TEXT NOT NULL REFERENCES users(id),
            kind TEXT NOT NULL DEFAULT 'single',
            params TEXT DEFAULT '{}',
            dishes TEXT DEFAULT '[]',
            group_profile_ids TEXT DEFAULT '[]',
            total_nutrition TEXT DEFAULT '{}',
            per_person_nutrition TEXT DEFAULT '{}',
            blacklist_applied TEXT DEFAULT '[]',
            notes TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_plans_owner ON meal_plans(owner_id);
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_id TEXT,
            level TEXT DEFAULT 'info',
            category TEXT,
            message TEXT,
            detail TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_audit_category ON audit_logs(category);
        """)
        # seed default admin if not exists
        cursor = await db.execute("SELECT id FROM users WHERE username='admin'")
        row = await cursor.fetchone()
        if not row:
            from .security import get_password_hash
            await db.execute(
                "INSERT OR IGNORE INTO users(id,username,password_hash,role,display_name) VALUES(?,?,?,?,?)",
                ("u-admin-001", "admin", get_password_hash("Admin@123"), "admin", "系统管理员"),
            )
            await db.commit()

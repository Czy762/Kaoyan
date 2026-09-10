"""初始化考研智学助手管理员账号（admin）。

用法：
  1. docker cp scripts/init_admin.py kaoyan-backend:/tmp/init_admin.py
  2. docker exec kaoyan-backend python /tmp/init_admin.py

默认密码：admin123456（首次登录后建议在后台修改）。
"""
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/")

from app.core.security import get_password_hash  # noqa: E402
from pymongo import MongoClient  # noqa: E402

DEFAULT_PASSWORD = "admin123456"


def main() -> None:
    cli = MongoClient("mongodb://mongodb:27017", serverSelectionTimeoutMS=10000)
    db = cli["kaoyan"]
    doc = {
        "username": "admin",
        "password_hash": get_password_hash(DEFAULT_PASSWORD),
        "role": "admin",
        "display_name": "系统管理员",
        "frozen": 0,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    db.users.update_one(
        {"username": "admin"},
        {
            "$setOnInsert": {
                "id": "admin-" + uuid.uuid4().hex[:8],
                "username": "admin",
                "display_name": "系统管理员",
                "frozen": 0,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            "$set": {"password_hash": doc["password_hash"], "role": "admin"},
        },
        upsert=True,
    )
    user = db.users.find_one({"username": "admin"}, {"_id": 0, "username": 1, "role": 1, "display_name": 1})
    print("管理员账号就绪:", user)


if __name__ == "__main__":
    main()

"""In-memory sample accounts for a single local development server."""
from datetime import datetime, timedelta, timezone
from threading import Lock
from uuid import uuid4


class DemoDirectory:
    def __init__(self):
        self.lock = Lock()
        self.rows = {}
        now = datetime.now(timezone.utc)
        for i in range(32):
            registered = now - timedelta(hours=i * 9)
            plan = ("Growth", None, "Lite", None, "Pro", None)[i % 6]
            key = str(uuid4())
            self.rows[key] = {
                "id": key, "email": f"member{i + 1:02}@example.test",
                "role": "user", "is_active": i % 5 != 4,
                "created_at": registered.isoformat(),
                "last_login": (registered + (now - registered) / 2).isoformat() if i else None,
                "subscription_plan": plan,
                "subscription_status": "active" if plan else "inactive",
                "subscription_end": (now + timedelta(days=30)).isoformat() if plan else None,
            }

    def stats(self):
        today = datetime.now(timezone.utc).date().isoformat()
        with self.lock:
            rows = self.rows.values()
            active = sum(row["is_active"] for row in rows)
            paid = sum(row["subscription_status"] == "active" for row in rows)
            return {
                "test_mode": True, "total": len(rows), "active": active,
                "deactivated": len(rows) - active, "paid": paid, "free": len(rows) - paid,
                "today": sum(row["created_at"].startswith(today) for row in rows),
            }

    def users(self, q, active, page):
        term = q.strip().lower()
        with self.lock:
            matches = [row.copy() for row in self.rows.values()
                       if term in row["email"] and (active is None or row["is_active"] == active)]
        return {"users": matches[(page - 1) * 20:page * 20], "total": len(matches)}

    def set_status(self, key, enabled):
        with self.lock:
            row = self.rows.get(key)
            if not row or row["is_active"] == enabled:
                return False
            row["is_active"] = enabled
            return True

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from app.schemas import UserProfile


USERS_FILE = Path(__file__).resolve().parents[3] / "data" / "users.json"
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _password_hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _load_users() -> list[dict]:
    if not USERS_FILE.exists():
        return []
    with USERS_FILE.open("r", encoding="utf-8") as file:
        return json.load(file)


def _save_users(users: list[dict]) -> None:
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with USERS_FILE.open("w", encoding="utf-8") as file:
        json.dump(users, file, indent=2)


def _sanitize_user_record(user: dict) -> dict:
    return {
        "user_id": user["user_id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "profile": user.get("profile") or {},
        "created_at": user["created_at"],
        "updated_at": user["updated_at"],
    }


def register_user(full_name: str, email: str, password: str) -> dict:
    normalized_email = _normalize_email(email)
    if not EMAIL_PATTERN.match(normalized_email):
        raise ValueError("Please provide a valid email address")

    users = _load_users()
    if any(item["email"] == normalized_email for item in users):
        raise ValueError("Email already registered")

    now = _now_iso()
    user = {
        "user_id": hashlib.md5(f"{normalized_email}:{now}".encode("utf-8")).hexdigest(),
        "full_name": full_name.strip(),
        "email": normalized_email,
        "password_hash": _password_hash(password),
        "profile": UserProfile().model_dump(),
        "created_at": now,
        "updated_at": now,
    }
    users.append(user)
    _save_users(users)
    return _sanitize_user_record(user)


def login_user(email: str, password: str) -> dict:
    normalized_email = _normalize_email(email)
    users = _load_users()
    password_hash = _password_hash(password)
    match = next((item for item in users if item["email"] == normalized_email and item["password_hash"] == password_hash), None)
    if not match:
        raise ValueError("Invalid email or password")
    return _sanitize_user_record(match)


def update_user_profile(user_id: str, profile: UserProfile) -> dict:
    users = _load_users()
    updated = None
    for item in users:
        if item["user_id"] == user_id:
            item["profile"] = profile.model_dump()
            item["updated_at"] = _now_iso()
            updated = item
            break

    if updated is None:
        raise ValueError("User not found")

    _save_users(users)
    return _sanitize_user_record(updated)
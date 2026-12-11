import json
from typing import Any, Dict, Optional, Tuple

SENSITIVE_KEYS = {
    "password", "new_password", "current_password", "hashed_password",
    "security_credential", "consumer_secret", "passkey", "token",
    "access_token", "refresh_token", "secret", "cvv", "pin",
}

SKIP_PREFIXES = (
    "/api/v1/auth/login", "/api/v1/auth/token", "/api/v1/auth/refresh",
    "/api/v1/auth/firebase", "/api/v1/health", "/api/v1/mpesa/callback",
    "/api/v1/transfers/b2b/", "/api/v1/paypal",
)


def should_audit(method: str, path: str) -> bool:
    if method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return False
    if not path.startswith("/api/v1/"):
        return False
    return not any(path.startswith(p) for p in SKIP_PREFIXES)


def classify_action(method: str, path: str) -> Tuple[str, str, str, Optional[str]]:
    clean = path.rstrip("/")
    parts = [p for p in clean.split("/") if p]
    seg = parts[2] if len(parts) > 2 else "system"
    target = parts[-1] if len(parts) > 3 and parts[-1] not in {"bulk-delete", "password-reset", "settings", "seasons"} else None

    if seg == "rbac":
        if "password-reset" in clean:
            return "RBAC", "GENERATE_PASSWORD_RESET", "critical", parts[-2] if len(parts) > 4 else None
        if "/roles" in clean:
            act = {"POST": "CREATE_ROLE", "PUT": "UPDATE_ROLE", "PATCH": "UPDATE_ROLE", "DELETE": "DELETE_ROLE"}.get(method, "MANAGE_ROLE")
            return "RBAC", act, "critical", target
        act = {"POST": "GRANT_PORTAL_ACCESS", "PATCH": "UPDATE_STAFF_USER", "PUT": "UPDATE_STAFF_USER", "DELETE": "REVOKE_STAFF_ACCESS"}.get(method, "MANAGE_STAFF")
        return "RBAC", act, "critical", target

    if seg in {"transfers", "accounts", "bank-accounts"}:
        mod = "Treasury" if seg == "transfers" else "Bank Accounts"
        act = "INITIATE_B2B_TRANSFER" if seg == "transfers" else f"{method}_BANK_ACCOUNT"
        return mod, act, "critical", target

    if seg == "transactions":
        if "bulk-delete" in clean:
            return "Finance", "BULK_DELETE_TRANSACTIONS", "critical", None
        if "verify-cash" in clean:
            return "Finance", "VERIFY_CASH_DONATION", "critical", target
        if method == "DELETE":
            return "Finance", "DELETE_TRANSACTION", "critical", target
        if method in {"PATCH", "PUT"}:
            return "Finance", "EDIT_TRANSACTION", "critical", target
        return "Finance", "RECORD_TRANSACTION", "warning", target

    if seg in {"features", "core_config", "prayer-times", "zakat"}:
        mod = "Settings" if seg in {"features", "core_config", "prayer-times"} else "Zakat"
        sev = "critical" if seg in {"features", "core_config", "prayer-times"} else "warning"
        return mod, f"{method}_{seg.upper().replace('-', '_')}", sev, target

    if seg == "itikaf":
        sev = "critical" if method == "DELETE" else "warning"
        act = "MANAGE_ITIKAF_SEASON" if "season" in clean else f"{method}_ITIKAF_RECORD"
        return "Itikaf", act, sev, target

    if seg in {"donations", "categories"}:
        sev = "critical" if method == "DELETE" else "warning"
        return "Drives", f"{method}_{seg.upper()}", sev, target

    sev = "critical" if method == "DELETE" else "info"
    return "Content", f"{method}_{seg.upper().replace('-', '_')}", sev, target


def sanitize_body(raw_body: bytes, content_type: str) -> Optional[str]:
    if not raw_body or "application/json" not in (content_type or "").lower():
        return None
    try:
        data: Any = json.loads(raw_body.decode("utf-8", errors="ignore"))
        if isinstance(data, dict):
            cleaned: Dict[str, Any] = {}
            for k, v in list(data.items())[:12]:
                cleaned[k] = "[REDACTED]" if k.lower() in SENSITIVE_KEYS else (str(v)[:120] if not isinstance(v, (int, float, bool, type(None))) else v)
            return json.dumps(cleaned)[:500]
        return str(data)[:300]
    except Exception:
        return None

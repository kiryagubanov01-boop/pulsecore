from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
import time
from dataclasses import dataclass
from pathlib import Path

PREFIX = "PULSE"
VERSION = 1
PLAN_IDS = {"free": 0, "pro": 1}
ID_PLANS = {value: key for key, value in PLAN_IDS.items()}
DEFAULT_SECRET = "pulsecore-change-this-secret-before-selling-licenses"
LEGACY_PATTERN = re.compile(r"^PULSE-([A-Z0-9]{4})-(\d+)$")


@dataclass(frozen=True)
class License:
    key: str
    plan: str
    expires_at: int
    legacy: bool = False

    @property
    def is_pro(self) -> bool:
        return self.plan == "pro"

    @property
    def is_valid(self) -> bool:
        return self.expires_at == 0 or self.expires_at > int(time.time())

    @property
    def expires_in_days(self) -> int | None:
        if self.expires_at == 0:
            return None
        return max(0, (self.expires_at - int(time.time()) + 86399) // 86400)


def license_secret() -> str:
    configured = os.getenv("PULSECORE_LICENSE_SECRET")
    if configured:
        return configured
    secret_file = Path(__file__).with_name(".license_secret")
    if secret_file.is_file():
        return secret_file.read_text(encoding="utf-8").strip()
    return DEFAULT_SECRET


def _b32encode(data: bytes) -> str:
    return base64.b32encode(data).decode("ascii").rstrip("=")


def _b32decode(value: str) -> bytes:
    return base64.b32decode(value.upper() + "=" * (-len(value) % 8))


def _sign(payload: str) -> str:
    digest = hmac.new(
        license_secret().encode("utf-8"),
        f"{PREFIX}-{payload}".encode("ascii"),
        hashlib.sha256,
    ).digest()[:8]
    return _b32encode(digest)


def issue_key(plan: str = "pro", expires_at: int | None = None) -> str:
    plan = plan.lower()
    if plan not in PLAN_IDS:
        raise ValueError(f"Unknown plan: {plan}")
    if expires_at is not None and expires_at <= time.time():
        raise ValueError("Expiration must be in the future")
    days = 0 if expires_at is None else (int(expires_at) + 86399) // 86400
    payload = struct.pack(">BBI4s", VERSION, PLAN_IDS[plan], days, secrets.token_bytes(4))
    encoded = _b32encode(payload)
    return f"{PREFIX}-{encoded}-{_sign(encoded)}"


def _verify_legacy(key: str) -> License | None:
    if os.getenv("PULSECORE_ALLOW_LEGACY_KEYS") != "1":
        return None
    match = LEGACY_PATTERN.fullmatch(key)
    if not match:
        return None
    expected = str(sum(ord(char) for char in match.group(1)) * 7)
    if not hmac.compare_digest(expected, match.group(2)):
        return None
    return License(key=key, plan="pro", expires_at=0, legacy=True)


def verify_key(key: str) -> License | None:
    if not isinstance(key, str):
        return None
    normalized = " ".join(key.upper().split())
    parts = normalized.split("-")
    if len(parts) == 3 and parts[0] == PREFIX and len(parts[1]) == 16 and len(parts[2]) == 13:
        try:
            payload = _b32decode(parts[1])
            version, plan_id, days, _nonce = struct.unpack(">BBI4s", payload)
        except (ValueError, struct.error):
            return None
        if version != VERSION or plan_id not in ID_PLANS:
            return None
        if not hmac.compare_digest(_sign(parts[1]), parts[2]):
            return None
        expires_at = 0 if days == 0 else days * 86400
        license_info = License(key=normalized, plan=ID_PLANS[plan_id], expires_at=expires_at)
        return license_info if license_info.is_valid else None
    return _verify_legacy(normalized)


def config_dir() -> Path:
    override = os.getenv("PULSECORE_CONFIG_DIR")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        return Path(os.getenv("APPDATA", Path.home() / "AppData" / "Roaming")) / "PulseCore"
    return Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")) / "PulseCore"


def activation_path() -> Path:
    override = os.getenv("PULSECORE_LICENSE_FILE")
    return Path(override).expanduser() if override else config_dir() / "license.json"


def activate(key: str) -> License | None:
    license_info = verify_key(key)
    if license_info is None or not license_info.is_valid:
        return None
    path = activation_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {
            "key": license_info.key,
            "plan": license_info.plan,
            "expires_at": license_info.expires_at,
            "activated_at": int(time.time()),
        },
        ensure_ascii=False,
        indent=2,
    )
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, path)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return license_info


def load_activation() -> License | None:
    path = activation_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    key = data.get("key") if isinstance(data, dict) else None
    license_info = verify_key(key) if isinstance(key, str) else None
    if license_info is None or not license_info.is_valid:
        return None
    return license_info


def deactivate() -> bool:
    path = activation_path()
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return False


def mask_key(key: str) -> str:
    if len(key) <= 10:
        return key
    return f"{key[:7]}...{key[-4:]}"
